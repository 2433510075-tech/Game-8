# -*- coding: utf-8 -*-
"""Thêm một kịch bản JSON vào thư viện (scenarios/user/) sau khi kiểm tra hợp lệ.

  python tools/add_scenario.py duong_dan/kich_ban.json [--overwrite]
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from game.library import Library  # noqa: E402


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    with open(args[0], "r", encoding="utf-8") as f:
        text = f.read()
    rep, scn = Library().add(text, overwrite="--overwrite" in argv)
    print(rep.format())
    if scn:
        print("Đã thêm '%s' vào scenarios/user/. Mở game để chơi ngay." % scn["id"])
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
