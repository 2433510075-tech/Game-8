# -*- coding: utf-8 -*-
"""Test API (cần: pip install fastapi httpx sqlalchemy). Bỏ qua nếu chưa cài.
Dùng SQLite tạm, không đụng tới database thật."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")   # trước khi nạp server

try:
    from fastapi.testclient import TestClient
    from server.main import app
except ImportError:
    print("BỎ QUA test_server: chưa cài fastapi/httpx/sqlalchemy")
    raise SystemExit(0)

PID = "player_test_001"


def main():
    c = TestClient(app)

    # --- Mục 1-2: health, kịch bản, CORS ---
    r = c.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["db"] == "ok", r.text

    r = c.get("/api/scenarios")
    assert r.status_code == 200
    ids = {i["id"] for i in r.json()["items"]}
    assert {"ngay_dau_di_lam", "cong_lao_bi_nhan_ho", "khach_hang_noi_gian", "viec_giao_cuoi_tuan"} <= ids

    r = c.get("/api/scenarios/khach_hang_noi_gian")
    assert r.status_code == 200 and r.json()["id"] == "khach_hang_noi_gian"
    assert c.get("/api/scenarios/khong_co").status_code == 404

    r = c.options("/api/health", headers={"Origin": "https://2433510075-tech.github.io",
                                          "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == "https://2433510075-tech.github.io"
    r = c.options("/api/health", headers={"Origin": "https://evil.example",
                                          "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers
    print("OK API: health, kịch bản, CORS")

    # --- Mục 3: lưu tiến độ ---
    base = "/api/players/%s" % PID
    assert c.get(base + "/saves/slot1").status_code == 404
    state = {"node": "n3", "stats": {"empathy": 60}, "ghi_chu": "tiếng Việt có dấu"}
    r = c.put(base + "/saves/slot1", json={"state": state})
    assert r.status_code == 200, r.text
    r = c.get(base + "/saves/slot1")
    assert r.status_code == 200 and r.json()["state"] == state, r.text

    r = c.put(base + "/saves/slot1", json={"state": {"node": "n9"}})           # ghi đè
    assert r.status_code == 200
    assert c.get(base + "/saves/slot1").json()["state"] == {"node": "n9"}
    c.put(base + "/saves/auto", json={"state": {"node": "n1"}})
    assert [i["slot"] for i in c.get(base + "/saves").json()["items"]] == ["auto", "slot1"]

    assert c.get("/api/players/nguoi_khac_001/saves/slot1").status_code == 404      # tách theo người chơi
    assert c.delete(base + "/saves/slot1").status_code == 204
    assert c.get(base + "/saves/slot1").status_code == 404
    assert c.delete(base + "/saves/slot1").status_code == 204                         # xóa lại vẫn êm

    assert c.put("/api/players/ngan/saves/slot1", json={"state": {}}).status_code == 422     # id quá ngắn
    assert c.put(base + "/saves/ten%20sai", json={"state": {}}).status_code == 422           # slot có dấu cách
    assert c.put(base + "/saves/slot1", json={"state": "khong_phai_dict"}).status_code == 422
    big = {"x": "a" * 250000}
    assert c.put(base + "/saves/slot1", json={"state": big}).status_code == 413
    print("OK API: lưu/tải/ghi đè/xóa tiến độ, kiểm tra dữ liệu")

    # --- Mục 3: kết quả lượt chơi ---
    run = {"scenario_id": "khach_hang_noi_gian", "ending": "A",
           "empathy": 80, "professionalism": 75, "trust": 90}
    r = c.post(base + "/runs", json=run)
    assert r.status_code == 201 and r.json()["id"] >= 1, r.text
    run2 = dict(run, ending="D", empathy=20)
    c.post(base + "/runs", json=run2)
    items = c.get(base + "/runs").json()["items"]
    assert [i["ending"] for i in items] == ["D", "A"]                                  # mới nhất trước
    assert len(c.get(base + "/runs?limit=1").json()["items"]) == 1
    assert c.post(base + "/runs", json=dict(run, ending="Z")).status_code == 422
    assert c.post(base + "/runs", json=dict(run, trust=101)).status_code == 422
    assert c.get("/api/players/nguoi_khac_001/runs").json()["items"] == []
    print("OK API: ghi và đọc kết quả lượt chơi")


if __name__ == "__main__":
    main()
