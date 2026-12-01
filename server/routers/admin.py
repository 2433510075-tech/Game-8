# -*- coding: utf-8 -*-
"""Endpoint quản trị. Mọi route trong router này đều bắt buộc đăng nhập bằng tài khoản admin.
Mục 6 (quản lý user) và mục 10 (CRUD kịch bản) sẽ thêm route vào đây."""
from fastapi import APIRouter, Depends

from ..auth import require_admin
from ..models import User

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/ping")
def ping(user: User = Depends(require_admin)):
    """Trang admin.html gọi route này để biết token hiện tại có phải admin không."""
    return {"ok": True, "username": user.username, "role": user.role}
