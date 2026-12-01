# -*- coding: utf-8 -*-
"""Lưu tiến độ và kết quả theo người chơi ẩn danh (player_id do game tự sinh; đăng nhập làm ở mục 4)."""
import json
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Run, Save

router = APIRouter(prefix="/players/{pid}", tags=["players"])

PID = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{8,64}$")]
SLOT = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,32}$")]
MAX_STATE_BYTES = 200_000


class SaveIn(BaseModel):
    state: dict


class RunIn(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=64)
    ending: Literal["A", "B", "C", "D"]
    empathy: int = Field(ge=0, le=100)
    professionalism: int = Field(ge=0, le=100)
    trust: int = Field(ge=0, le=100)


def _now():
    return datetime.now(timezone.utc)


@router.put("/saves/{slot}")
def put_save(pid: PID, slot: SLOT, body: SaveIn, db: Session = Depends(get_db)):
    raw = json.dumps(body.state, ensure_ascii=False)
    if len(raw.encode("utf-8")) > MAX_STATE_BYTES:
        raise HTTPException(status_code=413, detail="Dữ liệu lưu quá lớn")
    now = _now()
    row = db.get(Save, (pid, slot))
    if row is None:
        db.add(Save(player_id=pid, slot=slot, state=raw, updated_at=now))
    else:
        row.state = raw
        row.updated_at = now
    db.commit()
    return {"slot": slot, "updated_at": now.isoformat()}


@router.get("/saves")
def list_saves(pid: PID, db: Session = Depends(get_db)):
    rows = db.scalars(select(Save).where(Save.player_id == pid).order_by(Save.slot)).all()
    return {"items": [{"slot": r.slot, "updated_at": r.updated_at.isoformat()} for r in rows]}


@router.get("/saves/{slot}")
def get_save(pid: PID, slot: SLOT, db: Session = Depends(get_db)):
    row = db.get(Save, (pid, slot))
    if row is None:
        raise HTTPException(status_code=404, detail="Chưa có dữ liệu lưu ở ô '%s'" % slot)
    return {"slot": row.slot, "state": json.loads(row.state), "updated_at": row.updated_at.isoformat()}


@router.delete("/saves/{slot}", status_code=204)
def delete_save(pid: PID, slot: SLOT, db: Session = Depends(get_db)):
    row = db.get(Save, (pid, slot))
    if row is not None:
        db.delete(row)
        db.commit()


@router.post("/runs", status_code=201)
def add_run(pid: PID, body: RunIn, db: Session = Depends(get_db)):
    row = Run(player_id=pid, scenario_id=body.scenario_id, ending=body.ending,
              empathy=body.empathy, professionalism=body.professionalism, trust=body.trust,
              created_at=_now())
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.get("/runs")
def list_runs(pid: PID, limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.scalars(select(Run).where(Run.player_id == pid).order_by(Run.id.desc()).limit(limit)).all()
    return {"items": [{
        "id": r.id, "scenario_id": r.scenario_id, "ending": r.ending,
        "empathy": r.empathy, "professionalism": r.professionalism, "trust": r.trust,
        "created_at": r.created_at.isoformat(),
    } for r in rows]}
