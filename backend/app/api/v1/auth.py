from datetime import datetime, timedelta, timezone
import secrets
import uuid
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_active_user,
    get_current_student,
    get_db,
    require_role,
    verify_tenant_access,
)
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.institution import Institution
from app.models.otp import StudentOTP
from app.models.user import User, UserRole
from app.schemas.auth import (
    LoginRequest,
    StudentOTPRequest,
    StudentOTPRequestResponse,
    StudentOTPVerifyRequest,
    StudentTokenResponse,
    TokenResponse,
    UserCreateAdmin,
    UserRead,
)
from app.services.email_service import send_student_otp_email

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
def login(login_data: LoginRequest, db: Session = Depends(get_db)):
    auth_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect email or password",
        headers={"WWW-Authenticate": "Bearer"},
    )

    query = db.query(User).filter(
        func.lower(User.email) == login_data.email.strip().lower()
    )

    if login_data.institution_id is not None:
        query = query.filter(User.institution_id == login_data.institution_id)
    elif login_data.institution_code is not None:
        inst = (
            db.query(Institution)
            .filter(Institution.code == login_data.institution_code)
            .first()
        )
        if not inst:
            raise auth_exception
        query = query.filter(User.institution_id == inst.id)

    users = query.all()
    if not users:
        raise auth_exception

    # If multiple accounts exist for same email across institutions without specifying tenant
    if len(users) > 1 and login_data.institution_id is None and login_data.institution_code is None:
        raise auth_exception

    user = users[0]

    if not user.hashed_password or not verify_password(login_data.password, user.hashed_password):
        raise auth_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )

    role_str = (
        user.role.value if isinstance(user.role, UserRole) else str(user.role)
    )
    token_payload = {
        "sub": str(user.id),
        "institution_id": str(user.institution_id),
        "role": role_str,
    }
    if role_str == UserRole.STUDENT.value:
        token_payload["scope"] = "student:results:read"
        token_payload["token_type"] = "student_access"

    access_token = create_access_token(data=token_payload)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead)
def read_current_user(
    current_user: User = Depends(get_current_active_user),
):
    return UserRead.model_validate(current_user)


@router.get("/teacher-only", response_model=Dict[str, Any])
def teacher_only_route(
    current_user: User = Depends(require_role(UserRole.TEACHER)),
):
    return {
        "message": "Teacher access granted",
        "user_id": str(current_user.id),
        "role": current_user.role,
    }


@router.get("/institutions/{institution_id}/data", response_model=Dict[str, Any])
def tenant_isolated_route(
    institution_id: uuid.UUID,
    current_user: User = Depends(verify_tenant_access),
):
    return {
        "message": "Tenant access granted",
        "institution_id": str(institution_id),
        "user_id": str(current_user.id),
    }


