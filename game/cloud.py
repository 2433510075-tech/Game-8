# -*- coding: utf-8 -*-
"""Mục 7 phần 2: lưu tiến độ lên server theo tài khoản.

CloudClient   - gọi API đăng nhập / đăng ký / /api/me/saves (transport thay được để test)
CloudSaveAPI  - giống SaveAPI nhưng khi đã đăng nhập thì lưu thêm lên server.
                Luôn lưu cục bộ trước, nên mất mạng hoặc server ngủ thì game vẫn chơi bình thường.
"""
import json
import sys
import time
from datetime import datetime, timezone

from .save_api import SaveAPI

API_URL = "https://game8-api-rvvy.onrender.com/api"
EVENTS_TIMEOUT = 3   # giây, riêng cho analytics
SCENARIOS_TIMEOUT = 5   # giây, tải danh sách kịch bản khi mở thư viện
WAKE_EVERY = 600     # giây; Render miễn phí ngủ sau ~15 phút không ai gọi, nên cứ 10 phút đánh thức lại
WAKE_TIMEOUT = 60    # giây; riêng cho ping đánh thức (chạy ở luồng phụ nên chờ lâu cũng không sao)
TIMEOUT = 8   # giây; Render miễn phí có thể ngủ nên lần gọi đầu hơi lâu


def _ping_async(url):
    """Gọi GET url mà KHÔNG chờ kết quả, để đánh thức máy chủ đang ngủ. Mọi lỗi đều bỏ qua."""
    try:
        if sys.platform == "emscripten":
            import platform
            x = platform.window.XMLHttpRequest.new()
            x.open("GET", url, True)      # True = bất đồng bộ: không làm đứng tab
            x.send()
            return
        import threading
        import urllib.request

        def run():
            try:
                urllib.request.urlopen(url, timeout=WAKE_TIMEOUT).read()
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()
    except Exception:
        pass


class CloudError(Exception):
    """Lỗi có thông báo tiếng Việt, hiển thị thẳng cho người chơi.
    status = mã HTTP nếu server đã trả lời; None nếu lỗi mạng (chưa tới được server)."""

    def __init__(self, message="", status=None):
        super().__init__(message)
        self.status = status


def default_transport(method, url, headers, body, timeout=TIMEOUT):
    """Trả về (status, text). Máy tính dùng urllib; trình duyệt (pygbag) dùng XMLHttpRequest."""
    if sys.platform == "emscripten":
        import platform
        # Chạy XMLHttpRequest hoàn toàn bằng JavaScript, chỉ trả về một chuỗi JSON cho Python
        args = json.dumps([method, url, headers, body])
        js = ("(function(a){try{var x=new XMLHttpRequest();x.open(a[0],a[1],false);"
              "for(var k in a[2])x.setRequestHeader(k,a[2][k]);x.send(a[3]);"
              "return JSON.stringify([x.status,x.responseText]);}"
              "catch(e){return JSON.stringify([0,String(e)]);}})(%s)" % args)
        status, text = json.loads(str(platform.window.eval(js)))
        if not status:
            raise OSError(text)
        return status, text
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, data=body.encode("utf-8") if body else None,
                                 headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


