import uuid

from sqlalchemy.orm import Session

from app.db.models.investor_profile import InvestorProfile
from app.model_portfolio.schemas import ModelPortfolioRequest


def get_profile(db: Session, org_id: uuid.UUID) -> InvestorProfile | None:
    return db.get(InvestorProfile, org_id)


def upsert_profile(db: Session, org_id: uuid.UUID, payload: ModelPortfolioRequest) -> InvestorProfile:
    fields = payload.model_dump()
    profile = db.get(InvestorProfile, org_id)
    if profile is None:
        profile = InvestorProfile(org_id=org_id, **fields)
        db.add(profile)
    else:
        for key, value in fields.items():
            setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile
