# -*- coding: utf-8 -*-
"""Endpoint quản trị. Mọi route trong router này đều bắt buộc đăng nhập bằng tài khoản admin.

Mục 6: quản lý user (danh sách, đổi role, khóa/mở khóa, xóa).
CRUD kịch bản (mục 10) nằm ở routers/scenarios.py (admin_router).

Quy tắc an toàn: admin không được tự đổi role, tự khóa hay tự xóa chính mình
(tránh để hệ thống không còn ai là admin).
"""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..db import get_db
from ..models import ScenarioRow, User

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/ping")
def ping(user: User = Depends(require_admin)):
    """Trang admin.html gọi route này để biết token hiện tại có phải admin không."""
    return {"ok": True, "username": user.username, "role": user.role}


class UserPatch(BaseModel):
    role: Optional[Literal["player", "admin"]] = None
    is_active: Optional[bool] = None

    @model_validator(mode="after")
    def _need_one(self):
        if self.role is None and self.is_active is None:
            raise ValueError("Cần gửi ít nhất một trường: role hoặc is_active")
        return self


def _user_row(u):
    return {"id": u.id, "username": u.username, "role": u.role, "is_active": u.is_active,
            "created_at": u.created_at.isoformat() if u.created_at else None}


def _get_target(db, uid):
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(status_code=404, detail="Không có người dùng này")
    return u


@router.get("/users")
def list_users(q: str = Query("", max_length=64), limit: int = Query(50, ge=1, le=200),
               offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    stmt = select(User)
    count_stmt = select(func.count()).select_from(User)
    q = q.strip().lower()
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        stmt = stmt.where(User.username.like(like, escape="\\"))
        count_stmt = count_stmt.where(User.username.like(like, escape="\\"))
    total = db.scalar(count_stmt)
    rows = db.scalars(stmt.order_by(User.id).limit(limit).offset(offset)).all()
    return {"total": total, "items": [_user_row(u) for u in rows]}


@router.patch("/users/{uid}")
def patch_user(uid: int, body: UserPatch, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _get_target(db, uid)
    if u.id == me.id:
        raise HTTPException(status_code=400, detail="Không thể tự đổi quyền hoặc tự khóa chính mình")
    if body.role is not None:
        u.role = body.role
    if body.is_active is not None:
        u.is_active = body.is_active
    db.commit()
    return _user_row(u)


@router.delete("/users/{uid}", status_code=204)
def delete_user(uid: int, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _get_target(db, uid)
    if u.id == me.id:
        raise HTTPException(status_code=400, detail="Không thể tự xóa chính mình")
    # Kịch bản do user này tạo vẫn giữ lại, chỉ bỏ liên kết người tạo (tránh lỗi khóa ngoại trên PostgreSQL).
    db.execute(update(ScenarioRow).where(ScenarioRow.created_by == u.id).values(created_by=None))
    db.delete(u)
    db.commit()
