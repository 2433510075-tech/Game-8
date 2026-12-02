# -*- coding: utf-8 -*-
"""Chạy: python tests/test_analytics.py  (không cần pygame, không cần fastapi: dùng server giả)"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.analytics import BATCH, MAX_BUFFER, RETRY_AFTER, Tracker  # noqa: E402
from game.cloud import CloudClient  # noqa: E402
from game.save_api import MemoryBackend  # noqa: E402


class FakeEvents:
    def __init__(self):
        self.batches = []
        self.headers = []
        self.timeouts = []
        self.down = False
        self.status = 201
        self.script = []         # mã trả về theo từng lần gọi (hết thì dùng self.status)

    def __call__(self, method, url, headers, body, timeout=None):
        if self.down:
            raise OSError("mất mạng")
        assert method == "POST" and url.endswith("/api/events"), (method, url)
        self.batches.append(json.loads(body))
        self.headers.append(headers)
        self.timeouts.append(timeout)
        st = self.script.pop(0) if self.script else self.status
        return st, json.dumps({"accepted": len(self.batches[-1]["events"])} if st < 400 else {"detail": "từ chối"})


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def main():
    # 1. ghi và gửi một lượt chơi đầy đủ; có timeout ngắn
    srv, clock = FakeEvents(), Clock()
    t = Tracker(CloudClient("http://x/api", srv), MemoryBackend(), clock)
    t.start("ngay_dau_di_lam")
    t.choice("ngay_dau_di_lam", "c1", 2)
    t.ending("ngay_dau_di_lam", "end_a", "A")
    assert srv.batches == [] and len(t.buffer) == 3
    assert t.flush() == 3 and t.buffer == []
    body = srv.batches[0]
    assert body["player_id"] == t.player_id
    assert body["events"] == [
        {"scenario_id": "ngay_dau_di_lam", "event_type": "start"},
        {"scenario_id": "ngay_dau_di_lam", "event_type": "choice", "node_id": "c1", "choice_id": "2"},
        {"scenario_id": "ngay_dau_di_lam", "event_type": "ending", "node_id": "end_a", "choice_id": "A"},
    ]
    assert srv.timeouts[0] is not None and srv.timeouts[0] <= 5
    assert "Authorization" not in srv.headers[0]          # khách: không có token
    print("OK ANALYTICS: ghi start/choice/ending và gửi một lô")

    # 2. đã đăng nhập thì gửi kèm token
    srv2 = FakeEvents()
    cl = CloudClient("http://x/api", srv2)
    cl.token = "tok:an"
    t2 = Tracker(cl, MemoryBackend(), clock)
    t2.start("s")
    t2.flush()
    assert srv2.headers[0].get("Authorization") == "Bearer tok:an"
    print("OK ANALYTICS: đăng nhập thì gửi kèm token")

    # 3. quá 50 sự kiện thì tách lô
    srv3 = FakeEvents()
    t3 = Tracker(CloudClient("http://x/api", srv3), MemoryBackend(), clock)
    for i in range(BATCH + 10):
        t3.choice("s", "c1", i % 3)
    assert t3.should_flush and t3.flush() == BATCH + 10
    assert [len(b["events"]) for b in srv3.batches] == [BATCH, 10]
    print("OK ANALYTICS: tách lô tối đa %d sự kiện" % BATCH)

    # 4. mất mạng: không ném lỗi, giữ sự kiện, nghỉ rồi thử lại, không mất dữ liệu
    srv4, clock4 = FakeEvents(), Clock()
    t4 = Tracker(CloudClient("http://x/api", srv4), MemoryBackend(), clock4)
    srv4.down = True
    t4.start("s")
    assert t4.flush() == 0 and len(t4.buffer) == 1 and "kết nối" in t4.last_error
    srv4.down = False
    assert t4.flush() == 0 and srv4.batches == []          # còn trong thời gian nghỉ
    clock4.t += RETRY_AFTER + 1
    assert t4.flush() == 1 and t4.buffer == [] and t4.last_error == ""
    print("OK ANALYTICS: mất mạng không lỗi, giữ lại và gửi bù sau thời gian nghỉ")

    # 5. server từ chối (422/500) cũng không làm sập game
    srv5, clock5 = FakeEvents(), Clock()
    srv5.status = 500
    t5 = Tracker(CloudClient("http://x/api", srv5), MemoryBackend(), clock5)
    t5.start("s")
    assert t5.flush() == 0 and len(t5.buffer) == 1
    print("OK ANALYTICS: server lỗi không làm sập game")

    # 6. bộ đệm có giới hạn; client None thì bỏ qua
    t6 = Tracker(None, MemoryBackend(), clock)
    for _ in range(MAX_BUFFER + 25):
        t6.start("s")
    assert len(t6.buffer) == MAX_BUFFER and t6.flush() == 0
    print("OK ANALYTICS: bộ đệm có giới hạn, không client thì không gửi")

    # 7. player_id ẩn danh được nhớ giữa các lần mở game, không lẫn vào ô lưu
    mem = MemoryBackend()
    a = Tracker(None, mem, clock).player_id
    b = Tracker(None, mem, clock).player_id
    assert a == b and 8 <= len(a) <= 64 and a.replace("-", "").replace("_", "").isalnum()
    mem.write("player_id", "hong{")
    c = Tracker(None, mem, clock).player_id
    assert c != "hong{" and 8 <= len(c) <= 64
    print("OK ANALYTICS: player_id ẩn danh được nhớ, dữ liệu hỏng thì tạo mới")

    # 8. server từ chối hẳn một lô (422): bỏ lô đó, các lô sau vẫn gửi, không kẹt mãi
    srv8, clock8 = FakeEvents(), Clock()
    srv8.script = [422, 201]
    t8 = Tracker(CloudClient("http://x/api", srv8), MemoryBackend(), clock8)
    for i in range(BATCH + 5):
        t8.choice("s", "c1", i % 3)
    assert t8.flush() == 5 and t8.buffer == [] and t8.dropped == BATCH
    assert t8.retry_at == 0.0          # không bị nghỉ 60 giây
    print("OK ANALYTICS: lô bị 4xx thì bỏ, lô sau vẫn gửi tiếp")

    # 9. lỗi tạm thời (5xx, 429, 408) thì vẫn giữ lại thử sau
    for code in (500, 503, 429, 408):
        s9, c9 = FakeEvents(), Clock()
        s9.status = code
        t9 = Tracker(CloudClient("http://x/api", s9), MemoryBackend(), c9)
        t9.start("s")
        assert t9.flush() == 0 and len(t9.buffer) == 1 and t9.dropped == 0 and t9.retry_at > c9.t, code
        s9.status = 201
        c9.t += RETRY_AFTER + 1
        assert t9.flush() == 1 and t9.buffer == []
    print("OK ANALYTICS: 5xx/429/408 giữ lại và gửi bù")

    # 10. id sai định dạng (dấu cách, tiếng Việt) bị bỏ ngay khi ghi, không làm hỏng lô chung
    s10 = FakeEvents()
    t10 = Tracker(CloudClient("http://x/api", s10), MemoryBackend(), clock)
    t10.start("s")
    t10.choice("s", "nút lạ có dấu cách", 0)
    t10.choice("s", "c" * 65, 0)
    t10.choice("s", "c1", 1)
    assert len(t10.buffer) == 2 and t10.dropped == 2
    assert t10.flush() == 2 and [e["event_type"] for e in s10.batches[0]["events"]] == ["start", "choice"]
    print("OK ANALYTICS: id sai định dạng bị bỏ riêng, không kéo theo cả lô")

    # 11. validator cấm id node ngoài bộ ký tự mà server nhận
    from game import scenario, validator
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "scenarios", "01_ngay_dau_di_lam.json"), encoding="utf-8") as f:
        raw = json.load(f)
    assert not any("không hợp lệ" in e for e in validator.validate(scenario.from_dict(raw)).errors)
    raw["nodes"].append({"id": "nút lạ", "type": "end", "title": "x", "grade": "A"})
    errs = validator.validate(scenario.from_dict(raw)).errors
    assert any("id node 'nút lạ' không hợp lệ" in e for e in errs), errs
    print("OK ANALYTICS: validator chặn id node có dấu cách/tiếng Việt")


if __name__ == "__main__":
    main()
    print("TẤT CẢ TEST ANALYTICS ĐẠT")
