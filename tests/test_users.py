# -*- coding: utf-8 -*-
"""Test Mục 6: quản lý user (danh sách, tìm kiếm, đổi role, khóa, xóa, bảo vệ chính mình)."""
import os
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["JWT_SECRET"] = "bi-mat-chi-de-test-" + "x" * 40

try:
    from fastapi.testclient import TestClient
    from server.main import app
except ImportError:
    print("BỎ QUA test_users: chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    raise SystemExit(0)

from sqlalchemy import select
from server.db import SessionLocal
from server.models import ScenarioRow, User


def main():
    c = TestClient(app)

    def register(name):
        r = c.post("/api/auth/register", json={"username": name, "password": "matkhau123"})
        assert r.status_code == 201, r.text
        return r.json()["access_token"], r.json()["user"]["id"]

    def hdr(t):
        return {"Authorization": "Bearer " + t}

    admin_t, admin_id = register("quan_tri")
    p1_t, p1_id = register("nguoi_choi_1")
    p2_t, p2_id = register("nguoi_choi_2")
    with SessionLocal() as db:
        db.scalar(select(User).where(User.id == admin_id)).role = "admin"
        db.add(ScenarioRow(id="kb_cua_p2", title="KB", data="{}", created_by=p2_id,
                           created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc)))
        db.commit()
    A = hdr(admin_t)

    assert c.get("/api/admin/users").status_code == 401
    assert c.get("/api/admin/users", headers=hdr(p1_t)).status_code == 403
    assert c.patch("/api/admin/users/%d" % p1_id, json={"role": "admin"}, headers=hdr(p1_t)).status_code == 403
    assert c.delete("/api/admin/users/%d" % p2_id, headers=hdr(p1_t)).status_code == 403
    print("OK USERS: player không đụng được vào API quản lý user (403)")

    r = c.get("/api/admin/users", headers=A)
    assert r.status_code == 200 and r.json()["total"] == 3, r.text
    assert "password" not in r.text and "hash" not in r.text
    r = c.get("/api/admin/users?q=CHOI_1", headers=A)
    assert [u["username"] for u in r.json()["items"]] == ["nguoi_choi_1"], r.text
    assert c.get("/api/admin/users?q=%25", headers=A).json()["total"] == 0     # % không bị coi là ký tự thay thế
    print("OK USERS: danh sách, tìm kiếm, không lộ mật khẩu")

    r = c.patch("/api/admin/users/%d" % p1_id, json={"role": "admin"}, headers=A)
    assert r.status_code == 200 and r.json()["role"] == "admin", r.text
    assert c.get("/api/admin/ping", headers=hdr(p1_t)).status_code == 200
    c.patch("/api/admin/users/%d" % p1_id, json={"role": "player"}, headers=A)
    assert c.get("/api/admin/ping", headers=hdr(p1_t)).status_code == 403
    assert c.patch("/api/admin/users/%d" % p1_id, json={}, headers=A).status_code == 422
    assert c.patch("/api/admin/users/%d" % p1_id, json={"role": "boss"}, headers=A).status_code == 422
    assert c.patch("/api/admin/users/99999", json={"role": "admin"}, headers=A).status_code == 404
    print("OK USERS: đổi role có hiệu lực ngay, dữ liệu sai bị từ chối")

    r = c.patch("/api/admin/users/%d" % p1_id, json={"is_active": False}, headers=A)
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert c.get("/api/auth/me", headers=hdr(p1_t)).status_code == 403
    assert c.post("/api/auth/login", json={"username": "nguoi_choi_1", "password": "matkhau123"}).status_code == 403
    c.patch("/api/admin/users/%d" % p1_id, json={"is_active": True}, headers=A)
    assert c.get("/api/auth/me", headers=hdr(p1_t)).status_code == 200
    print("OK USERS: khóa/mở khóa tài khoản")

    assert c.patch("/api/admin/users/%d" % admin_id, json={"role": "player"}, headers=A).status_code == 400
    assert c.patch("/api/admin/users/%d" % admin_id, json={"is_active": False}, headers=A).status_code == 400
    assert c.delete("/api/admin/users/%d" % admin_id, headers=A).status_code == 400
    print("OK USERS: admin không tự hạ quyền, tự khóa, tự xóa mình")

    assert c.delete("/api/admin/users/%d" % p2_id, headers=A).status_code == 204
    assert c.delete("/api/admin/users/%d" % p2_id, headers=A).status_code == 404
    assert c.get("/api/auth/me", headers=hdr(p2_t)).status_code == 401
    with SessionLocal() as db:
        assert db.get(ScenarioRow, "kb_cua_p2").created_by is None
    assert c.get("/api/admin/users", headers=A).json()["total"] == 2
    print("OK USERS: xóa user (kịch bản của họ được giữ lại)")


if __name__ == "__main__":
    main()
