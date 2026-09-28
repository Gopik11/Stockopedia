import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_org_id, get_current_user, require_write_access
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.db.models.user import User
from app.model_portfolio import profile_crud, screening
from app.model_portfolio.schemas import (
    InvestorProfileRead,
    ModelPortfolioRequest,
    ModelPortfolioResponse,
    SectorListResponse,
)
from app.model_portfolio.service import build_model_portfolio

router = APIRouter(prefix="/model_portfolio", tags=["model_portfolio"])


@router.get("/sectors", response_model=SectorListResponse)
def list_sectors(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> SectorListResponse:
    return SectorListResponse(sectors=screening.list_classified_sectors(db))


@router.get("/profile", response_model=InvestorProfileRead)
def get_profile(db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)) -> InvestorProfileRead:
    profile = profile_crud.get_profile(db, org_id)
    if profile is None:
        raise NotFoundError("No saved investor profile yet — build a model portfolio to create one")
    return InvestorProfileRead.model_validate(profile)


@router.post("/build", response_model=ModelPortfolioResponse)
def build(
    payload: ModelPortfolioRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(require_write_access),
) -> ModelPortfolioResponse:
    result = build_model_portfolio(db, payload)
    profile_crud.upsert_profile(db, org_id, payload)
    return ModelPortfolioResponse(**result)
