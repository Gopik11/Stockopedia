from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.session import get_db
from app.db.models.user import User
from app.model_portfolio import screening
from app.model_portfolio.schemas import ModelPortfolioRequest, ModelPortfolioResponse, SectorListResponse
from app.model_portfolio.service import build_model_portfolio

router = APIRouter(prefix="/model_portfolio", tags=["model_portfolio"])


@router.get("/sectors", response_model=SectorListResponse)
def list_sectors(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> SectorListResponse:
    return SectorListResponse(sectors=screening.list_classified_sectors(db))


@router.post("/build", response_model=ModelPortfolioResponse)
def build(
    payload: ModelPortfolioRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> ModelPortfolioResponse:
    result = build_model_portfolio(db, payload)
    return ModelPortfolioResponse(**result)