@router.get("/users", response_model=List[UserRead])
def list_institution_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.INSTITUTION_ADMIN)),
):
    users = (
        db.query(User)
        .filter(User.institution_id == current_user.institution_id)
        .order_by(User.created_at.desc())
        .all()
    )
    return users


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_institution_user(
    payload: UserCreateAdmin,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.INSTITUTION_ADMIN)),
):
    email = payload.email.strip().lower()
    existing = (
        db.query(User)
        .filter(
            User.institution_id == current_user.institution_id,
            func.lower(User.email) == email,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists in institution",
        )

    hashed_pw = (
        get_password_hash(payload.password)
        if payload.password
        else get_password_hash("password123")
    )
    role_val = (
        payload.role.value if isinstance(payload.role, UserRole) else str(payload.role)
    )

    new_user = User(
        id=uuid.uuid4(),
        institution_id=current_user.institution_id,
        email=email,
        full_name=payload.full_name.strip(),
        role=role_val,
        roll_number=payload.roll_number.strip().upper() if payload.roll_number else None,
        hashed_password=hashed_pw,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post(
    "/student/request-otp",
    response_model=StudentOTPRequestResponse,
    status_code=status.HTTP_200_OK,
)
def request_student_otp(
    payload: StudentOTPRequest,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()

    # Look up registered student
    student = (
        db.query(User)
        .filter(
            func.lower(User.email) == email,
            User.role == UserRole.STUDENT.value,
        )
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student account not found",
        )

    if not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )

    now = datetime.now(timezone.utc)

    # Check active lockout
    latest_locked = (
        db.query(StudentOTP)
        .filter(
            StudentOTP.student_id == student.id,
            StudentOTP.locked_until.isnot(None),
        )
        .order_by(StudentOTP.locked_until.desc())
        .first()
    )
    if latest_locked and latest_locked.locked_until:
        locked_until = latest_locked.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Account temporarily locked due to excessive failed attempts. Please try again later.",
            )

    # Invalidate previous unused OTPs for this student
    db.query(StudentOTP).filter(
        StudentOTP.student_id == student.id,
        StudentOTP.is_used.is_(False),
        StudentOTP.expires_at > now,
    ).update({"expires_at": now})

    # Generate 6-digit cryptographic numeric OTP (000000-999999)
    code_int = secrets.randbelow(1_000_000)
    otp_code = f"{code_int:06d}"
    expires_at = now + timedelta(minutes=10)

    otp_record = StudentOTP(
        student_id=student.id,
        email=student.email,
        otp_code=otp_code,
        attempts=0,
        is_used=False,
        expires_at=expires_at,
        locked_until=None,
        created_at=now,
    )
    db.add(otp_record)
    db.commit()

    # Send via email service stub
    send_student_otp_email(
        email=student.email,
        otp_code=otp_code,
        student_name=student.full_name,
    )

    return StudentOTPRequestResponse(
        message="OTP sent successfully to registered email",
        email=student.email,
    )


@router.post(
    "/student/verify-otp",
    response_model=StudentTokenResponse,
    status_code=status.HTTP_200_OK,
)
def verify_student_otp(
    payload: StudentOTPVerifyRequest,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()

    # 1. Look up student
    student = (
        db.query(User)
        .filter(
            func.lower(User.email) == email,
            User.role == UserRole.STUDENT.value,
        )
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student account not found",
        )

    if not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )

    now = datetime.now(timezone.utc)

    # 2. Check active lockout
    latest_locked = (
        db.query(StudentOTP)
        .filter(
            StudentOTP.student_id == student.id,
            StudentOTP.locked_until.isnot(None),
        )
        .order_by(StudentOTP.locked_until.desc())
        .first()
    )
    if latest_locked and latest_locked.locked_until:
        locked_until = latest_locked.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Account temporarily locked due to excessive failed attempts. Please try again later.",
            )

    # 3. Fetch latest active OTP for the student first
    latest_otp = (
        db.query(StudentOTP)
        .filter(
            StudentOTP.student_id == student.id,
        )
        .order_by(StudentOTP.created_at.desc(), StudentOTP.id.desc())
        .first()
    )

    if not latest_otp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please request a new OTP.",
        )

    if latest_otp.is_used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has already been used. Please request a new OTP.",
        )

    expires_at = latest_otp.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please request a new OTP.",
        )

    # 4. Compare submitted code with active OTP using constant-time comparison
    submitted_code = payload.otp_code.strip()
    if not secrets.compare_digest(latest_otp.otp_code, submitted_code):
        latest_otp.attempts += 1
        if latest_otp.attempts >= 3:
            latest_otp.locked_until = now + timedelta(minutes=15)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum verification attempts exceeded. Account locked for 15 minutes.",
            )
        else:
            db.commit()
            remaining = 3 - latest_otp.attempts
            attempt_str = "attempt" if remaining == 1 else "attempts"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid OTP code. {remaining} {attempt_str} remaining.",
            )

    # 5. Successful verification
    latest_otp.is_used = True
    latest_otp.locked_until = None
    # Clear any lockout on this student's OTP records
    db.query(StudentOTP).filter(
        StudentOTP.student_id == student.id
    ).update({"locked_until": None})
    db.commit()

    access_token = create_access_token(
        data={
            "sub": str(student.id),
            "institution_id": str(student.institution_id),
            "role": UserRole.STUDENT.value,
            "scope": "student:results:read",
            "token_type": "student_access",
        }
    )

    return StudentTokenResponse(
        access_token=access_token,
        token_type="bearer",
        role=UserRole.STUDENT.value,
        scope="student:results:read",
        user=UserRead.model_validate(student),
    )


@router.get("/student/me", response_model=UserRead)
def read_current_student(
    current_student: User = Depends(get_current_student),
):
    return UserRead.model_validate(current_student)
