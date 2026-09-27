from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.dependencies import get_current_access_claims, get_current_user
from app.auth.schemas import (
    EntitlementsRead,
    LoginRequest,
    MeResponse,
    OrgRead,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    SwitchOrgRequest,
    TokenResponse,
    UserRead,
)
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


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    tokens = service.login_user(db, payload)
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
