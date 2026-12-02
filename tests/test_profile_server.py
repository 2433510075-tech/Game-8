# -*- coding: utf-8 -*-
"""Mục 11 phía server: GET /api/me/stats. Cần fastapi/httpx/sqlalchemy/PyJWT; thiếu thì bỏ qua."""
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
    print("BỎ QUA test_profile_server: chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    raise SystemExit(0)


def run(e, p, t, ending="A", sid="khach_hang_noi_gian"):
    return {"scenario_id": sid, "ending": ending, "empathy": e, "professionalism": p, "trust": t}


def main():
    c = TestClient(app)
    assert c.get("/api/me/stats").status_code == 401

    r = c.post("/api/auth/register", json={"username": "an_nguyen", "password": "matkhau123"})
    an = {"Authorization": "Bearer " + r.json()["access_token"]}
    r = c.post("/api/auth/register", json={"username": "binh_tran", "password": "matkhau123"})
    binh = {"Authorization": "Bearer " + r.json()["access_token"]}

    # chưa chơi: toàn số 0, không lỗi chia cho 0
    s = c.get("/api/me/stats", headers=an).json()
    assert s["username"] == "an_nguyen" and s["role"] == "player" and s["joined_at"]
    assert s["total_runs"] == 0 and s["best_score"] == 0 and s["avg_score"] == 0 and s["rank"] is None
    assert s["endings"] == {"A": 0, "B": 0, "C": 0, "D": 0} and s["scenarios"] == []
    print("OK PROFILE: chưa đăng nhập 401; người mới toàn số 0")

    c.post("/api/me/runs", json=run(50, 60, 70, "B"), headers=an)                          # trung bình 60
    c.post("/api/me/runs", json=run(10, 10, 10, "D"), headers=an)                          # 30
    c.post("/api/me/runs", json=run(90, 90, 90, "A", "ngay_dau_di_lam"), headers=an)       # trung bình 90
    c.post("/api/me/runs", json=run(80, 80, 80, "A"), headers=binh)                        # trung bình 80
    s = c.get("/api/me/stats", headers=an).json()
    assert s["total_runs"] == 3 and s["best_score"] == 90 and s["avg_score"] == 53.3, s
    assert s["total_score"] == 150, s                      # 60 (khach_hang_noi_gian) + 90 (ngay_dau_di_lam)
    assert s["endings"] == {"A": 1, "B": 1, "C": 0, "D": 1}
    per = {x["scenario_id"]: x for x in s["scenarios"]}
    assert per["khach_hang_noi_gian"] == {"scenario_id": "khach_hang_noi_gian", "runs": 2,
                                          "best_score": 60, "best_ending": "B"}, per
    assert per["ngay_dau_di_lam"]["best_score"] == 90 and per["ngay_dau_di_lam"]["runs"] == 1
    assert s["rank"] == 1 and s["total_players"] == 2
    b = c.get("/api/me/stats", headers=binh).json()
    assert b["total_runs"] == 1 and b["rank"] == 2          # số liệu của người này không lẫn sang người kia
    print("OK PROFILE: đếm lượt, điểm cao/trung bình, kết cục, từng tình huống, hạng; không lẫn giữa các user")


if __name__ == "__main__":
    main()
