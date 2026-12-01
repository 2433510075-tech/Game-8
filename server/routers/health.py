# -*- coding: utf-8 -*-
from fastapi import APIRouter

from ..config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    """Dùng cho kiểm tra deploy (Render/Railway) và để game biết server còn sống."""
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "version": s.version}
