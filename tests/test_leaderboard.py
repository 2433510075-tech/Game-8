# -*- coding: utf-8 -*-
"""Test Mục 8: ghi điểm theo tài khoản và bảng xếp hạng. Chạy: python tests/test_leaderboard.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["JWT_SECRET"] = "bi-mat-chi-de-test-" + "x" * 40

from game.scoring import compute_score  # noqa: E402

try:
    from fastapi.testclient import TestClient
    from server.main import app
except ImportError:
    print("BỎ QUA test_leaderboard (phần API): chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    app = None


def run(e, p, t, ending="B", sid="ngay_dau_di_lam"):
    return {"scenario_id": sid, "ending": ending, "empathy": e, "professionalism": p, "trust": t}


def main():
    assert compute_score("A", 100, 100, 100) == 360 and compute_score("D", 0, 0, 0) == 0
    assert compute_score("B", 50, 60, 70) == 220
    print("OK LB: công thức điểm")
    if app is None:
        return
    c = TestClient(app)

    def register(name):
        r = c.post("/api/auth/register", json={"username": name, "password": "matkhau123"})
        assert r.status_code == 201, r.text
        return {"Authorization": "Bearer " + r.json()["access_token"]}, r.json()["user"]["id"]

    an, an_id = register("anh")
    binh, _ = register("binh")
    chi, chi_id = register("chi")

    assert c.post("/api/me/runs", json=run(50, 50, 50)).status_code == 401
    assert c.get("/api/me/runs").status_code == 401
    assert c.get("/api/leaderboard").json() == {"scenario_id": None, "total_players": 0, "items": []}
    print("OK LB: ghi điểm cần đăng nhập; bảng trống ban đầu")

    r = c.post("/api/me/runs", json=run(50, 60, 70, "B"), headers=an)
    assert r.status_code == 201 and r.json()["score"] == 220 and r.json()["rank"] == 1, r.text
    assert r.json()["personal_best"] is True
    r = c.post("/api/me/runs", json=run(90, 90, 90, "A"), headers=binh)
    assert r.json()["score"] == 330 and r.json()["rank"] == 1
    r = c.post("/api/me/runs", json=run(10, 10, 10, "D"), headers=an)      # lượt tệ hơn không làm giảm điểm tốt nhất
    assert r.json()["score"] == 30 and r.json()["rank"] == 2 and r.json()["personal_best"] is False
    # bằng điểm: người đạt trước xếp trên
    r = c.post("/api/me/runs", json=run(50, 60, 70, "B"), headers=chi)
    assert r.json()["rank"] == 3 and r.json()["score"] == 220
    print("OK LB: điểm do server tính, hạng, lượt tệ không hạ điểm tốt nhất, bằng điểm xếp theo thời gian")

    lb = c.get("/api/leaderboard").json()
    assert [i["username"] for i in lb["items"]] == ["binh", "anh", "chi"], lb
    assert [i["rank"] for i in lb["items"]] == [1, 2, 3] and lb["items"][1]["runs"] == 2
    assert lb["items"][1]["score"] == 220 and lb["total_players"] == 3
    assert len(c.get("/api/leaderboard?limit=2").json()["items"]) == 2
    c.post("/api/me/runs", json=run(100, 100, 100, "A", "khach_hang_noi_gian"), headers=chi)
    lb2 = c.get("/api/leaderboard?scenario_id=khach_hang_noi_gian").json()
    assert [i["username"] for i in lb2["items"]] == ["chi"]
    assert c.get("/api/leaderboard").json()["items"][0]["username"] == "chi"     # tổng: lượt tốt nhất của mỗi người
    print("OK LB: bảng xếp hạng chung và theo tình huống")

    mine = c.get("/api/me/runs", headers=an).json()["items"]
    assert len(mine) == 2 and mine[0]["score"] == 30 and mine[1]["score"] == 220
    print("OK LB: lịch sử lượt chơi của mình")

    # dữ liệu sai bị từ chối; lượt ẩn danh không vào bảng
    assert c.post("/api/me/runs", json=run(101, 0, 0), headers=an).status_code == 422
    assert c.post("/api/me/runs", json=run(1, 1, 1, "E"), headers=an).status_code == 422
    assert c.post("/api/players/anonymous1/runs", json=run(100, 100, 100, "A")).status_code == 201
    assert c.get("/api/leaderboard").json()["total_players"] == 3
    print("OK LB: dữ liệu sai bị từ chối, lượt ẩn danh không lên bảng")

    # chống điểm giả: kịch bản không tồn tại bị từ chối, bảng xếp hạng không đổi
    before = c.get("/api/leaderboard").json()
    assert c.post("/api/me/runs", json=run(100, 100, 100, "A", "kich_ban_bay_ba"), headers=an).status_code == 404
    assert c.get("/api/leaderboard").json() == before
    print("OK LB: kịch bản không tồn tại bị từ chối (404), bảng không đổi")

    # tài khoản bị khóa biến khỏi bảng
    from sqlalchemy import select
    from server.db import SessionLocal
    from server.models import User
    with SessionLocal() as db:
        db.scalar(select(User).where(User.id == chi_id)).is_active = False
        db.commit()
    names = [i["username"] for i in c.get("/api/leaderboard").json()["items"]]
    assert "chi" not in names and names == ["binh", "anh"]
    print("OK LB: tài khoản bị khóa không còn trên bảng")


if __name__ == "__main__":
    main()
