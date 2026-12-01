# -*- coding: utf-8 -*-
"""Đóng gói game thành web (pygbag) vào thư mục dist/ kèm trang quản trị.

  pip install pygbag
  python tools/build_web.py          # -> dist/index.html, dist/admin.html, ...
  python -m http.server -d dist 8000 # chạy thử: http://localhost:8000
"""
import glob
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGE = os.path.join(ROOT, "build_src")      # chỉ chứa phần game cần cho web
DIST = os.path.join(ROOT, "dist")


def main():
    shutil.rmtree(STAGE, ignore_errors=True)
    shutil.rmtree(DIST, ignore_errors=True)
    os.makedirs(STAGE)
    shutil.copy(os.path.join(ROOT, "main.py"), STAGE)
    shutil.copytree(os.path.join(ROOT, "game"), os.path.join(STAGE, "game"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(STAGE, "assets"))
    os.makedirs(os.path.join(STAGE, "scenarios"))
    ids = []
    for f in sorted(glob.glob(os.path.join(ROOT, "scenarios", "*.json"))):
        shutil.copy(f, os.path.join(STAGE, "scenarios"))
        ids.append(json.load(open(f, encoding="utf-8"))["id"])
    for f in sorted(glob.glob(os.path.join(ROOT, "scenarios", "user", "*.json"))):   # kịch bản đã thêm sẵn
        shutil.copy(f, os.path.join(STAGE, "scenarios", "user_" + os.path.basename(f)))
    subprocess.check_call([sys.executable, "-m", "pygbag", "--build", STAGE])
    shutil.copytree(os.path.join(STAGE, "build", "web"), DIST)
    shutil.copy(os.path.join(ROOT, "web", "admin.html"), DIST)
    shutil.copy(os.path.join(ROOT, "web", "validator.js"), DIST)
    with open(os.path.join(DIST, "bundled_ids.js"), "w", encoding="utf-8") as f:
        f.write("window.GAME8_BUNDLED_IDS = %s;\n" % json.dumps(ids))
    open(os.path.join(DIST, ".nojekyll"), "w").close()   # GitHub Pages: không xử lý Jekyll
    # kiểm tra nhanh bản build có đủ file
    for need in ("index.html", "admin.html", "validator.js", "bundled_ids.js"):
        if not os.path.exists(os.path.join(DIST, need)):
            sys.exit("Thiếu %s trong dist/" % need)
    print("Xong: dist/ (index.html = game, admin.html = quản trị)")


if __name__ == "__main__":
    main()
