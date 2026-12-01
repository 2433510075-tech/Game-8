# -*- coding: utf-8 -*-
"""Test Mục 7: lưu/tải tiến độ theo tài khoản đăng nhập."""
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
    print("BỎ QUA test_me: chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    raise SystemExit(0)

from sqlalchemy import select
from server.db import SessionLocal
from server.models import User


def main():
    c = TestClient(app)

    def register(name):
        r = c.post("/api/auth/register", json={"username": name, "password": "matkhau123"})
        assert r.status_code == 201, r.text
        return {"Authorization": "Bearer " + r.json()["access_token"]}, r.json()["user"]["id"]

    a_h, a_id = register("nguoi_a")
    b_h, _ = register("nguoi_b")

    assert c.get("/api/me/saves").status_code == 401
    assert c.put("/api/me/saves/slot1", json={"state": {"x": 1}}).status_code == 401
    print("OK ME: chưa đăng nhập -> 401")

    assert c.get("/api/me/saves/slot1", headers=a_h).status_code == 404
    state = {"node": "n3", "stats": {"empathy": 60}, "ghi_chu": "tiếng Việt có dấu"}
    r = c.put("/api/me/saves/slot1", json={"state": state}, headers=a_h)
    assert r.status_code == 200, r.text
    r = c.get("/api/me/saves/slot1", headers=a_h)
    assert r.status_code == 200 and r.json()["state"] == state, r.text
    c.put("/api/me/saves/slot1", json={"state": {"node": "n9"}}, headers=a_h)
    assert c.get("/api/me/saves/slot1", headers=a_h).json()["state"] == {"node": "n9"}
    c.put("/api/me/saves/auto", json={"state": {"node": "n1"}}, headers=a_h)
    assert [i["slot"] for i in c.get("/api/me/saves", headers=a_h).json()["items"]] == ["auto", "slot1"]
    print("OK ME: lưu, tải, ghi đè, liệt kê")

    assert c.get("/api/me/saves/slot1", headers=b_h).status_code == 404
    assert c.get("/api/me/saves", headers=b_h).json()["items"] == []
    assert c.delete("/api/me/saves/slot1", headers=b_h).status_code == 204
    assert c.get("/api/me/saves/slot1", headers=a_h).status_code == 200        # B xóa không ảnh hưởng A
    # lưu theo tài khoản không lẫn với lưu ẩn danh
    assert c.get("/api/players/u%%3A%d/saves/slot1" % a_id).status_code in (404, 422)
    print("OK ME: mỗi tài khoản chỉ thấy tiến độ của mình")

    big = {"blob": "x" * 250_000}
    assert c.put("/api/me/saves/slot1", json={"state": big}, headers=a_h).status_code == 413
    assert c.put("/api/me/saves/slot%20x", json={"state": {}}, headers=a_h).status_code == 422
    assert c.delete("/api/me/saves/slot1", headers=a_h).status_code == 204
    assert c.get("/api/me/saves/slot1", headers=a_h).status_code == 404
    print("OK ME: dữ liệu quá lớn / tên ô sai bị từ chối, xóa được")

    with SessionLocal() as db:
        db.scalar(select(User).where(User.id == a_id)).is_active = False
        db.commit()
    assert c.get("/api/me/saves", headers=a_h).status_code == 403
    print("OK ME: tài khoản bị khóa thì không dùng được")


if __name__ == "__main__":
    main()
