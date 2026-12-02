# -*- coding: utf-8 -*-
"""Test Mục 9 phía server: nhận sự kiện, kiểm tra dữ liệu, thống kê chỉ admin xem được.
Chạy: python tests/test_analytics_server.py  (cần fastapi, httpx, sqlalchemy, PyJWT)"""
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
    print("BỎ QUA test_analytics_server: chưa cài fastapi/httpx/sqlalchemy/PyJWT")
    raise SystemExit(0)

from sqlalchemy import select
from server.db import SessionLocal
from server.models import PlayEvent, User

SID = "ngay_dau_di_lam"      # kịch bản có sẵn; node c1 có 3 phương án


def ev(etype, node=None, choice=None, sid=SID):
    d = {"scenario_id": sid, "event_type": etype}
    if node is not None:
        d["node_id"] = node
    if choice is not None:
        d["choice_id"] = choice
    return d


def main():
    c = TestClient(app)

    def register(name):
        r = c.post("/api/auth/register", json={"username": name, "password": "matkhau123"})
        assert r.status_code == 201, r.text
        return {"Authorization": "Bearer " + r.json()["access_token"]}, r.json()["user"]["id"]

    player_h, player_id = register("nguoi_choi")
    admin_h, admin_id = register("quan_tri")
    with SessionLocal() as db:
        db.scalar(select(User).where(User.id == admin_id)).role = "admin"
        db.commit()

    # 1. thống kê chỉ admin xem được
    assert c.get("/api/admin/analytics").status_code == 401
    assert c.get("/api/admin/analytics", headers=player_h).status_code == 403
    r = c.get("/api/admin/analytics", headers=admin_h)
    assert r.status_code == 200 and r.json()["totals"]["starts"] == 0, r.text
    assert set(r.json()["endings"]) == {"A", "B", "C", "D"}
    print("OK ANALYTICS-SERVER: chỉ admin xem thống kê; chưa có dữ liệu thì toàn số 0")

    # 2. khách (player_id ẩn danh) gửi: 3 lượt, 2 xong (A và D), lựa chọn c1: phương án 0,0,2
    def send(pid, events, headers=None):
        body = {"events": events}
        if pid:
            body["player_id"] = pid
        return c.post("/api/events", json=body, headers=headers or {})

    assert send("khach_0001", [ev("start"), ev("choice", "c1", "0"), ev("ending", "end_a", "A")]).status_code == 201
    assert send("khach_0002", [ev("start"), ev("choice", "c1", "0"), ev("ending", "end_d", "D")]).status_code == 201
    assert send("khach_0003", [ev("start"), ev("choice", "c1", "2")]).status_code == 201
    # người đăng nhập: ghi theo tài khoản dù body có player_id khác
    assert send("khach_0004", [ev("start"), ev("choice", "c1", "0")], player_h).status_code == 201
    with SessionLocal() as db:
        pids = {e.player_id for e in db.scalars(select(PlayEvent)).all()}
    assert "u:%d" % player_id in pids and "khach_0004" not in pids
    print("OK ANALYTICS-SERVER: nhận sự kiện của khách và của tài khoản")

    # 3. token sai/hết hạn không làm mất sự kiện (coi như khách)
    assert send("khach_0005", [ev("start")], {"Authorization": "Bearer hong"}).status_code == 201
    assert send(None, [ev("start")]).status_code == 201     # không có cả token lẫn player_id
    print("OK ANALYTICS-SERVER: token hỏng hoặc thiếu player_id vẫn ghi được")

    # 4. dữ liệu sai bị từ chối
    bad = [
        [],                                              # rỗng
        [ev("choice", "c1")],                            # choice thiếu choice_id
        [ev("choice", "c1", "abc")],                     # choice_id không phải số
        [ev("ending", "end_a", "Z")],                    # hạng ngoài A-D
        [ev("ending", "end_a")],                         # ending thiếu hạng
        [ev("hack")],                                    # event_type lạ
        [ev("start", sid="co khoang trang")],            # scenario_id sai định dạng
        [ev("start")] * 51,                              # quá 50 sự kiện / lô
    ]
    for events in bad:
        r = send("khach_0006", events)
        assert r.status_code == 422, (events[:1], r.status_code)
    assert send("ngan", [ev("start")]).status_code == 422          # player_id quá ngắn
    print("OK ANALYTICS-SERVER: dữ liệu sai bị từ chối (422)")

    # 5. số liệu tổng hợp: 6 start (khach 1-5 + ẩn danh + tài khoản = 6), 2 kết cục A và D
    r = c.get("/api/admin/analytics?days=0", headers=admin_h)
    d = r.json()
    assert r.status_code == 200, r.text
    assert d["totals"]["starts"] == 6 and d["totals"]["completions"] == 2, d["totals"]
    assert d["totals"]["choices"] == 4 and d["totals"]["players"] >= 5
    assert d["totals"]["completion_rate"] == round(100 * 2 / 6, 1)
    assert d["endings"]["A"] == {"count": 1, "pct": 50.0} and d["endings"]["D"]["count"] == 1
    assert d["endings"]["B"]["count"] == 0
    mine = [s for s in d["scenarios"] if s["scenario_id"] == SID][0]
    assert mine["starts"] == 6 and mine["endings"]["A"] == 1 and mine["title"]
    # kịch bản chưa ai chơi vẫn có trong danh sách (số 0)
    assert len(d["scenarios"]) >= 4 and any(s["starts"] == 0 for s in d["scenarios"])
    assert sum(x["starts"] for x in d["daily"]) == 6
    print("OK ANALYTICS-SERVER: tổng lượt chơi, tỉ lệ hoàn thành, phân bố A-D, theo ngày")

    # 6. lựa chọn phổ biến: c1 có 4 lượt (0,0,0,2) và nội dung phương án lấy từ kịch bản
    ch = [x for x in d["choices"] if x["node_id"] == "c1"][0]
    assert ch["total"] == 4 and ch["prompt"] and ch["scenario_id"] == SID
    assert [o["count"] for o in ch["options"]] == [3, 0, 1]
    assert ch["options"][0]["pct"] == 75.0 and ch["options"][0]["text"]
    # chỉ số phương án không còn trong kịch bản vẫn được đếm, không làm sập API
    assert send("khach_0007", [ev("choice", "c1", "9")]).status_code == 201
    d2 = c.get("/api/admin/analytics?days=0", headers=admin_h).json()
    ch2 = [x for x in d2["choices"] if x["node_id"] == "c1"][0]
    assert ch2["total"] == 5 and ch2["options"][-1]["count"] == 1 and "không còn" in ch2["options"][-1]["text"]
    print("OK ANALYTICS-SERVER: lựa chọn phổ biến kèm nội dung và phần trăm")

    # 7. lọc theo kịch bản và theo số ngày
    send("khach_0008", [ev("start", sid="kich_ban_khac")])
    one = c.get("/api/admin/analytics?days=0&scenario_id=" + SID, headers=admin_h).json()
    assert one["totals"]["starts"] == 6 and [s["scenario_id"] for s in one["scenarios"]] == [SID]
    allv = c.get("/api/admin/analytics?days=0", headers=admin_h).json()
    assert allv["totals"]["starts"] == 7
    assert c.get("/api/admin/analytics?days=7", headers=admin_h).json()["totals"]["starts"] == 7
    assert c.get("/api/admin/analytics?days=-1", headers=admin_h).status_code == 422
    print("OK ANALYTICS-SERVER: lọc theo kịch bản và số ngày")


if __name__ == "__main__":
    main()
