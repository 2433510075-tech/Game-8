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
    assert compute_score(100, 100, 100) == 100 and compute_score(0, 0, 0) == 0
    assert compute_score(50, 60, 70) == 60 and compute_score(70, 70, 71) == 70.3
    print("OK LB: công thức điểm (trung bình 3 chỉ số, 0-100)")
    from types import SimpleNamespace as N
    from game.scoring import rank_users
    rs = [N(id=1, user_id=1, scenario_id="a", empathy=50, professionalism=50, trust=50),
          N(id=2, user_id=1, scenario_id="a", empathy=30, professionalism=30, trust=30),
          N(id=3, user_id=2, scenario_id="a", empathy=50, professionalism=50, trust=50),
          N(id=4, user_id=3, scenario_id="a", empathy=50, professionalism=50, trust=50),
          N(id=5, user_id=3, scenario_id="b", empathy=40, professionalism=40, trust=40)]
    tot = rank_users(rs)           # user 3: 50+40=90 trước; user 2 (1 lượt) trước user 1 (2 lượt), cùng 50
    assert [x["user_id"] for x in tot] == [3, 2, 1] and [x["score"] for x in tot] == [90, 50, 50], tot
    one = rank_users(rs, "a")      # user 2 và 3 cùng 50, user 2 chỉ 1 lượt trong "a" nên trên; user 1 có 2 lượt
    assert [x["user_id"] for x in one] == [2, 3, 1], one
    assert rank_users([N(id=1, user_id=1, scenario_id="a", empathy=50, professionalism=50, trust=50),
                       N(id=2, user_id=2, scenario_id="a", empathy=50, professionalism=50, trust=50)])[0]["user_id"] == 1
    print("OK LB: xếp hạng thuần Python (bằng điểm -> ít lượt hơn -> đạt trước)")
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
    assert r.status_code == 201 and r.json()["score"] == 60 and r.json()["rank"] == 1, r.text
    assert r.json()["personal_best"] is True
    r = c.post("/api/me/runs", json=run(90, 90, 90, "A"), headers=binh)
    assert r.json()["score"] == 90 and r.json()["rank"] == 1
    r = c.post("/api/me/runs", json=run(10, 10, 10, "D"), headers=an)      # lượt tệ hơn không làm giảm điểm tốt nhất
    assert r.json()["score"] == 10 and r.json()["rank"] == 2 and r.json()["personal_best"] is False
    # bằng điểm: an đã chơi 2 lượt, chi mới 1 lượt -> chi (ít lượt hơn) xếp trên an
    r = c.post("/api/me/runs", json=run(50, 60, 70, "B"), headers=chi)
    assert r.json()["rank"] == 2 and r.json()["score"] == 60
    print("OK LB: điểm do server tính, hạng, lượt tệ không hạ điểm tốt nhất, bằng điểm xếp theo thời gian")

    lb = c.get("/api/leaderboard").json()
    assert [i["username"] for i in lb["items"]] == ["binh", "chi", "anh"], lb
    assert [i["rank"] for i in lb["items"]] == [1, 2, 3] and lb["items"][2]["runs"] == 2
    assert lb["items"][2]["score"] == 60 and lb["total_players"] == 3
    assert len(c.get("/api/leaderboard?limit=2").json()["items"]) == 2
    c.post("/api/me/runs", json=run(100, 100, 100, "A", "khach_hang_noi_gian"), headers=chi)
    lb2 = c.get("/api/leaderboard?scenario_id=khach_hang_noi_gian").json()
    assert [i["username"] for i in lb2["items"]] == ["chi"]
    tot = c.get("/api/leaderboard").json()["items"]                              # tổng: 60 + 100 = 160 > binh 90
    assert tot[0]["username"] == "chi" and tot[0]["score"] == 160 and tot[0]["scenarios_played"] == 2, tot
    assert tot[0]["ending"] is None and [i["username"] for i in tot] == ["chi", "binh", "anh"]
    assert lb2["items"][0]["score"] == 100 and lb2["items"][0]["ending"] == "A" and lb2["items"][0]["scenarios_played"] == 1
    print("OK LB: bảng tổng cộng điểm tốt nhất từng tình huống; bảng theo tình huống")

    mine = c.get("/api/me/runs", headers=an).json()["items"]
    assert len(mine) == 2 and mine[0]["score"] == 10 and mine[1]["score"] == 60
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
