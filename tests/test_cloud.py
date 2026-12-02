# -*- coding: utf-8 -*-
"""Chạy: python tests/test_cloud.py  (không cần pygame, không cần fastapi: dùng server giả trong bộ nhớ)"""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.cloud import CloudClient, CloudError, CloudSaveAPI  # noqa: E402
from game.save_api import MemoryBackend  # noqa: E402


class FakeServer:
    """Giả lập các route /auth và /me/saves của server thật."""
    def __init__(self):
        self.users = {"an": "matkhau123"}
        self.saves = {}          # (user, slot) -> (state, iso)
        self.down = False
        self.calls = 0
        self.runs = []           # (user, scenario_id, ending, e, p, t)

    def __call__(self, method, url, headers, body, timeout=0):
        self.calls += 1
        if self.down:
            raise OSError("mất mạng")
        path = url.split("/api", 1)[1]
        data = json.loads(body) if body else None
        if path in ("/auth/login", "/auth/register"):
            u, p = data["username"], data["password"]
            if path.endswith("register"):
                if len(p) < 8:
                    return 422, json.dumps({"detail": [{"msg": "x"}]})
                if u in self.users:
                    return 409, json.dumps({"detail": "Tên đăng nhập đã có người dùng"})
                self.users[u] = p
            elif self.users.get(u) != p:
                return 401, json.dumps({"detail": "Sai tên đăng nhập hoặc mật khẩu"})
            return 200, json.dumps({"access_token": "tok:" + u, "token_type": "bearer",
                                    "user": {"id": 1, "username": u, "role": "player"}})
        if path.startswith("/leaderboard"):
            best = {}
            for u, sid, end, e, p, t in self.runs:
                sc = e + p + t + {"A": 60, "B": 40, "C": 20, "D": 0}[end]
                if sc > best.get(u, (-1,))[0]:
                    best[u] = (sc, end, sid)
            rows = sorted(best.items(), key=lambda kv: -kv[1][0])
            items = [{"rank": i + 1, "username": u, "score": v[0], "ending": v[1], "scenario_id": v[2], "runs": 1,
                      "created_at": "x"} for i, (u, v) in enumerate(rows)]
            return 200, json.dumps({"scenario_id": None, "total_players": len(items), "items": items})
        tok = headers.get("Authorization", "")
        if not tok.startswith("Bearer tok:"):
            return 401, json.dumps({"detail": "Chưa đăng nhập"})
        user = tok[len("Bearer tok:"):]
        if path == "/me/runs" and method == "POST":
            self.runs.append((user, data["scenario_id"], data["ending"], data["empathy"],
                              data["professionalism"], data["trust"]))
            sc = data["empathy"] + data["professionalism"] + data["trust"] + {"A": 60, "B": 40, "C": 20, "D": 0}[data["ending"]]
            return 201, json.dumps({"id": len(self.runs), "score": sc, "rank": 1, "total_players": 1, "personal_best": True})
        if path == "/me/saves" and method == "GET":
            items = [{"slot": s, "updated_at": v[1]} for (u, s), v in sorted(self.saves.items()) if u == user]
            return 200, json.dumps({"items": items})
        slot = path.rsplit("/", 1)[1]
        if method == "PUT":
            iso = datetime.now(timezone.utc).isoformat()
            self.saves[(user, slot)] = (data["state"], iso)
            return 200, json.dumps({"slot": slot, "updated_at": iso})
        if method == "GET":
            if (user, slot) not in self.saves:
                return 404, json.dumps({"detail": "Chưa có dữ liệu lưu"})
            st, iso = self.saves[(user, slot)]
            return 200, json.dumps({"slot": slot, "state": st, "updated_at": iso})
        if method == "DELETE":
            self.saves.pop((user, slot), None)
            return 204, ""
        return 404, "{}"


def make(server):
    return CloudSaveAPI(MemoryBackend(), CloudClient("http://x/api", server))


