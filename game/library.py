# -*- coding: utf-8 -*-
"""Thư viện tình huống (Task 5): kịch bản có sẵn trong scenarios/ + kịch bản người dùng thêm.

Kịch bản từ server (admin thêm qua API, mục 10) có source "server". Kịch bản người dùng nằm ở scenarios/user/*.json (máy tính) hoặc localStorage (web, khóa
"game8vn.scn.<id>"). Mọi kịch bản đều phải qua validator trước khi vào thư viện.
"""
import json
import os
import re

from . import scenario, validator
from .save_api import default_backend

ID_RE = re.compile(r"^[a-z0-9_]{2,60}$")


class Library:
    def __init__(self, user_backend=None, bundled_dir=None, remote=None):
        self.user = user_backend if user_backend is not None else default_backend("scenarios")
        self.bundled_dir = bundled_dir or os.path.join(scenario.base_dir(), "scenarios")
        self.remote = remote          # hàm không tham số -> list dict kịch bản từ server (mục 10)
        self.remote_ok = None         # None: chưa thử; True/False: lần tải gần nhất thành công hay không
        self._remote_items = []       # lần tải thành công gần nhất; mất mạng thì dùng lại bản này
        self._cache = {}

    # ---------------------------------------------------------------- đọc
    def _bundled_files(self):
        try:
            names = sorted(f for f in os.listdir(self.bundled_dir) if f.endswith(".json"))
        except OSError:
            return []
        return [os.path.join(self.bundled_dir, f) for f in names]

    def _read_all(self):
        """Trả về danh sách (source, scn). Kịch bản lỗi bị bỏ qua nhưng không làm sập game."""
        out = []
        for path in self._bundled_files():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    out.append(("bundled", scenario.loads(f.read())))
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
        for raw_scn in self._remote_items:
            try:
                out.append(("server", scenario.from_dict(raw_scn)))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
        for key in sorted(self.user.keys()):
            raw = self.user.read(key)
            if not raw:
                continue
            try:
                out.append(("user", scenario.loads(raw)))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
        return out

    def refresh(self, fetch=False):
        """fetch=True: hỏi server danh sách kịch bản mới (chặn tối đa vài giây). Lỗi mạng thì giữ bản cũ."""
        if fetch and self.remote is not None:
            try:
                got = self.remote()
                if isinstance(got, list):
                    self._remote_items = [d for d in got if isinstance(d, dict)]
                self.remote_ok = isinstance(got, list)
            except Exception:
                self.remote_ok = False
        self._cache = {}
        for source, scn in self._read_all():
            if scn.get("id") in self._cache:
                continue            # id trùng: ưu tiên có sẵn, rồi tới server, rồi tới máy người chơi
            rep = validator.validate(scn)
            if rep.ok:
                self._cache[scn["id"]] = (source, scn, rep)
        return self.list()

    def list(self):
        if not self._cache:
            self.refresh_if_empty()
        return [{"id": i, "title": s["title"], "summary": s.get("summary", ""), "source": src,
                 "endings": sorted(rep.info.get("grades", {})), "paths": rep.info.get("paths", 0)}
                for i, (src, s, rep) in self._cache.items()]

    def refresh_if_empty(self):
        if not self._cache:
            self.refresh()

    def get(self, sid):
        self.refresh_if_empty()
        item = self._cache.get(sid)
        return item[1] if item else None

    # ------------------------------------------------------------ quản lý
    def add(self, text, overwrite=False):
        """Thêm kịch bản từ văn bản JSON. Trả về (report, scn hoặc None)."""
        rep = validator.Report()
        try:
            data = json.loads(text)
            scn = scenario.from_dict(data)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            rep.err("Không đọc được JSON: %s" % e)
            return rep, None
        rep = validator.validate(scn)
        if not rep.ok:
            return rep, None
        sid = scn["id"]
        if not ID_RE.match(sid):
            rep.err("'id' chỉ gồm chữ thường không dấu, số, gạch dưới (2-60 ký tự)")
            return rep, None
        self.refresh_if_empty()
        cur = self._cache.get(sid)
        if cur and (cur[0] == "bundled" or not overwrite):
            rep.err("Đã có kịch bản id '%s' trong thư viện" % sid)
            return rep, None
        self.user.write(sid, json.dumps(data, ensure_ascii=False, indent=1))
        self.refresh()
        return rep, self.get(sid)

    def remove(self, sid):
        self.refresh_if_empty()
        cur = self._cache.get(sid)
        if not cur or cur[0] != "user":
            return False
        self.user.remove(sid)
        self.refresh()
        return True
