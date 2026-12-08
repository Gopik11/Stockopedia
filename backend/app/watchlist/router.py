"""User watchlist endpoints.

Hardened against the production 500s observed on GET/POST /watchlist:
- response fields are always plain JSON types (str UUID, ISO datetime)
- missing table / DB errors surface a clear message instead of a generic 500
"""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError, ProgrammingError, OperationalError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.models.user import User
from app.db.models.watchlist import WatchlistItem
from app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/watchlist", tags=["watchlist"])


class WatchlistItemRead(BaseModel):
    id: str
    symbol: str
    notes: str | None = None
    created_at: str | None = None


class WatchlistItemCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    notes: str | None = Field(None, max_length=500)


def _to_read(item: WatchlistItem) -> WatchlistItemRead:
    created = item.created_at
    if created is not None:
        try:
            created_s = created.isoformat()
        except Exception:
            created_s = str(created)
    else:
        created_s = None
    return WatchlistItemRead(
        id=str(item.id),
        symbol=item.symbol,
        notes=item.notes,
        created_at=created_s,
    )


def _db_error(exc: Exception) -> HTTPException:
    logger.exception("watchlist DB error: %s", exc)
    name = type(exc).__name__
    msg = str(exc)
    # Missing relation is the usual cause when migration 0028 never applied.
    if isinstance(exc, (ProgrammingError, OperationalError)) and (
        "watchlist_items" in msg or "does not exist" in msg.lower()
    ):
        return HTTPException(
            status_code=503,
            detail="Watchlist storage is not ready (run alembic upgrade head).",
        )
    return HTTPException(status_code=500, detail=f"Watchlist error ({name})")


@router.get("", response_model=list[WatchlistItemRead])
def list_watchlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WatchlistItemRead]:
    try:
        org_id = current_user.last_org_id
        q = db.query(WatchlistItem).filter(WatchlistItem.user_id == current_user.id)
        if org_id is not None:
            q = q.filter(WatchlistItem.org_id == org_id)
        else:
            q = q.filter(WatchlistItem.org_id.is_(None))
        rows = q.order_by(WatchlistItem.created_at.desc()).all()
        return [_to_read(r) for r in rows]
    except Exception as exc:
        raise _db_error(exc) from exc


@router.post("", response_model=WatchlistItemRead, status_code=201)
def add_to_watchlist(
    payload: WatchlistItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WatchlistItemRead:
    symbol = payload.symbol.strip().upper()
    if not symbol:
        raise HTTPException(status_code=422, detail="Symbol is required")
    org_id = current_user.last_org_id

    try:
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
        db.commit()
        db.refresh(item)
        return _to_read(item)
    except IntegrityError:
        db.rollback()
        # Race on unique (user, org, symbol) — return the existing row.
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
        raise HTTPException(status_code=409, detail="Symbol already on watchlist")
    except Exception as exc:
        db.rollback()
        raise _db_error(exc) from exc


@router.delete("/{item_id}", status_code=204)
def remove_from_watchlist(
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        item = (
            db.query(WatchlistItem)
            .filter(WatchlistItem.id == item_id, WatchlistItem.user_id == current_user.id)
            .first()
        )
        if item:
            db.delete(item)
            db.commit()
    except Exception as exc:
        db.rollback()
        raise _db_error(exc) from exc
