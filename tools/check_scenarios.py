# -*- coding: utf-8 -*-
"""Kiểm tra cú pháp + node chết + mô phỏng mọi đường đi.

  python tools/check_scenarios.py                  # kiểm tra mọi file trong scenarios/
  python tools/check_scenarios.py a.json b.yaml    # kiểm tra file chỉ định
Thoát với mã 1 nếu có lỗi (dùng trong CI).
"""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from game import scenario, validator  # noqa: E402


def main(argv):
    files = argv or sorted(glob.glob(os.path.join(ROOT, "scenarios", "*.json"))
                           + glob.glob(os.path.join(ROOT, "scenarios", "*", "*.json")))
    bad = 0
    for f in files:
        try:
            rep = validator.validate(scenario.load_file(f))
        except (ValueError, KeyError, TypeError) as e:
            print("%s: KHÔNG ĐỌC ĐƯỢC (%s)" % (f, e))
            bad += 1
            continue
        print("%s: %s" % (os.path.relpath(f, ROOT), "OK" if rep.ok else "LỖI"))
        for line in rep.format().splitlines():
            if line != "OK":
                print("   " + line)
        bad += 0 if rep.ok else 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
