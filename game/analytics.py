# -*- coding: utf-8 -*-
"""Mục 9 (phía game): ghi lại lượt chơi, lựa chọn, kết cục rồi gửi lên server theo lô.

Thuần Python, không phụ thuộc pygame. Nguyên tắc: analytics không bao giờ được làm hỏng hay làm
chậm việc chơi. Gửi lỗi thì giữ lại thử sau (nghỉ 60 giây giữa các lần thử), không báo lỗi cho người chơi.

Quy ước sự kiện (khớp server/routers/events.py):
  start  : bắt đầu một tình huống
  choice : node_id = node lựa chọn, choice_id = chỉ số phương án ("0", "1", ...)
  ending : node_id = node kết cục, choice_id = hạng A-D
"""
import json
import re
import time
import uuid

from .cloud import CloudError

BATCH = 50           # khớp MAX_BATCH của server
MAX_BUFFER = 200     # quá số này thì bỏ sự kiện cũ nhất
RETRY_AFTER = 60     # giây
FLUSH_AT = 20        # đủ chừng này sự kiện thì gửi ngay
PID_KEY = "player_id"
ID_PATTERN = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")   # khớp ID_PATTERN của server/routers/events.py
RETRY_STATUS = (408, 429)   # lỗi 4xx nhưng nên thử lại sau; các 4xx khác = server từ chối hẳn


def is_permanent(err):
    """Lô bị server từ chối vì dữ liệu (4xx, trừ 408/429): gửi lại vẫn lỗi y như cũ nên phải bỏ."""
    st = getattr(err, "status", None)
    return st is not None and 400 <= st < 500 and st not in RETRY_STATUS


def new_player_id():
    return "p" + uuid.uuid4().hex[:20]


class Tracker:
    def __init__(self, client=None, backend=None, clock=time.time):
        """client: CloudClient (None = không gửi đi đâu, chỉ bỏ qua). backend: nơi nhớ player_id ẩn danh."""
        self.client = client
        self.backend = backend
        self.clock = clock
        self.buffer = []
        self.retry_at = 0.0
        self.last_error = ""
        self.sent = 0
        self.dropped = 0     # số sự kiện đã bỏ (id sai định dạng hoặc server từ chối hẳn)
        self.player_id = self._load_pid()

    # ------------------------------------------------------------ người chơi
    def _load_pid(self):
        if self.backend is None:
            return new_player_id()
        try:
            raw = self.backend.read(PID_KEY)
            pid = json.loads(raw)["id"] if raw else None
            if isinstance(pid, str) and 8 <= len(pid) <= 64:
                return pid
        except (ValueError, KeyError, TypeError):
            pass
        pid = new_player_id()
        try:
            self.backend.write(PID_KEY, json.dumps({"id": pid}))
        except Exception:
            pass
        return pid

    # ------------------------------------------------------------------ ghi
    def track(self, event_type, scenario_id, node_id=None, choice_id=None):
        ev = {"scenario_id": str(scenario_id), "event_type": event_type}
        if node_id is not None:
            ev["node_id"] = str(node_id)
        if choice_id is not None:
            ev["choice_id"] = str(choice_id)
        # id sai định dạng (dấu cách, tiếng Việt...) làm cả lô bị server từ chối: bỏ riêng sự kiện đó ngay tại đây
        if not all(ID_PATTERN.match(v) for k, v in ev.items() if k != "event_type"):
            self.dropped += 1
            return
        self.buffer.append(ev)
        if len(self.buffer) > MAX_BUFFER:
            del self.buffer[:len(self.buffer) - MAX_BUFFER]

    def start(self, scenario_id):
        self.track("start", scenario_id)

    def choice(self, scenario_id, node_id, index):
        self.track("choice", scenario_id, node_id, int(index))

    def ending(self, scenario_id, node_id, grade):
        self.track("ending", scenario_id, node_id, grade)

    @property
    def should_flush(self):
        return len(self.buffer) >= FLUSH_AT

    # ------------------------------------------------------------------ gửi
    def flush(self):
        """Gửi các sự kiện đang chờ. Trả về số sự kiện đã gửi. Không bao giờ ném lỗi."""
        if not self.buffer or self.client is None or self.clock() < self.retry_at:
            return 0
        total = 0
        while self.buffer:
            batch = self.buffer[:BATCH]
            try:
                self.client.send_events(batch, self.player_id)
            except CloudError as e:
                self.last_error = str(e)
                if is_permanent(e):          # 4xx: bỏ lô này, gửi tiếp các lô sau (không kẹt mãi)
                    del self.buffer[:len(batch)]
                    self.dropped += len(batch)
                    continue
                self.retry_at = self.clock() + RETRY_AFTER     # lỗi mạng hoặc 5xx: giữ lại thử sau
                break
            except Exception as e:   # analytics không được làm sập game
                self.last_error = type(e).__name__
                self.retry_at = self.clock() + RETRY_AFTER
                break
            del self.buffer[:len(batch)]
            total += len(batch)
            self.sent += len(batch)
            self.last_error = ""
        return total
