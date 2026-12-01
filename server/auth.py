# -*- coding: utf-8 -*-
"""Băm mật khẩu (scrypt của Python), tạo/kiểm tra JWT, lấy user đang đăng nhập."""
import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

ALGORITHM = "HS256"
TOKEN_HOURS = 24 * 7
_bearer = HTTPBearer(auto_error=False)


def _b64(b):
    return base64.b64encode(b).decode("ascii")


def hash_password(password):
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$%s$%s" % (_b64(salt), _b64(dk))


def verify_password(password, stored):
    try:
        scheme, salt_b64, dk_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2 ** 14, r=8, p=1, dklen=len(expected))
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


DUMMY_HASH = hash_password("khong-ai-dung-mat-khau-nay")   # để đăng nhập sai user cũng tốn thời gian như sai mật khẩu


def _secret():
    secret = get_settings().jwt_secret
    if not secret:
        raise HTTPException(status_code=503, detail="Server chưa cấu hình JWT_SECRET")
    return secret


def create_token(user):
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user.id), "iat": now, "exp": now + timedelta(hours=TOKEN_HOURS)}
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def get_current_user(cred: HTTPAuthorizationCredentials = Depends(_bearer),
                     db: Session = Depends(get_db)):
    if cred is None:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập",
                            headers={"WWW-Authenticate": "Bearer"})
    try:
        data = jwt.decode(cred.credentials, _secret(), algorithms=[ALGORITHM])
        uid = int(data["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn",
                            headers={"WWW-Authenticate": "Bearer"})
    user = db.get(User, uid)
    if user is None:
        raise HTTPException(status_code=401, detail="Tài khoản không tồn tại")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa")
    return user


def require_admin(user: User = Depends(get_current_user)):
    """Dùng cho mọi endpoint quản trị: chưa đăng nhập -> 401, không phải admin -> 403."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Chỉ quản trị viên mới được dùng chức năng này")
    return user
