import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import entitlements as entitlements_module
from app.auth import jwt as jwt_service
from app.auth.schemas import LoginRequest, RegisterRequest
from app.auth.security import hash_password, verify_password
from app.core.config import settings
from app.core.exceptions import ConflictError, ForbiddenError, PaymentRequiredError, UnauthorizedError, ValidationAppError
from app.db.models.account import Account
from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.plan import Plan
from app.db.models.refresh_token import RefreshToken
from app.db.models.subscription import Subscription
from app.db.models.user import User
from app.entitlements import Entitlements


def slugify_org_name(name: str) -> str:
    base = "".join(ch if ch.isalnum() else "-" for ch in name.lower()).strip("-") or "org"
    base = "-".join(part for part in base.split("-") if part)
    return f"{base[:60]}-{uuid.uuid4().hex[:8]}"


def _build_claims(user: User, org: Organization | None, ent: Entitlements | None) -> dict | None:
    """Claims baked into an access token — advisory only (see
    `app.auth.jwt.create_access_token`); every real authorization decision
    re-verifies against the database."""
    if org is None:
        if user.is_platform_admin:
            return {"org_id": None, "platform": True, "role": user.platform_role}
        return None
    return {
        "org_id": str(org.id),
        "edition": ent.edition if ent else None,
        "role": ent.role if ent else None,
        "platform": False,
        "ent_ver": ent.entitlements_ver if ent else org.entitlements_ver,
    }


def register_user(db: Session, payload: RegisterRequest) -> tuple[User, Organization | None, Entitlements | None]:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise ValidationAppError(f"An account with email {payload.email} already exists")

    # Public self-serve register is Mini-only, by product decision — Enterprise
    # is operator-provisioned (POST /platform/orgs) or a future sales/checkout
    # flow, never something anyone can grant themselves by posting a field.
    if payload.plan_code != "mini":
        raise ValidationAppError(
            "Enterprise isn't available through self-serve registration yet — "
            "start on the free Mini trial and contact us to upgrade your workspace."
        )

    plan = db.get(Plan, payload.plan_code)
    if plan is None or not plan.is_public or not plan.active:
        raise ValidationAppError(f"Unknown plan '{payload.plan_code}'")

    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()

    # Public register never asks an individual to name a company — a personal
    # workspace's technical `name` stays "{email} workspace" (used for the
    # slug and shown to superadmins), while `display_name` is what the UI
    # shows the individual themselves: their email's local part, or their
    # chosen `workspace_name` if they gave one. See app.entitlements /
    # Organization.kind's docstring for why this is still an `organizations`
    # row rather than a separate "personal user" concept.
    org_name = payload.org_name or f"{payload.email} workspace"
    display_name = payload.org_name or payload.email.split("@", 1)[0]
    org = Organization(name=org_name, slug=slugify_org_name(org_name), kind="personal", display_name=display_name)
    db.add(org)
    db.flush()

    trial_end = datetime.now(timezone.utc) + timedelta(days=plan.trial_days) if plan.trial_days else None
    subscription = Subscription(
        org_id=org.id,
        plan_code=plan.code,
        status="trialing" if plan.trial_days else "active",
        source="manual",
        trial_end=trial_end,
        seats=plan.seat_limit or 1,
    )
    db.add(subscription)
    db.add(Membership(org_id=org.id, user_id=user.id, role="owner"))

    # Mini is capped at exactly one Account (see Plan.account_limit / migration
    # 0015) and self-serve register never shows an account-creation step, so
    # provision it here — a Mini user always has one real account to see on
    # Holdings and use for CSV import, with no manual setup required.
    db.add(Account(name="Personal", org_id=org.id, user_id=user.id))

    user.last_org_id = org.id
    db.commit()
    db.refresh(user)
    db.refresh(org)

    ent = entitlements_module.resolve(db, org, user_id=user.id)
    return user, org, ent


def authenticate_user(db: Session, payload: LoginRequest) -> User:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")
    if user.disabled_at is not None:
        raise UnauthorizedError("This account has been disabled")
    return user


