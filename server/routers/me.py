# -*- coding: utf-8 -*-
"""Mục 7: lưu tiến độ theo tài khoản đăng nhập (đổi máy, đổi trình duyệt vẫn chơi tiếp được).

Khác với /players/{pid}/saves (người chơi ẩn danh): ở đây user được xác định bằng JWT,
không ai đọc hay ghi đè được tiến độ của người khác.
Dữ liệu dùng chung bảng saves, player_id có dạng "u:<id>" (dấu ':' không hợp lệ với pid ẩn danh nên không bao giờ trùng).
"""
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import Save, User
from .players import MAX_STATE_BYTES, SLOT, SaveIn

router = APIRouter(prefix="/me", tags=["me"])


def _pid(user):
    return "u:%d" % user.id


@router.put("/saves/{slot}")
def put_my_save(slot: SLOT, body: SaveIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    raw = json.dumps(body.state, ensure_ascii=False)
    if len(raw.encode("utf-8")) > MAX_STATE_BYTES:
        raise HTTPException(status_code=413, detail="Dữ liệu lưu quá lớn")
    now = datetime.now(timezone.utc)
    row = db.get(Save, (_pid(user), slot))
    if row is None:
        db.add(Save(player_id=_pid(user), slot=slot, state=raw, updated_at=now))
    else:
        row.state = raw
        row.updated_at = now
    db.commit()
    return {"slot": slot, "updated_at": now.isoformat()}


@router.get("/saves")
def list_my_saves(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Save).where(Save.player_id == _pid(user)).order_by(Save.slot)).all()
    return {"items": [{"slot": r.slot, "updated_at": r.updated_at.isoformat()} for r in rows]}


@router.get("/saves/{slot}")
def get_my_save(slot: SLOT, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(Save, (_pid(user), slot))
    if row is None:
        raise HTTPException(status_code=404, detail="Chưa có dữ liệu lưu ở ô '%s'" % slot)
    return {"slot": row.slot, "state": json.loads(row.state), "updated_at": row.updated_at.isoformat()}


@router.delete("/saves/{slot}", status_code=204)
def delete_my_save(slot: SLOT, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(Save, (_pid(user), slot))
    if row is not None:
        db.delete(row)
        db.commit()
