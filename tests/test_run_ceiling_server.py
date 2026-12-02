# -*- coding: utf-8 -*-
"""Test /me/runs chặn chỉ số vượt trần. Chạy: python tests/test_run_ceiling_server.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["JWT_SECRET"] = "bi-mat-chi-de-test-" + "x" * 40

from game import scenario  # noqa: E402
from game.ceiling import stat_ceiling  # noqa: E402

try:
    from fastapi.testclient import TestClient
    from server.main import app
except ImportError:
    print("BỎ QUA test_run_ceiling_server: chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    app = None


def main():
    if app is None:
        return
    c = TestClient(app)
    r = c.post("/api/auth/register", json={"username": "tran1", "password": "matkhau123"})
    assert r.status_code == 201, r.text
    h = {"Authorization": "Bearer " + r.json()["access_token"]}
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    scn = scenario.load_file(os.path.join(root, "scenarios", "01_ngay_dau_di_lam.json"))
    cap = stat_ceiling(scn)["D"]       # hạng D không thể có chỉ số 100

    def post(ending, e, p, t, sid="ngay_dau_di_lam"):
        return c.post("/api/me/runs", headers=h, json={"scenario_id": sid, "ending": ending,
                                                       "empathy": e, "professionalism": p, "trust": t})

    r = post("D", 100, 100, 100)
    assert r.status_code == 422, r.text
    r = post("D", cap["empathy"] + 1, cap["professionalism"], cap["trust"])
    assert r.status_code == 422 and "empathy" in r.json()["detail"], r.text
    r = post("D", cap["empathy"], cap["professionalism"], cap["trust"])
    assert r.status_code == 201, r.text
    r = post("A", 100, 100, 100)          # đi đúng hết thì được 100
    assert r.status_code == 201, r.text
    r = post("A", 100, 100, 100, sid="bay_ba")
    assert r.status_code == 404 and "bay_ba" in r.json()["detail"], r.text
    print("OK trần /me/runs: D 100/100/100 bị chặn, đúng trần thì qua, A 100 vẫn qua, kịch bản bậy 404")


if __name__ == "__main__":
    main()
