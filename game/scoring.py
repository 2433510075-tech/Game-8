# -*- coding: utf-8 -*-
"""Mục 8: công thức điểm xếp hạng. Thuần Python; server và game dùng chung để hai bên luôn khớp nhau.

Điểm = empathy + professionalism + trust (0-300) + thưởng theo kết cục (A 60, B 40, C 20, D 0). Tối đa 360.
"""

ENDING_BONUS = {"A": 60, "B": 40, "C": 20, "D": 0}
MAX_SCORE = 300 + max(ENDING_BONUS.values())


def compute_score(ending, empathy, professionalism, trust):
    return int(empathy) + int(professionalism) + int(trust) + ENDING_BONUS[ending]
