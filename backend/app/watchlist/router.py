from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.models.user import User
from app.db.models.watchlist import WatchlistItem
from app.db.session import get_db

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


class WatchlistItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    symbol: str
    notes: str | None = None
    # Must be datetime (not str): ORM returns datetime and Pydantic v2 rejects str coercion → 500.
    created_at: datetime | None = None


class WatchlistItemCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    notes: str | None = Field(None, max_length=500)


def _to_read(item: WatchlistItem) -> WatchlistItemRead:
    return WatchlistItemRead.model_validate(item)


@router.get("", response_model=list[WatchlistItemRead])
def list_watchlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WatchlistItemRead]:
    org_id = current_user.last_org_id
    q = db.query(WatchlistItem).filter(WatchlistItem.user_id == current_user.id)
    if org_id is not None:
        q = q.filter(WatchlistItem.org_id == org_id)
    else:
        q = q.filter(WatchlistItem.org_id.is_(None))
    rows = q.order_by(WatchlistItem.created_at.desc()).all()
    return [_to_read(r) for r in rows]


@router.post("", response_model=WatchlistItemRead, status_code=201)
def add_to_watchlist(
    payload: WatchlistItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WatchlistItemRead:
    symbol = payload.symbol.strip().upper()
    org_id = current_user.last_org_id

    existing = (
        db.query(WatchlistItem)
        .filter(
            WatchlistItem.user_id == current_user.id,
            WatchlistItem.org_id == org_id,
            WatchlistItem.symbol == symbol,
        )
        .first()
    )
    if existing:
        return _to_read(existing)

    item = WatchlistItem(
        user_id=current_user.id,
        org_id=org_id,
        symbol=symbol,
        notes=payload.notes,
    )
    db.add(item)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save watchlist item") from exc
    db.refresh(item)
    return _to_read(item)


@router.delete("/{item_id}", status_code=204)
def remove_from_watchlist(
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    item = (
        db.query(WatchlistItem)
        .filter(WatchlistItem.id == item_id, WatchlistItem.user_id == current_user.id)
        .first()
    )
    if item:
        db.delete(item)
        db.commit()
