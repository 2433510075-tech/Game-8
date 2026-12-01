# -*- coding: utf-8 -*-
"""Hình học biểu đồ radar (thuần Python): dùng chung cho pygame (ui.py) và xuất PNG (tools)."""
import math


def axis_angle(i, n):
    """Trục đầu tiên hướng lên trên, các trục sau theo chiều kim đồng hồ."""
    return -math.pi / 2 + 2 * math.pi * i / n


def axis_point(i, n, cx, cy, r, frac=1.0):
    a = axis_angle(i, n)
    return (cx + r * frac * math.cos(a), cy + r * frac * math.sin(a))


def polygon(values, cx, cy, r, vmax=100.0):
    """values: danh sách điểm theo thứ tự trục (0..vmax)."""
    n = len(values)
    return [axis_point(i, n, cx, cy, r, max(0.0, min(1.0, v / vmax))) for i, v in enumerate(values)]


def grid_polygon(n, cx, cy, r, frac):
    return [axis_point(i, n, cx, cy, r, frac) for i in range(n)]


def label_point(i, n, cx, cy, r, pad=26):
    return axis_point(i, n, cx, cy, r + pad)


def area(points):
    """Diện tích đa giác (công thức dây giày) - dùng để kiểm thử."""
    s = 0.0
    for k in range(len(points)):
        x1, y1 = points[k]
        x2, y2 = points[(k + 1) % len(points)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2
