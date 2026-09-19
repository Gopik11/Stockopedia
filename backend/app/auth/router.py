from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.dependencies import get_current_user
from app.auth.schemas import (
    AccessTokenResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserRead,
)
from app.db.models.user import User
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    user = service.register_user(db, payload)
    tokens = service.issue_token_pair(user)
    return RegisterResponse(user=UserRead.model_validate(user), **tokens)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = service.authenticate_user(db, payload)
    tokens = service.issue_token_pair(user)
    return TokenResponse(**tokens)


@router.post("/refresh", response_model=AccessTokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> AccessTokenResponse:
    result = service.refresh_access_token(db, payload.refresh_token)
    return AccessTokenResponse(**result)


@router.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user)) -> UserRead:
    """Not explicitly in the original spec, but necessary: `POST /auth/login` only
    returns tokens (per the spec's own stated output), so the frontend needs some way
    to fetch the logged-in user's profile (email, id) to populate `currentUser` — this
    is that endpoint."""
    return UserRead.model_validate(current_user)
