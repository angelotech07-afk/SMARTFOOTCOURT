from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UserRole


class StudentRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    roll_number: str = Field(min_length=2, max_length=50)
    department: str = Field(default="Computer Science", min_length=2, max_length=100)
    year_of_study: int = Field(default=3, ge=1, le=5)
    phone: Optional[str] = Field(default=None, max_length=20)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class StudentProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    roll_number: str
    department: str
    year_of_study: int
    phone: Optional[str] = None


class StaffProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    employee_code: str
    counter_name: str
    shift: str
    phone: Optional[str] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    student_profile: Optional[StudentProfileOut] = None
    staff_profile: Optional[StaffProfileOut] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class StudentProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    department: Optional[str] = Field(default=None, min_length=2, max_length=100)
    year_of_study: Optional[int] = Field(default=None, ge=1, le=5)
    phone: Optional[str] = Field(default=None, max_length=20)


class StaffCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    employee_code: str = Field(min_length=2, max_length=50)
    counter_name: str = Field(default="Main Counter", max_length=100)
    shift: str = Field(default="Morning-Afternoon", max_length=50)
    phone: Optional[str] = Field(default=None, max_length=20)


class UserStatusUpdate(BaseModel):
    is_active: bool
