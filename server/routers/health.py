# -*- coding: utf-8 -*-
from fastapi import APIRouter
from sqlalchemy import text

from ..config import get_settings
from ..db import engine

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    """Dùng cho kiểm tra deploy (Render/Railway). Luôn trả 200; trường db cho biết DB có nối được không."""
    s = get_settings()
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        db = "ok"
    except Exception:
        db = "error"
    return {"status": "ok", "app": s.app_name, "version": s.version, "db": db}
