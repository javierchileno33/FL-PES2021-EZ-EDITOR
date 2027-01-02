"""Overall rating as PES 2021 / Football Life compute it from a player's abilities.

Checked against the game on 2027-01-02: FL 2027 shows Courtois at 87, like this formula (the plain
average used before gave 92). Weights, bonuses and curve ported from fldailyedit
(crates/fl-save/src/rating.rs, https://github.com/gvoze32/fldailyedit), which credits them to
Ejogc327's PES 2020 Editor.

MIT License

Copyright (c) 2026 gvoze32

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

# Weight of each outfield ability (pesdb.ABIL_BITS order, first 20), per position GK..CF
WEIGHTS = (
    (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.11, 0.11, 0, 0, 0, 0, 0),
    (0, 0, 0, 0, 0, 0, 0, 0.22, 0, 0, 0.1, 0, 0, 0.19, 0.19, 0, 0.09, 0.25, 0.17, 0.08),
    (0.06, 0.09, 0.09, 0.05, 0, 0.14, 0, 0, 0, 0, 0.16, 0.14, 0, 0.11, 0.08, 0.04, 0.14, 0.14, 0.08, 0.05),
    (0.06, 0.09, 0.09, 0.05, 0, 0.14, 0, 0, 0, 0, 0.16, 0.14, 0, 0.11, 0.08, 0.04, 0.14, 0.14, 0.08, 0.05),
    (0.07, 0.18, 0.1, 0.05, 0.18, 0.19, 0, 0, 0, 0.12, 0.03, 0.03, 0, 0.05, 0.09, 0.04, 0.14, 0.07, 0.03, 0.01),
    (0.05, 0.23, 0.16, 0.08, 0.23, 0.21, 0, 0, 0, 0, 0.04, 0.06, 0, 0, 0.03, 0.02, 0.17, 0.03, 0, 0),
    (0.07, 0.15, 0.17, 0.08, 0.07, 0.12, 0, 0, 0, 0.04, 0.24, 0.21, 0, 0, 0, 0, 0.13, 0, 0, 0),
    (0.07, 0.15, 0.17, 0.08, 0.07, 0.12, 0, 0, 0, 0.04, 0.24, 0.21, 0, 0, 0, 0, 0.13, 0, 0, 0),
    (0.14, 0.23, 0.17, 0.07, 0.21, 0.14, 0.17, 0, 0, 0, 0.05, 0.07, 0, 0, 0.02, 0.03, 0.03, 0, 0, 0),
    (0.17, 0.19, 0.15, 0.07, 0.05, 0.09, 0.11, 0, 0, 0, 0.15, 0.15, 0.05, 0, 0.02, 0.04, 0.06, 0, 0, 0),
    (0.17, 0.19, 0.15, 0.07, 0.05, 0.09, 0.11, 0, 0, 0, 0.15, 0.15, 0.05, 0, 0.02, 0.04, 0.06, 0, 0, 0),
    (0.15, 0.19, 0.13, 0.06, 0.09, 0.09, 0.14, 0, 0, 0, 0.09, 0.21, 0.06, 0, 0.02, 0.05, 0.04, 0, 0, 0),
    (0.31, 0.23, 0.09, 0.05, 0, 0, 0.36, 0.03, 0, 0, 0.05, 0.05, 0.03, 0.03, 0.08, 0.02, 0, 0, 0, 0),
)
WEAK_ACC = (0.0, 0.23, 0.56, 0.56, 0.23, 0.23, 0.56, 0.56, 0.37, 0.47, 0.47, 0.37, 0.38)
# Bonus by rating in the position (C / B / A), and for the registered position
BONUS = (
    (0, 3, 5, 8),
    (0, 2, 4, 8),
    (0, 2, 4, 9),
    (0, 2, 4, 9),
    (0, 3, 5, 9),
    (0, 3, 5, 8),
    (0, 3, 5, 8),
    (0, 3, 5, 8),
    (0, 3, 5, 8),
    (0, 2, 4, 10),
    (0, 2, 4, 10),
    (0, 3, 5, 9),
    (0, 3, 5, 8),
)
CURVE = (31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 56, 59, 62, 65,
    67, 70, 73, 75, 77, 79, 82, 83, 85, 87, 89, 90, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104,
    105, 106, 107, 108, 109, 110, 111, 112, 113)
_TERMS = tuple(tuple((i, w) for i, w in enumerate(row) if w) for row in WEIGHTS)


def overall(abil, pos_rating, reg_pos: int, weak_acc: int, pos: int | None = None) -> int:
    """`abil`: 25 values (40..99). `pos_rating`: 13 grades 0/1/2. `weak_acc`: stored value 0..3.
    `pos`: rating in another position instead of the registered one."""
    p = reg_pos if pos is None else pos
    if not 0 <= p <= 12:
        p = 12
    reach = (abil[20] + abil[24]) // 2
    hands = (abil[21] + abil[22] + abil[23]) // 3
    w = (reach - 25) * 0.5 + (hands - 25) * 0.48 if p == 0 else 0.0
    for i, weight in _TERMS[p]:
        w += (abil[i] - 25) * weight
    w += weak_acc * WEAK_ACC[p] + 0.5
    if pos is not None and pos != reg_pos:
        return max(40, int(w) + BONUS[p][pos_rating[p]])
    r = int(w) + BONUS[p][3]
    if p != 0:
        avg = max(40, int((reach + hands + sum(abil[:20])) / 22.0 + 0.5))
        r = int(r * 0.6 + CURVE[min(avg - 40, len(CURVE) - 1)] * 0.4 + 0.5)
    return max(40, r)


def fit(player, role: int) -> int:
    """Rating of a PlayerRecord in a formation role; -1 for a keeper outfield or an outfielder in goal."""
    if player is None or (player.reg_pos == 0) != (role == 0):
        return -1
    return overall(player.abil, player.pos_rating, player.reg_pos, player.weak_acc, role)


def shift_for(level, target: float, low: int = -59, high: int = 59) -> int:
    """Amount to add to every ability so that `level(amount)` (never decreasing) lands closest to `target`.

    One ability point is worth more than one overall point, so the amount has to be searched."""
    while low < high:
        mid = (low + high) // 2
        if level(mid) < target:
            low = mid + 1
        else:
            high = mid
    return min((low - 1, low, low + 1, low + 2, 0), key=lambda s: (abs(level(s) - target), abs(s)))
