"""Portfolio CRUD endpoints — backed by SQLite for persistence."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core import db

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


class HoldingIn(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=10)
    shares: float = Field(..., gt=0)
    costBasis: float | None = Field(default=None, ge=0)


class HoldingPatch(BaseModel):
    shares: float | None = Field(default=None, ge=0)
    costBasis: float | None = Field(default=None, ge=0)


class BulkImportPayload(BaseModel):
    holdings: list[HoldingIn]
    replace: bool = False


@router.get("")
def list_holdings():
    return {"holdings": db.list_portfolio()}


@router.post("")
def add_holding(payload: HoldingIn):
    rec = db.upsert_holding(payload.symbol, payload.shares, payload.costBasis)
    return rec


@router.patch("/{symbol}")
def update_holding(symbol: str, patch: HoldingPatch):
    if patch.shares is None and patch.costBasis is None:
        raise HTTPException(status_code=400, detail="No fields to update")
    rec = db.update_holding(symbol, shares=patch.shares, cost_basis=patch.costBasis)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"{symbol} not found")
    return rec


@router.delete("/{symbol}")
def delete_holding(symbol: str):
    if not db.delete_holding(symbol):
        raise HTTPException(status_code=404, detail=f"{symbol} not found")
    return {"ok": True}


@router.delete("")
def clear_all():
    db.clear_portfolio()
    return {"ok": True}


@router.post("/bulk-import")
def bulk_import(payload: BulkImportPayload):
    """Migration helper — imports a list of holdings (e.g. from old localStorage).
    If `replace=true`, clears existing first.
    """
    if payload.replace:
        db.clear_portfolio()
    for h in payload.holdings:
        db.upsert_holding(h.symbol, h.shares, h.costBasis)
    return {"ok": True, "count": len(payload.holdings)}