def main():
    srv = FakeServer()

    # 1. đăng nhập / đăng ký, thông báo lỗi tiếng Việt
    api = make(srv)
    for bad, msg in ((("an", "sai"), "Sai tên"), ):
        try:
            api.client.login(*bad)
            raise AssertionError("phải lỗi")
        except CloudError as e:
            assert msg in str(e), e
    assert api.client.login("an", "matkhau123")["username"] == "an" and api.client.logged_in
    try:
        make(srv).client.register("an", "matkhau123")
        raise AssertionError("phải lỗi")
    except CloudError as e:
        assert "đã có người" in str(e)
    try:
        make(srv).client.register("moi", "ngan")
        raise AssertionError("phải lỗi")
    except CloudError as e:
        assert "tối thiểu 8" in str(e)
    assert make(srv).client.register("moi", "matkhau123")["username"] == "moi"
    print("OK CLOUD: đăng nhập, đăng ký, lỗi tiếng Việt")

    # 2. chưa đăng nhập: chỉ lưu cục bộ, không gọi server
    guest = make(srv)
    before = srv.calls
    guest.save("auto", {"node": "n1"})
    assert guest.load("auto") == {"node": "n1"} and srv.calls == before
    print("OK CLOUD: chưa đăng nhập thì chỉ lưu cục bộ")

    # 3. đăng nhập: lưu lên server; máy khác đăng nhập kéo về được
    api.save("slot1", {"node": "n7", "ghi_chu": "tiếng Việt"})
    assert srv.saves[("an", "slot1")][0]["node"] == "n7"
    may2 = make(srv)
    may2.client.login("an", "matkhau123")
    assert may2.load("slot1") is None
    assert may2.sync()[0] == 1
    assert may2.load("slot1") == {"node": "n7", "ghi_chu": "tiếng Việt"}
    print("OK CLOUD: đổi máy vẫn tải được tiến độ")

    # 4. tiến độ cục bộ chơi lúc chưa đăng nhập được đẩy lên khi đăng nhập; bản cục bộ mới hơn không bị ghi đè
    may3 = make(srv)
    may3.save("auto", {"node": "n2"})
    may3.client.login("an", "matkhau123")
    pulled, pushed = may3.sync()
    assert srv.saves[("an", "auto")][0] == {"node": "n2"} and pushed >= 1
    srv.saves[("an", "slot1")] = ({"node": "cu"}, "2000-01-01T00:00:00+00:00")
    may3.save("slot1", {"node": "moi"})
    assert may3.pull() == 0 and may3.load("slot1") == {"node": "moi"}
    print("OK CLOUD: đồng bộ hai chiều, không ghi đè bản mới hơn")

    # 5. mất mạng: vẫn lưu cục bộ, không văng lỗi
    srv.down = True
    api.save("slot1", {"node": "offline"})
    assert api.load("slot1") == {"node": "offline"} and "kết nối" in api.last_error
    srv.down = False
    api.save("slot1", {"node": "online"})
    assert api.last_error == "" and srv.saves[("an", "slot1")][0] == {"node": "online"}
    print("OK CLOUD: mất mạng vẫn chơi và lưu cục bộ bình thường")

    # 6. xóa; token hết hạn / đăng xuất
    api.delete("slot1")
    assert api.load("slot1") is None and ("an", "slot1") not in srv.saves
    api.client.logout()
    before = srv.calls
    api.save("slot1", {"node": "x"})
    assert srv.calls == before and not api.client.logged_in
    api.client.token = "hong"
    api.save("slot1", {"node": "y"})
    assert not api.client.logged_in and "hết hạn" in api.last_error
    print("OK CLOUD: xóa, đăng xuất, phiên hết hạn")

    # 7. Mục 8: gửi điểm và bảng xếp hạng
    from game.scoring import compute_score
    api.client.login("an", "matkhau123")
    res = api.client.post_run("ngay_dau_di_lam", "B", {"empathy": 50, "professionalism": 60, "trust": 70})
    assert res["score"] == compute_score("B", 50, 60, 70) == 220 and res["rank"] == 1
    guest = make(srv)
    try:
        guest.client.post_run("x", "A", {})
        raise AssertionError("khách không được gửi điểm")
    except CloudError as e:
        assert "Chưa đăng nhập" in str(e)
    lb = guest.client.leaderboard()          # xem bảng không cần đăng nhập
    assert lb["items"][0]["username"] == "an" and lb["items"][0]["score"] == 220
    srv.down = True
    try:
        api.client.post_run("x", "A", {"empathy": 1, "professionalism": 1, "trust": 1})
        raise AssertionError("phải lỗi")
    except CloudError as e:
        assert "kết nối" in str(e)
    print("OK CLOUD: gửi điểm, xem bảng xếp hạng khi chưa đăng nhập, mất mạng báo lỗi")


def test_wake():
    """Lỗi 3: ping /health bất đồng bộ để đánh thức server, không chặn game, không đụng mạng khi test."""
    from game import cloud
    calls = []
    real = cloud._ping_async
    cloud._ping_async = calls.append
    try:
        c = cloud.CloudClient("http://x/api")                 # transport mặc định = thật
        assert c.wake(now=0) is True and calls == ["http://x/api/health"]
        assert c.wake(now=10) is False and len(calls) == 1      # chưa tới hạn thì không ping lại
        assert c.wake(now=cloud.WAKE_EVERY + 1) is True and len(calls) == 2
        fake = cloud.CloudClient("http://x/api", lambda *a, **k: (200, "{}"))   # transport giả (test)
        assert fake.wake(now=0) is False and len(calls) == 2
    finally:
        cloud._ping_async = real
    print("OK CLOUD: ping /health bất đồng bộ lúc khởi động, định kỳ 10 phút, test không đụng mạng")


if __name__ == "__main__":
    main()
    test_wake()
