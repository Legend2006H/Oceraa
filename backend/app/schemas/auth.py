import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.models.user import UserRole


class LoginRequest(BaseModel):
    email: str
    password: str
    institution_id: Optional[uuid.UUID] = None
    institution_code: Optional[str] = None


class UserCreateAdmin(BaseModel):
    email: str
    full_name: str
    role: UserRole
    roll_number: Optional[str] = None
    password: Optional[str] = None


class UserRead(BaseModel):
    id: uuid.UUID
    institution_id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    roll_number: Optional[str] = None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class StudentOTPRequest(BaseModel):
    email: str


class StudentOTPRequestResponse(BaseModel):
    message: str = "OTP sent successfully to registered email"
    email: str


class StudentOTPVerifyRequest(BaseModel):
    email: str
    otp_code: str


class StudentTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str = "STUDENT"
    scope: str = "student:results:read"
    user: UserRead


class TokenPayload(BaseModel):
    sub: Optional[str] = None
    institution_id: Optional[str] = None
    role: Optional[str] = None
    scope: Optional[str] = None
    token_type: Optional[str] = None
    exp: Optional[int] = None
    iat: Optional[int] = None
