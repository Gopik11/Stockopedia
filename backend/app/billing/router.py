"""Public billing surface. `/billing/stripe/webhook` is deliberately not here
yet — Stripe integration is a deferred phase (see backend README's "Editions
and billing" section); manual/superadmin-provisioned subscriptions fully
function without it."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.billing.schemas import PlanRead
from app.db.models.plan import Plan
from app.db.session import get_db

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/plans", response_model=list[PlanRead])
def list_public_plans(db: Session = Depends(get_db)) -> list[PlanRead]:
    plans = db.scalars(
        select(Plan).where(Plan.is_public.is_(True), Plan.active.is_(True)).order_by(Plan.price_cents)
    ).all()
    return [PlanRead.model_validate(plan) for plan in plans]
