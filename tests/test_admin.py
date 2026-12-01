# -*- coding: utf-8 -*-
"""Test phân quyền: player bị chặn (403), chưa đăng nhập (401), admin vào được."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["JWT_SECRET"] = "bi-mat-chi-de-test-" + "x" * 40

try:
    from fastapi.testclient import TestClient
    from server.main import app
except ImportError:
    print("BỎ QUA test_admin: chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    raise SystemExit(0)


def main():
    c = TestClient(app)
    r = c.post("/api/auth/register", json={"username": "nguoi_choi", "password": "matkhau123"})
    assert r.status_code == 201 and r.json()["user"]["role"] == "player", r.text
    player_h = {"Authorization": "Bearer " + r.json()["access_token"]}

    assert c.get("/api/admin/ping").status_code == 401
    assert c.get("/api/admin/ping", headers=player_h).status_code == 403
    print("OK ADMIN: chưa đăng nhập -> 401, player -> 403")

    r = c.post("/api/auth/register", json={"username": "quan_tri", "password": "matkhau123"})
    token = r.json()["access_token"]
    from sqlalchemy import select
    from server.db import SessionLocal
    from server.models import User
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.username == "quan_tri"))
        u.role = "admin"
        db.commit()
    r = c.get("/api/admin/ping", headers={"Authorization": "Bearer " + token})
    assert r.status_code == 200 and r.json()["role"] == "admin", r.text
    print("OK ADMIN: admin vào được (role đọc từ DB mỗi request)")

    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.username == "quan_tri"))
        u.is_active = False
        db.commit()
    assert c.get("/api/admin/ping", headers={"Authorization": "Bearer " + token}).status_code == 403
    print("OK ADMIN: admin bị khóa thì bị chặn")


if __name__ == "__main__":
    main()
