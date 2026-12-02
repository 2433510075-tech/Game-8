# -*- coding: utf-8 -*-
"""Mục 10 phía server: CRUD kịch bản cho admin. Cần fastapi/httpx/sqlalchemy/PyJWT; thiếu thì bỏ qua."""
import json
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
    print("BỎ QUA test_scenarios_server: chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    raise SystemExit(0)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sample(sid="kich_ban_moi", title="Kịch bản mới"):
    with open(os.path.join(ROOT, "scenarios", "01_ngay_dau_di_lam.json"), encoding="utf-8") as f:
        d = json.load(f)
    d.update(id=sid, title=title)
    return d


def main():
    c = TestClient(app)
    A = "/api/admin/scenarios"

    # --- phân quyền ---
    r = c.post("/api/auth/register", json={"username": "nguoi_choi", "password": "matkhau123"})
    player = {"Authorization": "Bearer " + r.json()["access_token"]}
    r = c.post("/api/auth/register", json={"username": "quan_tri", "password": "matkhau123"})
    admin = {"Authorization": "Bearer " + r.json()["access_token"]}
    from sqlalchemy import select
    from server.db import SessionLocal
    from server.models import User
    with SessionLocal() as db:
        db.scalar(select(User).where(User.username == "quan_tri")).role = "admin"
        db.commit()

    for method, path, kw in (("get", A, {}), ("post", A, {"json": sample()}),
                             ("put", A + "/kich_ban_moi", {"json": sample()}), ("delete", A + "/kich_ban_moi", {})):
        assert getattr(c, method)(path, **kw).status_code == 401, (method, path)
        assert getattr(c, method)(path, headers=player, **kw).status_code == 403, (method, path)
    print("OK SCENARIOS: chưa đăng nhập -> 401, player -> 403 (cả 4 thao tác)")

    # --- thêm ---
    r = c.post(A, json=sample(), headers=admin)
    assert r.status_code == 201 and r.json()["id"] == "kich_ban_moi" and r.json()["source"] == "db", r.text
    assert r.json()["endings"], r.text
    # công khai: khách đọc được, game nạp được bằng full=true
    items = {i["id"]: i for i in c.get("/api/scenarios").json()["items"]}
    assert items["kich_ban_moi"]["source"] == "db" and "data" not in items["kich_ban_moi"]
    assert items["khach_hang_noi_gian"]["source"] == "bundled"
    full = {i["id"]: i for i in c.get("/api/scenarios?full=true").json()["items"]}
    assert full["kich_ban_moi"]["data"]["title"] == "Kịch bản mới"
    assert c.get("/api/scenarios/kich_ban_moi").json()["title"] == "Kịch bản mới"
    print("OK SCENARIOS: admin thêm được, khách đọc được (danh sách, full=true, chi tiết)")

    # ghi điểm cho kịch bản admin thêm (trong DB): nhận hạng hợp lệ, từ chối hạng mà kịch bản không có
    good = r.json()["endings"][0]
    absent = next((g for g in "ABCD" if g not in r.json()["endings"]), None)
    body = {"scenario_id": "kich_ban_moi", "ending": good, "empathy": 50, "professionalism": 50, "trust": 50}
    assert c.post("/api/me/runs", json=body, headers=player).status_code == 201
    if absent:
        assert c.post("/api/me/runs", json=dict(body, ending=absent), headers=player).status_code == 422
    print("OK SCENARIOS: ghi điểm cho kịch bản trong DB, chặn hạng không có")

    # --- từ chối ---
    assert c.post(A, json=sample(), headers=admin).status_code == 409                     # trùng id trong DB
    assert c.post(A, json=sample("khach_hang_noi_gian"), headers=admin).status_code == 409  # trùng kịch bản có sẵn
    bad = sample("Sai Id!")
    assert c.post(A, json=bad, headers=admin).status_code == 422
    broken = sample("kich_ban_hong")
    broken["nodes"][0]["next"] = "khong_ton_tai"
    r = c.post(A, json=broken, headers=admin)
    assert r.status_code == 422 and r.json()["detail"]["errors"], r.text
    assert c.post(A, json={"id": "x"}, headers=admin).status_code == 422
    assert c.post(A, json=[1, 2], headers=admin).status_code == 422
    assert "kich_ban_hong" not in {i["id"] for i in c.get("/api/scenarios").json()["items"]}
    print("OK SCENARIOS: trùng id 409; id sai, tham chiếu hỏng, JSON sai kiểu 422 và không lưu")

    # --- sửa ---
    r = c.put(A + "/kich_ban_moi", json=sample(title="Đã đổi tên"), headers=admin)
    assert r.status_code == 200 and r.json()["title"] == "Đã đổi tên", r.text
    assert c.get("/api/scenarios/kich_ban_moi").json()["title"] == "Đã đổi tên"
    assert c.put(A + "/kich_ban_moi", json=sample("id_khac"), headers=admin).status_code == 422   # id lệch URL
    assert c.put(A + "/khong_co", json=sample("khong_co"), headers=admin).status_code == 404
    assert c.put(A + "/khach_hang_noi_gian", json=sample("khach_hang_noi_gian"), headers=admin).status_code == 409
    r = c.get(A + "/kich_ban_moi", headers=admin)
    assert r.status_code == 200 and r.json()["title"] == "Đã đổi tên"
    print("OK SCENARIOS: sửa được; id lệch 422; không có 404; kịch bản có sẵn 409")

    # --- analytics đọc được tên kịch bản mới ---
    assert c.post("/api/events", json={"player_id": "khach_0001", "events": [
        {"scenario_id": "kich_ban_moi", "event_type": "start"}]}).status_code == 201
    r = c.get("/api/admin/analytics?days=0", headers=admin)
    assert r.status_code == 200, r.text
    titles = {s["scenario_id"]: s["title"] for s in r.json()["scenarios"]}
    assert titles.get("kich_ban_moi") == "Đã đổi tên", titles
    print("OK SCENARIOS: analytics hiện đúng tên kịch bản lưu trong DB")

    # --- xóa ---
    assert c.delete(A + "/khach_hang_noi_gian", headers=admin).status_code == 409
    assert c.delete(A + "/kich_ban_moi", headers=admin).status_code == 204
    assert c.delete(A + "/kich_ban_moi", headers=admin).status_code == 404
    assert c.get("/api/scenarios/kich_ban_moi").status_code == 404
    assert "kich_ban_moi" not in {i["id"] for i in c.get("/api/scenarios").json()["items"]}
    print("OK SCENARIOS: xóa được; kịch bản có sẵn 409; xóa lần hai 404")


if __name__ == "__main__":
    main()
