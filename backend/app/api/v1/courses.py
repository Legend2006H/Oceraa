import uuid
from typing import List, Optional, Union
from fastapi import APIRouter, Body, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db, require_role
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.user import User, UserRole
from app.schemas.assessment import AssessmentRead
from app.schemas.course import (
    CourseCreate,
    CourseRead,
    ERPStudentPayload,
    ERPSyncRequest,
    ERPSyncResult,
    RosterImportResult,
    RosterRowError,
    SingleStudentEnrollRequest,
    StudentRosterItemRead,
)
from app.services.erp_service import ERPSyncService
from app.services.roster_parser import parse_and_validate_roster_csv

router = APIRouter()


@router.post("", response_model=CourseRead, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=CourseRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_course(
    course_in: CourseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    code_stripped = course_in.code.strip()
    name_stripped = course_in.name.strip()
    if not code_stripped or not name_stripped:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Course code and name cannot be empty",
        )

    existing_course = (
        db.query(Course)
        .filter(
            Course.institution_id == current_user.institution_id,
            Course.code == code_stripped,
        )
        .first()
    )
    if existing_course:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Course with this code already exists in institution",
        )

    # Determine instructor_id
    if course_in.instructor_id is not None:
        instructor = (
            db.query(User)
            .filter(
                User.id == course_in.instructor_id,
                User.institution_id == current_user.institution_id,
            )
            .first()
        )
        if not instructor:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Instructor not found in institution",
            )
        inst_role = (
            instructor.role.value
            if isinstance(instructor.role, UserRole)
            else str(instructor.role)
        )
        if not instructor.is_active or inst_role not in (
            UserRole.TEACHER.value,
            UserRole.INSTITUTION_ADMIN.value,
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Instructor must be an active teacher or institution admin",
            )
        instructor_id = instructor.id
    else:
        instructor_id = current_user.id

    course = Course(
        institution_id=current_user.institution_id,
        instructor_id=instructor_id,
        code=code_stripped,
        name=course_in.name.strip(),
        description=course_in.description.strip() or None if course_in.description else None,
    )
    try:
        db.add(course)
        db.commit()
        db.refresh(course)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Course with this code already exists in institution",
        )
    return course


@router.get("", response_model=List[CourseRead])
@router.get("/", response_model=List[CourseRead], include_in_schema=False)
def list_courses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    courses = (
        db.query(Course)
        .filter(Course.institution_id == current_user.institution_id)
        .order_by(Course.created_at.desc())
        .all()
    )
    return courses


