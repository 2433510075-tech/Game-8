# -*- coding: utf-8 -*-
"""Đọc kịch bản qua API (chỉ đọc; CRUD cho admin làm ở mục 10)."""
from fastapi import APIRouter, HTTPException

from game.library import Library
from game.save_api import MemoryBackend

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


def _library():
    # Chỉ nạp kịch bản có sẵn trong scenarios/; không đụng thư mục scenarios/user của máy chơi.
    return Library(user_backend=MemoryBackend())


@router.get("")
def list_scenarios():
    return {"items": _library().list()}


@router.get("/{sid}")
def get_scenario(sid: str):
    scn = _library().get(sid)
    if scn is None:
        raise HTTPException(status_code=404, detail="Không có kịch bản '%s'" % sid)
    return scn
