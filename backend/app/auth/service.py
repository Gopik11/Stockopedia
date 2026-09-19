from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import jwt as jwt_service
from app.auth.schemas import LoginRequest, RegisterRequest
from app.auth.security import hash_password, verify_password
from app.core.exceptions import UnauthorizedError, ValidationAppError
from app.db.models.user import User


def register_user(db: Session, payload: RegisterRequest) -> User:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise ValidationAppError(f"An account with email {payload.email} already exists")

    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, payload: LoginRequest) -> User:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")
    return user


def issue_token_pair(user: User) -> dict:
    return {
        "access_token": jwt_service.create_access_token(user.id),
        "refresh_token": jwt_service.create_refresh_token(user.id),
        "token_type": "bearer",
    }


def refresh_access_token(db: Session, refresh_token: str) -> dict:
    user_id = jwt_service.decode_token(refresh_token, expected_type="refresh")
    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User for this token no longer exists")
    return {"access_token": jwt_service.create_access_token(user.id), "token_type": "bearer"}