@router.get("/{id}", response_model=CourseRead)
def get_course(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    course = db.query(Course).filter(Course.id == id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if str(course.institution_id) != str(current_user.institution_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )
    return course


@router.get("/{id}/students", response_model=List[StudentRosterItemRead])
def get_course_students(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    course = db.query(Course).filter(Course.id == id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if str(course.institution_id) != str(current_user.institution_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    enrollments = (
        db.query(Enrollment)
        .filter(Enrollment.course_id == id)
        .order_by(Enrollment.enrolled_at.asc())
        .all()
    )

    items = []
    for enr in enrollments:
        student = enr.student
        if student:
            items.append(
                StudentRosterItemRead(
                    id=student.id,
                    roll_number=student.roll_number,
                    name=student.full_name,
                    email=student.email,
                    enrolled_at=enr.enrolled_at,
                    status="ACTIVE" if student.is_active else "INACTIVE",
                )
            )
    return items


@router.post("/{id}/students", response_model=StudentRosterItemRead, status_code=status.HTTP_201_CREATED)
def enroll_single_student(
    id: uuid.UUID,
    payload: SingleStudentEnrollRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    course = db.query(Course).filter(Course.id == id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if str(course.institution_id) != str(current_user.institution_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # Find or create user
    roll = payload.roll_number.strip().upper()
    email = payload.email.strip().lower()
    name = payload.name.strip()

    student = (
        db.query(User)
        .filter(
            User.institution_id == current_user.institution_id,
            User.roll_number == roll,
        )
        .first()
    )
    if not student:
        student = (
            db.query(User)
            .filter(
                User.institution_id == current_user.institution_id,
                func.lower(User.email) == email,
            )
            .first()
        )

    if not student:
        student = User(
            id=uuid.uuid4(),
            institution_id=current_user.institution_id,
            email=email,
            full_name=name,
            roll_number=roll,
            role=UserRole.STUDENT.value,
            is_active=True,
        )
        db.add(student)
        db.flush()

    # Check enrollment
    existing_enr = (
        db.query(Enrollment)
        .filter(Enrollment.course_id == id, Enrollment.student_id == student.id)
        .first()
    )
    if not existing_enr:
        existing_enr = Enrollment(
            id=uuid.uuid4(),
            course_id=id,
            student_id=student.id,
        )
        db.add(existing_enr)
        db.commit()
        db.refresh(existing_enr)

    return StudentRosterItemRead(
        id=student.id,
        roll_number=student.roll_number,
        name=student.full_name,
        email=student.email,
        enrolled_at=existing_enr.enrolled_at,
        status="ACTIVE" if student.is_active else "INACTIVE",
    )


@router.post(
    "/{id}/students/import-csv",
    response_model=RosterImportResult,
    status_code=status.HTTP_201_CREATED,
)
async def import_course_roster_csv(
    id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    # 1. Course lookup
    course = db.query(Course).filter(Course.id == id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    # 2. Multi-tenant scoping check
    if str(course.institution_id) != str(current_user.institution_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 3. Role / Instructor check: only assigned instructor or institution admin
    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if (
        user_role != UserRole.INSTITUTION_ADMIN.value
        and str(course.instructor_id) != str(current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned course instructor or institution admin can import rosters",
        )

    # 4. Read file content
    contents = await file.read()
    if not contents:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="CSV file is empty",
        )

    try:
        content_text = contents.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid file encoding: must be valid UTF-8 text/CSV",
        )

    # 5. Parse and validate CSV syntax, headers, field lengths, intra-file duplicates
    data_rows, errors = parse_and_validate_roster_csv(content_text)

    # 6. Database checks: existing enrollments in this course
    existing_enrolled_pairs = (
        db.query(Enrollment.student_id, User.roll_number)
        .join(User, Enrollment.student_id == User.id)
        .filter(Enrollment.course_id == course.id)
        .all()
    )
    existing_enrolled_student_ids = {r[0] for r in existing_enrolled_pairs}
    existing_enrolled_rolls = {r[1] for r in existing_enrolled_pairs if r[1]}

    for row_data in data_rows:
        if row_data.roll_number in existing_enrolled_rolls:
            errors.append(
                RosterRowError(
                    row=row_data.line_num,
                    field="roll_number",
                    message="Roll number already enrolled in this course",
                )
            )

        user_by_roll = (
            db.query(User)
            .filter(
                User.institution_id == course.institution_id,
                User.roll_number == row_data.roll_number,
            )
            .first()
        )
        user_by_email = (
            db.query(User)
            .filter(
                User.institution_id == course.institution_id,
                func.lower(User.email) == row_data.email.lower(),
            )
            .first()
        )

        # Reject if existing institution user is already enrolled by student_id
        if (
            user_by_email
            and user_by_email.id in existing_enrolled_student_ids
            and row_data.roll_number not in existing_enrolled_rolls
        ):
            errors.append(
                RosterRowError(
                    row=row_data.line_num,
                    field="email",
                    message="Student is already enrolled in this course",
                )
            )

        # Reject rows where an existing institution user has non-STUDENT role
        for existing_u, field_name in (
            (user_by_roll, "roll_number"),
            (user_by_email, "email"),
        ):
            if existing_u is not None:
                u_role = (
                    existing_u.role.value
                    if isinstance(existing_u.role, UserRole)
                    else str(existing_u.role)
                )
                if u_role != UserRole.STUDENT.value:
                    errors.append(
                        RosterRowError(
                            row=row_data.line_num,
                            field=field_name,
                            message=f"Existing user with {field_name} has non-student role '{u_role}'",
                        )
                    )
                    break

        if user_by_roll and user_by_email and user_by_roll.id != user_by_email.id:
            errors.append(
                RosterRowError(
                    row=row_data.line_num,
                    field="roll_number",
                    message=f"Roll number {row_data.roll_number} and email {row_data.email} belong to different existing users",
                )
            )
        elif user_by_roll and user_by_roll.email.lower() != row_data.email.lower():
            errors.append(
                RosterRowError(
                    row=row_data.line_num,
                    field="roll_number",
                    message=f"Roll number {row_data.roll_number} is already registered to email {user_by_roll.email}",
                )
            )
        elif (
            user_by_email
            and user_by_email.roll_number
            and user_by_email.roll_number != row_data.roll_number
        ):
            errors.append(
                RosterRowError(
                    row=row_data.line_num,
                    field="email",
                    message=f"Email {row_data.email} is already registered to roll number {user_by_email.roll_number}",
                )
            )

    if errors:
        # Sort errors by row number
        errors.sort(key=lambda e: e.row)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[err.model_dump() for err in errors],
        )

    # 7. Atomic Ingestion
    imported_count = 0
    enrolled_count = 0
    try:
        for row_data in data_rows:
            student = (
                db.query(User)
                .filter(
                    User.institution_id == course.institution_id,
                    (User.roll_number == row_data.roll_number)
                    | (func.lower(User.email) == row_data.email.lower()),
                )
                .first()
            )

            if not student:
                student = User(
                    institution_id=course.institution_id,
                    email=row_data.email.lower(),
                    full_name=row_data.full_name,
                    role=UserRole.STUDENT.value,
                    roll_number=row_data.roll_number,
                    hashed_password=None,
                    is_active=True,
                )
                db.add(student)
                db.flush()
            else:
                if not student.roll_number:
                    student.roll_number = row_data.roll_number
                    db.flush()

            enrollment = Enrollment(
                course_id=course.id,
                student_id=student.id,
            )
            db.add(enrollment)
            db.flush()

            imported_count += 1
            enrolled_count += 1

        db.commit()
    except Exception:
        db.rollback()
        raise

    return RosterImportResult(
        imported_count=imported_count,
        enrolled_count=enrolled_count,
        status="success",
    )


@router.post(
    "/{id}/sync-erp",
    response_model=ERPSyncResult,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/{id}/sync-erp/",
    response_model=ERPSyncResult,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def sync_course_erp(
    id: uuid.UUID,
    payload: Optional[Union[ERPSyncRequest, List[ERPStudentPayload]]] = Body(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    course = db.query(Course).filter(Course.id == id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    if str(course.institution_id) != str(current_user.institution_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if (
        user_role != UserRole.INSTITUTION_ADMIN.value
        and str(course.instructor_id) != str(current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned course instructor or institution admin can sync ERP roster",
        )

    if payload is None:
        request_obj = ERPSyncRequest()
    elif isinstance(payload, list):
        request_obj = ERPSyncRequest(students=payload)
    else:
        request_obj = payload

    return ERPSyncService.sync_course_roster(
        db=db,
        course=course,
        request=request_obj,
    )


@router.get(
    "/{course_id}/assessments",
    response_model=List[AssessmentRead],
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/{course_id}/assessments/",
    response_model=List[AssessmentRead],
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_course_assessments(
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    from app.api.v1.assessments import get_course_assessments_helper

    return get_course_assessments_helper(course_id, db, current_user)
