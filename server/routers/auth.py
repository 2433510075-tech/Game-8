# -*- coding: utf-8 -*-
"""Đăng ký, đăng nhập, xem tài khoản hiện tại. Tài khoản mới luôn có role 'player'."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import DUMMY_HASH, create_token, get_current_user, hash_password, verify_password
from ..db import get_db
from ..models import User

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterIn(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,32}$")
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


def _user_out(u):
    return {"id": u.id, "username": u.username, "role": u.role}


def _token_out(u):
    return {"access_token": create_token(u), "token_type": "bearer", "user": _user_out(u)}


@router.post("/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    name = body.username.lower()
    if db.scalar(select(User).where(User.username == name)) is not None:
        raise HTTPException(status_code=409, detail="Tên đăng nhập đã có người dùng")
    user = User(username=name, password_hash=hash_password(body.password), role="player",
                is_active=True, created_at=datetime.now(timezone.utc))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Tên đăng nhập đã có người dùng")
    return _token_out(user)


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username.lower()))
    ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not ok:
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập hoặc mật khẩu")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa")
    return _token_out(user)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _user_out(user)
