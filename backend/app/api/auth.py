from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_student
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.enums import UserRole
from app.models.user import StudentProfile, User
from app.schemas.auth import (
    LoginRequest,
    StudentProfileUpdate,
    StudentRegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_student(payload: StudentRegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    roll = payload.roll_number.strip().upper()
    if db.query(StudentProfile).filter(StudentProfile.roll_number == roll).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This roll number is already registered.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = StudentProfile(
        user_id=user.id,
        roll_number=roll,
        department=payload.department.strip(),
        year_of_study=payload.year_of_study,
        phone=payload.phone.strip() if payload.phone else None,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id), user.role.value, {"email": user.email})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account has been deactivated by admin.")

    token = create_access_token(str(user.id), user.role.value, {"email": user.email})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut)
def update_student_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    if current_user.student_profile:
        if payload.department is not None:
            current_user.student_profile.department = payload.department.strip()
        if payload.year_of_study is not None:
            current_user.student_profile.year_of_study = payload.year_of_study
        if payload.phone is not None:
            current_user.student_profile.phone = payload.phone.strip() or None

    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)