class CloudClient:
    def __init__(self, base_url=API_URL, transport=None):
        self.base = base_url.rstrip("/")
        self.transport = transport or default_transport
        self.token = None
        self.user = None
        self._last_wake = None

    def wake(self, now=None):
        """Gửi ping /health bất đồng bộ để đánh thức máy chủ, tối đa mỗi WAKE_EVERY giây một lần.
        Chỉ chạy với transport mặc định (test dùng transport giả thì không đụng mạng). Trả về True nếu vừa gửi."""
        if self.transport is not default_transport:
            return False
        t = time.time() if now is None else now
        if self._last_wake is not None and t - self._last_wake < WAKE_EVERY:
            return False
        self._last_wake = t
        _ping_async(self.base + "/health")
        return True

    @property
    def logged_in(self):
        return self.token is not None

    def _call(self, method, path, data=None, auth=True, timeout=None):
        headers = {"Content-Type": "application/json"}
        if auth and self.token:
            headers["Authorization"] = "Bearer " + self.token
        body = json.dumps(data, ensure_ascii=False) if data is not None else None
        try:
            if timeout is None:
                status, text = self.transport(method, self.base + path, headers, body)
            else:
                status, text = self.transport(method, self.base + path, headers, body, timeout=timeout)
        except Exception as e:
            print("Lỗi gọi API:", repr(e))
            raise CloudError("Không kết nối được máy chủ (%s)" % str(e)[:40])
        try:
            js = json.loads(text) if text else None
        except ValueError:
            js = None
        if status >= 400:
            detail = js.get("detail") if isinstance(js, dict) else None
            if isinstance(detail, list):   # lỗi kiểm tra dữ liệu của FastAPI
                detail = "Tên đăng nhập 3-32 ký tự (chữ, số, _ . -), mật khẩu tối thiểu 8 ký tự"
            if status == 401 and auth and self.token:
                self.token = None
                detail = "Phiên đăng nhập hết hạn, hãy đăng nhập lại"
            raise CloudError(detail or "Lỗi máy chủ (%d)" % status, status=status)
        return status, js

    def _set(self, js):
        self.token = js["access_token"]
        self.user = js["user"]
        return self.user

    def login(self, username, password):
        _, js = self._call("POST", "/auth/login", {"username": username, "password": password}, auth=False)
        return self._set(js)

    def register(self, username, password):
        _, js = self._call("POST", "/auth/register", {"username": username, "password": password}, auth=False)
        return self._set(js)

    def logout(self):
        self.token = None
        self.user = None

    def post_run(self, scenario_id, ending, stats):
        """Gửi kết quả một lượt chơi. Trả về {score, rank, total_players, personal_best}."""
        _, js = self._call("POST", "/me/runs", {
            "scenario_id": scenario_id, "ending": ending,
            "empathy": int(stats.get("empathy", 0)),
            "professionalism": int(stats.get("professionalism", 0)),
            "trust": int(stats.get("trust", 0))})
        return js

    def my_stats(self):
        """Hồ sơ + thống kê cá nhân (cần đăng nhập)."""
        _, js = self._call("GET", "/me/stats")
        return js

    def leaderboard(self, scenario_id=None, limit=10):
        """Bảng xếp hạng công khai, không cần đăng nhập."""
        path = "/leaderboard?limit=%d" % limit
        if scenario_id:
            path += "&scenario_id=" + scenario_id
        _, js = self._call("GET", path, auth=False)
        return js

    def server_scenarios(self):
        """Mục 10: kịch bản admin đã thêm trên server (JSON đầy đủ). Công khai, không cần đăng nhập."""
        _, js = self._call("GET", "/scenarios?full=true", auth=False, timeout=SCENARIOS_TIMEOUT)
        return [it["data"] for it in (js or {}).get("items", []) if it.get("source") == "db" and it.get("data")]

    def put_save(self, slot, snapshot):
        self._call("PUT", "/me/saves/" + slot, {"state": snapshot})

    def get_save(self, slot):
        _, js = self._call("GET", "/me/saves/" + slot)
        return js

    def list_saves(self):
        _, js = self._call("GET", "/me/saves")
        return js["items"]

    def delete_save(self, slot):
        self._call("DELETE", "/me/saves/" + slot)

    def send_events(self, events, player_id):
        """Mục 9: gửi lô sự kiện chơi. Timeout ngắn vì analytics không được làm game đứng lâu."""
        self._call("POST", "/events", {"player_id": player_id, "events": events}, timeout=EVENTS_TIMEOUT)


def _ts(iso):
    try:
        d = datetime.fromisoformat(iso)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return int(d.timestamp())   # saved_at cục bộ là số nguyên giây nên so sánh cũng theo giây
    except (ValueError, TypeError):
        return 0


class CloudSaveAPI(SaveAPI):
    def __init__(self, backend=None, client=None):
        super().__init__(backend)
        self.client = client or CloudClient()
        self.last_error = ""

    def _try(self, fn, *a):
        if not self.client.logged_in:
            return None
        try:
            self.last_error = ""
            return fn(*a)
        except CloudError as e:
            self.last_error = str(e)
            return None

    def save(self, slot, snapshot):
        super().save(slot, snapshot)
        self._try(self.client.put_save, slot, snapshot)
        return True

    def delete(self, slot):
        super().delete(slot)
        self._try(self.client.delete_save, slot)

    def pull(self):
        """Sau khi đăng nhập: kéo tiến độ từ server về máy. Ô nào server mới hơn thì ghi đè bản cục bộ.
        Trả về số ô đã kéo về."""
        items = self._try(self.client.list_saves)
        if not items:
            return 0
        local = {s["slot"]: s["saved_at"] for s in self.list_slots()}
        n = 0
        for it in items:
            slot = it["slot"]
            remote = _ts(it["updated_at"])
            if slot in local and local[slot] >= remote:
                continue
            got = self._try(self.client.get_save, slot)
            if got is None:
                continue
            payload = {"slot": slot, "saved_at": remote, "data": got["state"]}
            self.backend.write(slot, json.dumps(payload, ensure_ascii=False))
            n += 1
        return n

    def push_all(self):
        """Đẩy các ô cục bộ mới hơn (hoặc chưa có) lên server, dùng khi vừa đăng nhập."""
        remote = {}
        for it in (self._try(self.client.list_saves) or []):
            remote[it["slot"]] = _ts(it["updated_at"])
        n = 0
        for s in self.list_slots():
            if s["slot"] in remote and remote[s["slot"]] >= s["saved_at"]:
                continue
            data = self.load(s["slot"])
            if data is not None and self._try(self.client.put_save, s["slot"], data) is None \
                    and self.last_error:
                break
            n += 1
        return n

    def sync(self):
        """Đăng nhập xong gọi hàm này: kéo rồi đẩy."""
        return self.pull(), self.push_all()
