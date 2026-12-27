"""Named watchlist endpoints.

Lists are first-class: users can save, rename, switch and delete collections.
Items always belong to a list_id. A Default list is auto-created per workspace.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_org_id, get_current_user, require_write_access
from app.db.models.user import User
from app.db.models.watchlist import Watchlist, WatchlistItem
from app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/watchlist", tags=["watchlist"])

DEFAULT_LIST_NAME = "Default"


class WatchlistRead(BaseModel):
    id: str
    name: str
    item_count: int = 0
    created_at: str | None = None
    updated_at: str | None = None


class WatchlistCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)


class WatchlistUpdate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)


class WatchlistItemRead(BaseModel):
    id: str
    list_id: str
    symbol: str
    notes: str | None = None
    created_at: str | None = None


class WatchlistItemCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    list_id: str | None = None
    notes: str | None = Field(None, max_length=500)


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    try:
        return dt.isoformat()
    except Exception:
        return str(dt)


def _db_error(exc: Exception) -> HTTPException:
    logger.exception("watchlist DB error: %s", exc)
    msg = str(exc)
    if isinstance(exc, (ProgrammingError, OperationalError)) and (
        "watchlist" in msg.lower() or "does not exist" in msg.lower()
    ):
        return HTTPException(
            status_code=503,
            detail="Watchlist storage is not ready (run alembic upgrade head).",
        )
    return HTTPException(status_code=500, detail=f"Watchlist error ({type(exc).__name__})")


def _list_q(db: Session, user: User, org_id: UUID):
    return db.query(Watchlist).filter(Watchlist.user_id == user.id, Watchlist.org_id == org_id)


def _ensure_default_list(db: Session, user: User, org_id: UUID) -> Watchlist:
    existing = _list_q(db, user, org_id).filter(Watchlist.name == DEFAULT_LIST_NAME).first()
    if existing:
        return existing
    wl = Watchlist(id=uuid4(), user_id=user.id, org_id=org_id, name=DEFAULT_LIST_NAME)
    db.add(wl)
    db.commit()
    db.refresh(wl)
    return wl


def _get_owned_list(db: Session, user: User, org_id: UUID, list_id: UUID) -> Watchlist:
    wl = _list_q(db, user, org_id).filter(Watchlist.id == list_id).first()
    if not wl:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    return wl

def _to_list_read(db: Session, wl: Watchlist) -> WatchlistRead:
    count = db.query(WatchlistItem).filter(WatchlistItem.list_id == wl.id).count()
    return WatchlistRead(
        id=str(wl.id),
        name=wl.name,
        item_count=count,
        created_at=_iso(wl.created_at),
        updated_at=_iso(wl.updated_at),
    )


def _to_item_read(item: WatchlistItem) -> WatchlistItemRead:
    return WatchlistItemRead(
        id=str(item.id),
        list_id=str(item.list_id),
        symbol=item.symbol,
        notes=item.notes,
        created_at=_iso(item.created_at),
    )


# ---- Named lists (registered before /{item_id}) --------------------------------


@router.get("/lists", response_model=list[WatchlistRead])
def list_watchlists(
    current_user: User = Depends(get_current_user),
    org_id: UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
) -> list[WatchlistRead]:
    try:
        _ensure_default_list(db, current_user, org_id)
        rows = _list_q(db, current_user, org_id).order_by(Watchlist.updated_at.desc()).all()
        return [_to_list_read(db, r) for r in rows]
    except HTTPException:
        raise
    except Exception as exc:
        raise _db_error(exc) from exc


@router.post("/lists", response_model=WatchlistRead, status_code=201)
def create_watchlist(
    payload: WatchlistCreate,
    current_user: User = Depends(get_current_user),
    org_id: UUID = Depends(require_write_access),
    db: Session = Depends(get_db),
) -> WatchlistRead:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Name is required")
    try:
        wl = Watchlist(
            id=uuid4(),
            user_id=current_user.id,
            org_id=org_id,
            name=name[:80],
        )
        db.add(wl)
        db.commit()
        db.refresh(wl)
        return _to_list_read(db, wl)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A watchlist with that name already exists")
    except Exception as exc:
        db.rollback()
        raise _db_error(exc) from exc


@router.patch("/lists/{list_id}", response_model=WatchlistRead)
def rename_watchlist(
    list_id: UUID,
    payload: WatchlistUpdate,
    current_user: User = Depends(get_current_user),
    org_id: UUID = Depends(require_write_access),
    db: Session = Depends(get_db),
) -> WatchlistRead:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Name is required")
    try:
        wl = _get_owned_list(db, current_user, org_id, list_id)
        wl.name = name[:80]
        wl.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(wl)
        return _to_list_read(db, wl)
    except HTTPException:
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A watchlist with that name already exists")
    except Exception as exc:
        db.rollback()
        raise _db_error(exc) from exc


@router.delete("/lists/{list_id}", status_code=204)
def delete_watchlist(
    list_id: UUID,
    current_user: User = Depends(get_current_user),
    org_id: UUID = Depends(require_write_access),
    db: Session = Depends(get_db),
) -> None:
    try:
        wl = _get_owned_list(db, current_user, org_id, list_id)
        remaining = _list_q(db, current_user, org_id).count()
        if remaining <= 1:
            raise HTTPException(status_code=400, detail="Cannot delete the last watchlist")
        db.delete(wl)
        db.commit()
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        raise _db_error(exc) from exc


# ---- Items ---------------------------------------------------------------------


@router.get("", response_model=list[WatchlistItemRead])
def list_items(
    list_id: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    org_id: UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
) -> list[WatchlistItemRead]:
    try:
        if list_id:
            wl = _get_owned_list(db, current_user, org_id, UUID(list_id))
        else:
            wl = _ensure_default_list(db, current_user, org_id)
        rows = (
            db.query(WatchlistItem)
            .filter(WatchlistItem.list_id == wl.id)
            .order_by(WatchlistItem.created_at.desc())
            .all()
        )
        return [_to_item_read(r) for r in rows]
    except HTTPException:
        raise
    except Exception as exc:
        raise _db_error(exc) from exc


@router.post("", response_model=WatchlistItemRead, status_code=201)
def add_item(
    payload: WatchlistItemCreate,
    current_user: User = Depends(get_current_user),
    org_id: UUID = Depends(require_write_access),
    db: Session = Depends(get_db),
) -> WatchlistItemRead:
    symbol = payload.symbol.strip().upper()
    if not symbol:
        raise HTTPException(status_code=422, detail="Symbol is required")
    try:
        if payload.list_id:
            wl = _get_owned_list(db, current_user, org_id, UUID(payload.list_id))
        else:
            wl = _ensure_default_list(db, current_user, org_id)

        existing = (
            db.query(WatchlistItem)
            .filter(WatchlistItem.list_id == wl.id, WatchlistItem.symbol == symbol)
            .first()
        )
        if existing:
            return _to_item_read(existing)

        item = WatchlistItem(
            id=uuid4(),
            list_id=wl.id,
            user_id=current_user.id,
            org_id=org_id,
            symbol=symbol,
            notes=payload.notes,
        )
        wl.updated_at = datetime.now(timezone.utc)
        db.add(item)
        db.commit()
        db.refresh(item)
        return _to_item_read(item)
    except HTTPException:
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Symbol already on this watchlist")
    except Exception as exc:
        db.rollback()
        raise _db_error(exc) from exc


@router.delete("/{item_id}", status_code=204)
def remove_item(
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    org_id: UUID = Depends(require_write_access),
    db: Session = Depends(get_db),
) -> None:
    try:
        item = (
            db.query(WatchlistItem)
            .filter(WatchlistItem.id == item_id, WatchlistItem.user_id == current_user.id, WatchlistItem.org_id == org_id)
            .first()
        )
        if item:
            db.delete(item)
            db.commit()
    except Exception as exc:
        db.rollback()
        raise _db_error(exc) from exc
