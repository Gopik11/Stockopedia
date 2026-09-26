import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, PaymentRequiredError
from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.user import User
from app.entitlements import Entitlements


def _require_membership(db: Session, org_id: uuid.UUID, user_id: uuid.UUID) -> Membership:
    membership = db.scalar(select(Membership).where(Membership.org_id == org_id, Membership.user_id == user_id))
    if membership is None:
        raise ForbiddenError("You are not a member of that organization")
    return membership


def _require_owner(db: Session, org_id: uuid.UUID, user_id: uuid.UUID) -> Membership:
    membership = _require_membership(db, org_id, user_id)
    if membership.role != "owner":
        raise ForbiddenError("Only the organization owner can manage members")
    return membership


def list_members(db: Session, org: Organization) -> list[tuple[Membership, User]]:
    rows = db.execute(
        select(Membership, User).join(User, User.id == Membership.user_id).where(Membership.org_id == org.id)
    ).all()
    return [(row[0], row[1]) for row in rows]


def invite_member(
    db: Session, org: Organization, ent: Entitlements, acting_user: User, email: str, role: str
) -> tuple[Membership, User]:
    _require_owner(db, org.id, acting_user.id)

    if ent.seat_limit is not None and ent.seats_used >= ent.seat_limit:
        raise PaymentRequiredError(
            "Seat limit reached for this plan — upgrade or remove a member first",
            extra={"seat_limit": ent.seat_limit, "seats_used": ent.seats_used},
        )

    target_user = db.scalar(select(User).where(User.email == email))
    if target_user is None:
        # No invite-token/email flow yet (Phase A scope) — the invitee has to
        # already have a StockNova account. See backend README follow-ups.
        raise NotFoundError(f"No StockNova account exists yet for {email} — ask them to register, then invite again")

    existing = _members_lookup(db, org.id, target_user.id)
    if existing is not None:
        raise ConflictError(f"{email} is already a member of this organization")

    membership = Membership(org_id=org.id, user_id=target_user.id, role=role)
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return membership, target_user


def _members_lookup(db: Session, org_id: uuid.UUID, user_id: uuid.UUID) -> Membership | None:
    return db.scalar(select(Membership).where(Membership.org_id == org_id, Membership.user_id == user_id))


def update_member_role(db: Session, org: Organization, acting_user: User, target_user_id: uuid.UUID, role: str) -> Membership:
    _require_owner(db, org.id, acting_user.id)

    membership = _members_lookup(db, org.id, target_user_id)
    if membership is None:
        raise NotFoundError("No such member in this organization")
    if membership.user_id == acting_user.id and role != "owner":
        raise ConflictError("Cannot demote yourself as the organization's only guaranteed owner")

    membership.role = role
    db.commit()
    db.refresh(membership)
    return membership
