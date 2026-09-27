import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_org_context, get_current_user
from app.auth.schemas import EntitlementsRead
from app.core.exceptions import NotFoundError
from app.db.models.organization import Organization
from app.db.models.user import User
from app.db.session import get_db
from app.entitlements import Entitlements
from app.orgs import service
from app.orgs.schemas import InviteRequest, InviteResponse, MemberRead, MembersResponse, OrgOverview, UpdateMemberRequest

router = APIRouter(prefix="/org", tags=["org"])


def _entitlements_read(ent: Entitlements) -> EntitlementsRead:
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


def _require_org(context: dict) -> tuple[Organization, Entitlements]:
    org = context["org"]
    ent = context["entitlements"]
    if org is None or ent is None:
        raise NotFoundError("No organization for this account")
    return org, ent


@router.get("", response_model=OrgOverview)
def get_org(context: dict = Depends(get_current_org_context)) -> OrgOverview:
    org, ent = _require_org(context)
    return OrgOverview(
        id=org.id,
        name=org.name,
        display_name=org.display_name,
        slug=org.slug,
        kind=org.kind,
        status=org.status,
        role=ent.role,
        entitlements=_entitlements_read(ent),
    )


@router.get("/members", response_model=MembersResponse)
def get_members(context: dict = Depends(get_current_org_context), db: Session = Depends(get_db)) -> MembersResponse:
    org, ent = _require_org(context)
    rows = service.list_members(db, org)
    return MembersResponse(
        members=[MemberRead(user_id=user.id, email=user.email, role=membership.role) for membership, user in rows],
        seat_limit=ent.seat_limit,
        seats_used=ent.seats_used,
    )


@router.post("/invites", response_model=InviteResponse, status_code=201)
def invite(
    payload: InviteRequest,
    current_user: User = Depends(get_current_user),
    context: dict = Depends(get_current_org_context),
    db: Session = Depends(get_db),
) -> InviteResponse:
    org, ent = _require_org(context)
    membership, target_user = service.invite_member(db, org, ent, current_user, payload.email, payload.role)
    return InviteResponse(added=True, member=MemberRead(user_id=target_user.id, email=target_user.email, role=membership.role))


@router.patch("/members/{user_id}", response_model=MemberRead)
def patch_member(
    user_id: uuid.UUID,
    payload: UpdateMemberRequest,
    current_user: User = Depends(get_current_user),
    context: dict = Depends(get_current_org_context),
    db: Session = Depends(get_db),
) -> MemberRead:
    org, _ent = _require_org(context)
    membership = service.update_member_role(db, org, current_user, user_id, payload.role)
    target_user = db.get(User, user_id)
    return MemberRead(user_id=user_id, email=target_user.email, role=membership.role)
