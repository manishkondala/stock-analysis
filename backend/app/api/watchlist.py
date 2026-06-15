"""Watchlist CRUD endpoints."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.core import db

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


class WatchlistImport(BaseModel):
    symbols: list[str]
    replace: bool = False


@router.get("")
def list_all():
    return {"symbols": db.list_watchlist()}


@router.post("/{symbol}")
def add(symbol: str):
    db.add_watch(symbol)
    return {"ok": True, "symbol": symbol.upper()}


@router.delete("/{symbol}")
def remove(symbol: str):
    db.remove_watch(symbol)
    return {"ok": True}


@router.post("/bulk-import")
def bulk_import(payload: WatchlistImport):
    if payload.replace:
        for s in db.list_watchlist():
            db.remove_watch(s)
    for s in payload.symbols:
        db.add_watch(s)
    return {"ok": True, "count": len(payload.symbols)}
