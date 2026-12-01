# -*- coding: utf-8 -*-
"""Test API (cần: pip install fastapi httpx). Bỏ qua nếu chưa cài."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from fastapi.testclient import TestClient
    from server.main import app
except ImportError:
    print("BỎ QUA test_server: chưa cài fastapi/httpx")
    raise SystemExit(0)


def main():
    c = TestClient(app)
    r = c.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"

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
    print("OK API: health, danh sách và chi tiết kịch bản, 404, CORS")


if __name__ == "__main__":
    main()
