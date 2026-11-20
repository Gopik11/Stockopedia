from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth import password_tokens, rate_limit, service
from app.auth.dependencies import get_current_access_claims, get_current_user
from app.auth.schemas import (
    EntitlementsRead,
    ChangePasswordRequest,
    LoginRequest,
    MeResponse,
    PasswordTokenCompleteRequest,
    PasswordTokenInfo,
    PasswordTokenInspectRequest,
    OrgRead,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    SwitchOrgRequest,
    TokenResponse,
    UserRead,
)
from app.core.exceptions import UnauthorizedError, ValidationAppError
from app.db.models.user import User
from app.db.session import get_db
from app.entitlements import Entitlements

router = APIRouter(prefix="/auth", tags=["auth"])


def _entitlements_read(ent: Entitlements | None) -> EntitlementsRead | None:
    if ent is None:
        return None
    return EntitlementsRead(
        edition=ent.edition,
        access=ent.access,
        grace=ent.grace,
        features=ent.features,
        plan_code=ent.plan_code,
        status=ent.status,
        role=ent.role,
        seats_used=ent.seats_used,
        seat_limit=ent.seat_limit,
        accounts_used=ent.accounts_used,
        account_limit=ent.account_limit,
        entitlements_ver=ent.entitlements_ver,
    )


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    user, org, ent = service.register_user(db, payload)
    tokens = service.issue_token_pair(db, user, org, ent)
    return RegisterResponse(
        user=UserRead.model_validate(user),
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token_type=tokens["token_type"],
        org=OrgRead.model_validate(org) if org else None,
        entitlements=_entitlements_read(ent),
    )


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    # Brute-force protection: repeated failures for an email (or from an IP)
    # are refused for a while — see app.auth.rate_limit.
    ip = _client_ip(request)
    rate_limit.check_allowed(payload.email, ip)
    try:
        tokens = service.login_user(db, payload)
    except UnauthorizedError:
        rate_limit.record_failure(payload.email, ip)
        raise
    rate_limit.record_success(payload.email)
    return TokenResponse(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token_type=tokens["token_type"],
        org=OrgRead.model_validate(tokens["org"]) if tokens["org"] else None,
        entitlements=_entitlements_read(tokens["entitlements"]),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Rotates the refresh token on every call (see `app.db.models.refresh_token`) —
    the response always carries a *new* refresh_token, which the caller must
    persist in place of the old one. Presenting an already-used refresh token
    again signs out every session for that user (see `service.refresh_access_token`)."""
    result = service.refresh_access_token(db, payload.refresh_token)
    return TokenResponse(
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
        token_type=result["token_type"],
        org=OrgRead.model_validate(result["org"]) if result["org"] else None,
        entitlements=_entitlements_read(result["entitlements"]),
    )


@router.post("/logout", status_code=204)
def logout(payload: RefreshRequest, db: Session = Depends(get_db)) -> None:
    """Revokes just the presented refresh token — an unauthenticated endpoint
    by design (the refresh token itself is the credential being surrendered),
    always succeeding whether or not the token was still valid."""
    service.logout(db, payload.refresh_token)


@router.post("/switch-org", response_model=TokenResponse)
def switch_org(
    payload: SwitchOrgRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> TokenResponse:
    tokens = service.switch_org(db, current_user, payload.org_id)
    return TokenResponse(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token_type=tokens["token_type"],
        org=OrgRead.model_validate(tokens["org"]) if tokens["org"] else None,
        entitlements=_entitlements_read(tokens["entitlements"]),
    )


@router.get("/me", response_model=MeResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    claims: dict = Depends(get_current_access_claims),
    db: Session = Depends(get_db),
) -> MeResponse:
    context = service.get_me_context(db, current_user, claims)
    return MeResponse(
        id=context["user"].id,
        email=context["user"].email,
        created_at=context["user"].created_at,
        org=OrgRead.model_validate(context["org"]) if context["org"] else None,
        entitlements=_entitlements_read(context["entitlements"]),
        is_platform_admin=context["is_platform_admin"],
        platform_role=context["platform_role"],
    )


@router.post("/password-token/inspect", response_model=PasswordTokenInfo)
def inspect_password_token(
    payload: PasswordTokenInspectRequest, request: Request, db: Session = Depends(get_db)
) -> PasswordTokenInfo:
    """What a one-time set-password link is for (account email, setup or
    reset), so the page can show it before the user picks a password."""
    rate_limit.check_allowed("password-token", _client_ip(request))
    try:
        row, user = password_tokens.inspect_token(db, payload.token)
    except Exception:
        rate_limit.record_failure("password-token", _client_ip(request))
        raise
    return PasswordTokenInfo(email=user.email, purpose=row.purpose, expires_at=row.expires_at)


@router.post("/password-token/complete", status_code=204)
def complete_password_token(
    payload: PasswordTokenCompleteRequest, request: Request, db: Session = Depends(get_db)
) -> None:
    """Sets the password from a one-time link (single use). Every existing
    session of that account is signed out; the user then signs in."""
    rate_limit.check_allowed("password-token", _client_ip(request))
    try:
        password_tokens.complete_token(db, payload.token, payload.password)
    except Exception:
        rate_limit.record_failure("password-token", _client_ip(request))
        raise


@router.post("/change-password", status_code=204)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """The signed-in user's own password. Other devices are signed out; this
    one stays signed in when it sends its refresh token."""
    ip = _client_ip(request)
    rate_limit.check_allowed(current_user.email, ip)
    try:
        service.change_password(db, current_user, payload.current_password, payload.new_password, payload.refresh_token)
    except ValidationAppError:
        rate_limit.record_failure(current_user.email, ip)
        raise
