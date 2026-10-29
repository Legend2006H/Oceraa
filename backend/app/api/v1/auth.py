import uuid
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_active_user,
    get_db,
    require_role,
    verify_tenant_access,
)
from app.core.security import create_access_token, verify_password
from app.models.institution import Institution
from app.models.user import User, UserRole
from app.schemas.auth import LoginRequest, TokenResponse, UserRead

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
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "institution_id": str(user.institution_id),
            "role": role_str,
        }
    )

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
