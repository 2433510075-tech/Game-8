# -*- coding: utf-8 -*-
"""Test đăng ký / đăng nhập / JWT (cần: pip install fastapi httpx sqlalchemy PyJWT). Dùng SQLite tạm."""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["JWT_SECRET"] = "bi-mat-chi-de-test-" + "x" * 40

try:
    import jwt
    from fastapi.testclient import TestClient
    from server.main import app
except ImportError:
    print("BỎ QUA test_auth: chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    raise SystemExit(0)


def main():
    c = TestClient(app)
    reg = {"username": "Nhi_Test", "password": "matkhau123"}

    r = c.post("/api/auth/register", json=reg)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["user"]["username"] == "nhi_test" and data["user"]["role"] == "player"
    assert "password" not in r.text and "hash" not in r.text
    token = data["access_token"]

    assert c.post("/api/auth/register", json=reg).status_code == 409
    assert c.post("/api/auth/register", json=dict(reg, username="NHI_TEST")).status_code == 409
    assert c.post("/api/auth/register", json=dict(reg, username="khac", password="ngan")).status_code == 422
    assert c.post("/api/auth/register", json=dict(reg, username="co dau cach")).status_code == 422
    print("OK AUTH: đăng ký, trùng tên, kiểm tra dữ liệu")

    r = c.post("/api/auth/login", json={"username": "NHI_test", "password": "matkhau123"})
    assert r.status_code == 200 and r.json()["access_token"], r.text
    assert c.post("/api/auth/login", json={"username": "nhi_test", "password": "sai_mat_khau"}).status_code == 401
    assert c.post("/api/auth/login", json={"username": "khong_co", "password": "matkhau123"}).status_code == 401
    print("OK AUTH: đăng nhập đúng/sai")

    h = {"Authorization": "Bearer " + token}
    r = c.get("/api/auth/me", headers=h)
    assert r.status_code == 200 and r.json()["username"] == "nhi_test", r.text
    assert c.get("/api/auth/me").status_code == 401
    assert c.get("/api/auth/me", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401
    uid = r.json()["id"]
    fake = jwt.encode({"sub": str(uid), "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                      "khoa-khac-" + "y" * 40, algorithm="HS256")
    assert c.get("/api/auth/me", headers={"Authorization": "Bearer " + fake}).status_code == 401
    old = jwt.encode({"sub": str(uid), "exp": datetime.now(timezone.utc) - timedelta(seconds=30)},
                     os.environ["JWT_SECRET"], algorithm="HS256")
    assert c.get("/api/auth/me", headers={"Authorization": "Bearer " + old}).status_code == 401
    print("OK AUTH: token đúng, thiếu, giả, hết hạn")

    from sqlalchemy import select
    from server.db import SessionLocal
    from server.models import User
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.username == "nhi_test"))
        u.is_active = False
        db.commit()
    assert c.post("/api/auth/login", json={"username": "nhi_test", "password": "matkhau123"}).status_code == 403
    assert c.get("/api/auth/me", headers=h).status_code == 403
    print("OK AUTH: tài khoản bị khóa")


if __name__ == "__main__":
    main()