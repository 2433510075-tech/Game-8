# -*- coding: utf-8 -*-
"""API lưu tiến độ.

SaveAPI(backend).save(slot, snapshot) / load(slot) / list_slots() / delete(slot)

Backend:
  FileBackend         - máy tính: lưu JSON trong thư mục saves/
  LocalStorageBackend - trình duyệt (pygbag/emscripten): lưu vào window.localStorage
  MemoryBackend       - dùng cho test
"""
import json
import os
import sys
import time

PREFIX = "game8vn."   # tiền tố khóa localStorage; thư viện kịch bản dùng "game8vn.scn."


class MemoryBackend:
    def __init__(self):
        self.data = {}

    def write(self, key, text):
        self.data[key] = text

    def read(self, key):
        return self.data.get(key)

    def remove(self, key):
        self.data.pop(key, None)

    def keys(self):
        return list(self.data.keys())


class FileBackend:
    def __init__(self, folder=None):
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.folder = folder or os.path.join(base, "saves")
        os.makedirs(self.folder, exist_ok=True)

    def _path(self, key):
        return os.path.join(self.folder, key + ".json")

    def write(self, key, text):
        tmp = self._path(key) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, self._path(key))   # ghi nguyên tử, tránh file hỏng

    def read(self, key):
        try:
            with open(self._path(key), "r", encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None

    def remove(self, key):
        try:
            os.remove(self._path(key))
        except OSError:
            pass

    def keys(self):
        return [f[:-5] for f in os.listdir(self.folder) if f.endswith(".json")]


class LocalStorageBackend:
    """Chạy trong trình duyệt qua pygbag (module `platform` của emscripten)."""

    def __init__(self, prefix=PREFIX + "saves."):
        import platform  # pygbag cung cấp platform.window
        self.ls = platform.window.localStorage
        self.prefix = prefix

    def write(self, key, text):
        self.ls.setItem(self.prefix + key, text)

    def read(self, key):
        v = self.ls.getItem(self.prefix + key)
        return None if v is None else str(v)

    def remove(self, key):
        self.ls.removeItem(self.prefix + key)

    def keys(self):
        out = []
        for i in range(int(self.ls.length)):
            k = str(self.ls.key(i))
            if k.startswith(self.prefix):
                out.append(k[len(self.prefix):])
        return out


def default_backend(kind="saves"):
    """kind: 'saves' (tiến độ), 'scenarios' (kịch bản người dùng thêm) hoặc 'meta' (id người chơi ẩn danh)."""
    if sys.platform == "emscripten":
        try:
            return LocalStorageBackend(PREFIX + {"scenarios": "scn.", "meta": "meta."}.get(kind, "saves."))
        except Exception:
            return MemoryBackend()
    try:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if kind == "scenarios":
            return FileBackend(os.path.join(base, "scenarios", "user"))
        if kind == "meta":
            return FileBackend(os.path.join(base, "saves", "meta"))
        return FileBackend()
    except OSError:
        return MemoryBackend()


class SaveAPI:
    def __init__(self, backend=None):
        self.backend = backend or default_backend()

    def save(self, slot, snapshot):
        payload = {"slot": slot, "saved_at": int(time.time()), "data": snapshot}
        self.backend.write(slot, json.dumps(payload, ensure_ascii=False))
        return True

    def load(self, slot):
        """Trả về snapshot hoặc None nếu không có / file hỏng."""
        raw = self.backend.read(slot)
        if not raw:
            return None
        try:
            return json.loads(raw)["data"]
        except (ValueError, KeyError, TypeError):
            return None

    def exists(self, slot):
        return self.load(slot) is not None

    def delete(self, slot):
        self.backend.remove(slot)

    def list_slots(self):
        out = []
        for k in sorted(self.backend.keys()):
            try:
                meta = json.loads(self.backend.read(k))
                out.append({"slot": k, "saved_at": meta.get("saved_at", 0)})
            except (ValueError, TypeError):
                continue
        return out
