# -*- coding: utf-8 -*-
"""Mục 10 phía game (không cần pygame/fastapi): thư viện nạp kịch bản từ server, mất mạng vẫn chạy."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.cloud import CloudClient  # noqa: E402
from game.library import Library  # noqa: E402
from game.save_api import MemoryBackend  # noqa: E402

BUNDLED = {"ngay_dau_di_lam", "cong_lao_bi_nhan_ho", "khach_hang_noi_gian", "viec_giao_cuoi_tuan"}


def load_json(name):
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenarios", name),
              encoding="utf-8") as f:
        return json.load(f)


def main():
    base = load_json("01_ngay_dau_di_lam.json")
    extra = dict(base, id="kich_ban_server", title="Kịch bản từ server")
    clash = dict(base, id="khach_hang_noi_gian", title="Trùng id có sẵn")
    broken = {"id": "hong_nang", "title": "Hỏng", "nodes": []}

    state = {"down": False, "calls": []}

    def transport(method, url, headers, body, timeout=0):
        state["calls"].append((method, url.split("/api", 1)[1], timeout))
        if state["down"]:
            raise OSError("mất mạng")
        assert url.endswith("/scenarios?full=true") and "Authorization" not in headers
        items = [{"id": "kich_ban_server", "source": "db", "data": extra},
                 {"id": "khach_hang_noi_gian", "source": "db", "data": clash},
                 {"id": "hong_nang", "source": "db", "data": broken},
                 {"id": "co_san", "source": "bundled"}]
        return 200, json.dumps({"items": items})

    client = CloudClient(transport=transport)
    lib = Library(user_backend=MemoryBackend(), remote=client.server_scenarios)

    # Chưa fetch: chỉ có kịch bản có sẵn; gọi get/list không đụng mạng
    assert {i["id"] for i in lib.list()} == BUNDLED and not state["calls"]
    print("OK: chưa fetch thì chỉ có kịch bản có sẵn, không gọi mạng")

    lib.refresh(fetch=True)
    ids = {i["id"]: i for i in lib.list()}
    assert set(ids) == BUNDLED | {"kich_ban_server"}, set(ids)
    assert ids["kich_ban_server"]["source"] == "server"
    assert lib.get("khach_hang_noi_gian")["title"] != "Trùng id có sẵn"     # id trùng: bản có sẵn thắng
    assert "hong_nang" not in ids                                           # không qua validator thì bỏ
    assert lib.get("kich_ban_server")["title"] == "Kịch bản từ server"
    assert state["calls"][-1][2] == 5                                       # timeout ngắn
    print("OK: nạp kịch bản server, id trùng bị bỏ, kịch bản hỏng bị bỏ")

    # Mất mạng: giữ danh sách lần trước, không ném lỗi
    state["down"] = True
    lib.refresh(fetch=True)
    assert "kich_ban_server" in {i["id"] for i in lib.list()}
    print("OK: mất mạng vẫn giữ kịch bản đã tải")

    # Server trả lỗi 500/JSON rác cũng không làm sập
    for status, text in ((500, "oops"), (200, "khong phai json")):
        lib2 = Library(user_backend=MemoryBackend(),
                       remote=CloudClient(transport=lambda *a, **k: (status, text)).server_scenarios)
        lib2.refresh(fetch=True)
        assert {i["id"] for i in lib2.list()} == BUNDLED
    print("OK: server lỗi thì chỉ dùng kịch bản có sẵn")

    # Không có remote: hành vi cũ
    assert {i["id"] for i in Library(user_backend=MemoryBackend()).refresh(fetch=True)} == BUNDLED
    print("OK: không cấu hình remote thì như cũ")


if __name__ == "__main__":
    main()