def _pick_login_org(db: Session, user: User, requested_org_id: uuid.UUID | None) -> Organization | None:
    if requested_org_id is not None:
        membership = db.scalar(
            select(Membership).where(Membership.user_id == user.id, Membership.org_id == requested_org_id)
        )
        if membership is None:
            raise ForbiddenError("You are not a member of that organization")
        return db.get(Organization, requested_org_id)

    if user.last_org_id is not None:
        membership = db.scalar(
            select(Membership).where(Membership.user_id == user.id, Membership.org_id == user.last_org_id)
        )
        if membership is not None:
            return db.get(Organization, user.last_org_id)

    memberships = db.scalars(select(Membership).where(Membership.user_id == user.id)).all()
    if len(memberships) == 1:
        return db.get(Organization, memberships[0].org_id)
    if len(memberships) == 0:
        return None

    orgs = [db.get(Organization, m.org_id) for m in memberships]
    raise ConflictError(
        "Multiple organizations available; specify org_id",
        extra={"organizations": [{"id": str(o.id), "name": o.name, "slug": o.slug} for o in orgs if o]},
    )


def _refresh_org(db: Session, user: User) -> Organization | None:
    """The workspace a refreshed token is scoped to: `last_org_id` only while
    the user is still a member of it, else their single remaining workspace
    (the same rule login applies). Never a workspace they have left — before
    this check, a refresh token kept minting access to a removed membership's
    org for the refresh token's whole lifetime."""
    if user.last_org_id is not None:
        membership = db.scalar(
            select(Membership).where(Membership.user_id == user.id, Membership.org_id == user.last_org_id)
        )
        if membership is not None:
            return db.get(Organization, user.last_org_id)
    memberships = db.scalars(select(Membership).where(Membership.user_id == user.id)).all()
    if len(memberships) == 1:
        user.last_org_id = memberships[0].org_id
        return db.get(Organization, memberships[0].org_id)
    return None


def login_user(db: Session, payload: LoginRequest) -> dict:
    user = authenticate_user(db, payload)
    org = _pick_login_org(db, user, payload.org_id)

    if org is None:
        if user.is_platform_admin:
            return issue_token_pair(db, user)
        raise UnauthorizedError("No organization found for this account")

    ent = entitlements_module.resolve(db, org, user_id=user.id)
    if not ent.access:
        raise PaymentRequiredError("This organization's subscription does not grant access", extra={"entitlements": ent.as_dict()})

    user.last_org_id = org.id
    db.commit()
    return issue_token_pair(db, user, org, ent)


