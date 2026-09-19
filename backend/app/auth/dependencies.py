from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth import jwt as jwt_service
from app.core.exceptions import UnauthorizedError
from app.db.models.user import User
from app.db.session import get_db

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing Authorization header")

    user_id = jwt_service.decode_token(credentials.credentials, expected_type="access")

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User for this token no longer exists")

    request.state.user = user
    return user


def get_current_user_ws(token: str | None, db: Session) -> User:
    """WebSocket equivalent of `get_current_user`. Browsers can't set custom headers on
    a WebSocket handshake, so the token travels as a `?token=` query param instead of an
    Authorization header — this is what the frontend's WebSocket hooks send."""
    if not token:
        raise UnauthorizedError("Missing token")

    user_id = jwt_service.decode_token(token, expected_type="access")

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User for this token no longer exists")

    return user
