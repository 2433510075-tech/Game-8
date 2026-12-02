# -*- coding: utf-8 -*-
"""Mục 9 (phần ghi): game gửi sự kiện chơi lên đây.

Quy ước dữ liệu (không đổi schema bảng play_events nên DB đang chạy không cần migrate):
  start   : scenario_id
  choice  : scenario_id, node_id = id node lựa chọn, choice_id = chỉ số phương án ("0", "1", ...)
  ending  : scenario_id, node_id = id node kết cục, choice_id = hạng A-D

Ai chơi cũng gửi được (kể cả khách). Có token hợp lệ thì ghi theo tài khoản ("u:<id>"),
không thì dùng player_id ẩn danh do game tự sinh. Token sai/hết hạn không làm hỏng việc ghi sự kiện.
"""
from datetime import datetime, timezone
from typing import List, Literal, Optional

import jwt
from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from ..auth import ALGORITHM, _secret
from ..db import get_db
from ..models import PlayEvent, User

router = APIRouter(prefix="/events", tags=["analytics"])
_bearer = HTTPBearer(auto_error=False)

MAX_BATCH = 50
ID_PATTERN = r"^[A-Za-z0-9_.:-]{1,64}$"


class EventIn(BaseModel):
    scenario_id: str = Field(pattern=ID_PATTERN)
    event_type: Literal["start", "choice", "ending"]
    node_id: Optional[str] = Field(default=None, pattern=ID_PATTERN)
    choice_id: Optional[str] = Field(default=None, pattern=ID_PATTERN)

    @model_validator(mode="after")
    def _check(self):
        if self.event_type == "choice" and (self.node_id is None or self.choice_id is None or
                                            not self.choice_id.isdigit()):
            raise ValueError("Sự kiện choice cần node_id và choice_id là chỉ số phương án")
        if self.event_type == "ending" and self.choice_id not in ("A", "B", "C", "D"):
            raise ValueError("Sự kiện ending cần choice_id là hạng A-D")
        return self


class EventsIn(BaseModel):
    player_id: Optional[str] = Field(default=None, pattern=r"^[A-Za-z0-9_-]{8,64}$")
    events: List[EventIn] = Field(min_length=1, max_length=MAX_BATCH)


def _optional_user_id(cred, db):
    """Trả về id user nếu token hợp lệ và tài khoản còn hoạt động; ngược lại None (coi như khách)."""
    if cred is None:
        return None
    try:
        data = jwt.decode(cred.credentials, _secret(), algorithms=[ALGORITHM])
        uid = int(data["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
    user = db.get(User, uid)
    return uid if user is not None and user.is_active else None


@router.post("", status_code=201)
def add_events(body: EventsIn, cred: HTTPAuthorizationCredentials = Depends(_bearer),
               db: Session = Depends(get_db)):
    uid = _optional_user_id(cred, db)
    pid = "u:%d" % uid if uid is not None else body.player_id
    if pid is None:
        # Khách mà không có player_id: vẫn nhận nhưng gộp vào một nhóm "ẩn danh" để không mất số liệu.
        pid = "anonymous"
    now = datetime.now(timezone.utc)
    for e in body.events:
        db.add(PlayEvent(player_id=pid, scenario_id=e.scenario_id, event_type=e.event_type,
                         node_id=e.node_id, choice_id=e.choice_id, created_at=now))
    db.commit()
    return {"accepted": len(body.events)}