def _as_aware_utc(value: datetime) -> datetime:
    """SQLite drops timezone info on read even for a `DateTime(timezone=True)`
    column (Postgres keeps it) — every value written here was UTC to begin
    with, so a naive value just needs its tzinfo restored, not converted."""
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _store_refresh_token(db: Session, user_id: uuid.UUID, raw_token: str, replaces: RefreshToken | None = None) -> None:
    now = datetime.now(timezone.utc)
    row = RefreshToken(
        id=uuid.uuid4(),
        user_id=user_id,
        token_hash=jwt_service.hash_refresh_token(raw_token),
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(row)
    if replaces is not None:
        replaces.revoked_at = now
        replaces.replaced_by_id = row.id
    db.commit()


def _revoke_all_refresh_tokens(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    db.commit()


def issue_token_pair(db: Session, user: User, org: Organization | None = None, ent: Entitlements | None = None) -> dict:
    claims = _build_claims(user, org, ent)
    access_token = jwt_service.create_access_token(user.id, claims=claims)
    refresh_token = jwt_service.create_refresh_token(user.id)
    _store_refresh_token(db, user.id, refresh_token)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "org": org,
        "entitlements": ent,
    }


def refresh_access_token(db: Session, raw_refresh_token: str) -> dict:
    """Rotates the refresh token on every call — see `RefreshToken`'s
    docstring. A token presented a second time (already rotated, or already
    logged out) is treated as a possible theft signal: every other live
    refresh token for that user is revoked too, so a stolen-and-replayed
    token can't quietly coexist with the legitimate session."""
    user_id = jwt_service.decode_token(raw_refresh_token, expected_type="refresh")
    token_hash = jwt_service.hash_refresh_token(raw_refresh_token)
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if row is None:
        raise UnauthorizedError("Refresh token not recognized")
    if row.revoked_at is not None:
        _revoke_all_refresh_tokens(db, row.user_id)
        raise UnauthorizedError("Refresh token has already been used; all sessions have been signed out")
    if _as_aware_utc(row.expires_at) < datetime.now(timezone.utc):
        raise UnauthorizedError("Refresh token has expired")

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User for this token no longer exists")

    org = _refresh_org(db, user)
    if org is None and not user.is_platform_admin:
        # Same outcome as login for a user with no (single) workspace: sign in
        # again rather than receive a token that every tenant route refuses.
        raise UnauthorizedError("No organization found for this account; sign in again")
    ent = entitlements_module.resolve(db, org, user_id=user.id) if org is not None else None
    claims = _build_claims(user, org, ent)

    access_token = jwt_service.create_access_token(user.id, claims=claims)
    new_refresh_token = jwt_service.create_refresh_token(user.id)
    _store_refresh_token(db, user.id, new_refresh_token, replaces=row)

    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
        "org": org,
        "entitlements": ent,
    }


def logout(db: Session, raw_refresh_token: str) -> None:
    """Best-effort and idempotent: an unknown, already-revoked, or malformed
    token still results in a successful logout from the caller's point of
    view — the goal is just to make sure this token can't be used again, and
    if it already can't be, there's nothing to do."""
    token_hash = jwt_service.hash_refresh_token(raw_refresh_token)
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if row is not None and row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        db.commit()


def switch_org(db: Session, user: User, org_id: uuid.UUID) -> dict:
    membership = db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.org_id == org_id))
    if membership is None:
        raise ForbiddenError("You are not a member of that organization")

    org = db.get(Organization, org_id)
    ent = entitlements_module.resolve(db, org, user_id=user.id)
    user.last_org_id = org.id
    db.commit()
    return issue_token_pair(db, user, org, ent)


def get_me_context(db: Session, user: User, claims: dict) -> dict:
    # The token's org_id is the only source of the active workspace. Falling
    # back to `last_org_id` for an org-less (platform) token made the UI show
    # a workspace the token couldn't use: every /portfolio call then failed
    # with 403 "requires a workspace" on an empty-looking dashboard.
    org_id_claim = claims.get("org_id")
    org: Organization | None = None
    if org_id_claim:
        org = db.get(Organization, uuid.UUID(org_id_claim))

    ent = None
    if org is not None:
        ent = entitlements_module.resolve(db, org, user_id=user.id)
        token_ent_ver = claims.get("ent_ver")
        if token_ent_ver is not None and token_ent_ver != org.entitlements_ver:
            raise ConflictError(
                "Your organization's entitlements changed; refresh your session",
                extra={"code": "entitlements_stale"},
            )

    return {
        "user": user,
        "org": org,
        "entitlements": ent,
        "is_platform_admin": user.is_platform_admin,
        "platform_role": user.platform_role,
    }


def change_password(
    db: Session, user: User, current_password: str, new_password: str, keep_refresh_token: str | None = None
) -> None:
    """Replace the password after checking the current one. Every other
    session is signed out; the caller's own (its refresh token) stays."""
    if not verify_password(current_password, user.password_hash):
        # 422, not 401: a 401 tells the client its session expired.
        raise ValidationAppError("Current password is incorrect")
    user.password_hash = hash_password(new_password)
    stmt = update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
    if keep_refresh_token:
        stmt = stmt.where(RefreshToken.token_hash != jwt_service.hash_refresh_token(keep_refresh_token))
    db.execute(stmt.values(revoked_at=datetime.now(timezone.utc)))
    db.commit()
