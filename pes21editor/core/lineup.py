"""Best starting XI of a squad for a given formation. Shared by EZ EDITOR and EZ MISC. EDITOR.

Every place of the formation has a position (GK, CB, LMF...). Each player gets a score per place: his
overall *in that position* (rating.fit), less a penalty when he is not at home there. The XI is the
combination with the highest total, so a place is never left with a poor player just because another
place was filled first. Checked on the 743 teams of FL 2027 with a line-up in EDIT00000000: 95% of the
starters it picks are the real ones (81% with the rule used until 0.1.21 / 0.1.41).
"""

from . import rating

NEVER = -1000  # a keeper outfield, an outfielder in goal or an unknown player
# Penalty by the grade the player has in the position: C (never plays there), B, A
GRADE_PENALTY = (30, 3, 0)


def score(player, role: int) -> int:
    """How good `player` (PlayerRecord or None) is for a place with that position."""
    value = rating.fit(player, role)
    if value < 0:
        return NEVER
    grade = 2 if player.reg_pos == role else player.pos_rating[role]
    return value - GRADE_PENALTY[max(0, min(2, grade))]


def _assign(cost: list[list[int]]) -> list[int]:
    """Column for each row with the lowest total cost (Hungarian method). Needs rows <= columns."""
    n, m = len(cost), len(cost[0])
    u, v, match, way = [0] * (n + 1), [0] * (m + 1), [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        match[0], j0 = i, 0
        low, used = [10 ** 9] * (m + 1), [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = match[j0], 10 ** 9, 0
            for j in range(1, m + 1):
                if used[j]:
                    continue
                c = cost[i0 - 1][j - 1] - u[i0] - v[j]
                if c < low[j]:
                    low[j], way[j] = c, j0
                if low[j] < delta:
                    delta, j1 = low[j], j
            for j in range(m + 1):
                if used[j]:
                    u[match[j]] += delta
                    v[j] -= delta
                else:
                    low[j] -= delta
            j0 = j1
            if not match[j0]:
                break
        while j0:
            match[j0] = match[way[j0]]
            j0 = way[j0]
    out = [0] * n
    for j in range(1, m + 1):
        if match[j]:
            out[match[j] - 1] = j - 1
    return out


def best_eleven(players: list, slots: list) -> list[int]:
    """Index in `players` of the starter for each slot (`role`, `width` 0 left .. 100 right).

    With equal scores the player already in that place keeps it (so running it twice changes nothing),
    and a left-footed one goes to the left of two places with the same position (two CB, two DMF).
    """
    if not slots or len(players) < len(slots):
        return list(range(len(players)))
    cost = []
    for i, s in enumerate(slots):
        twin = any(o is not s and o.role == s.role for o in slots)
        row = []
        for j, p in enumerate(players):
            value = score(p, s.role) * 100
            if twin and p is not None and s.width != 50 and (p.foot == 1) == (s.width < 50):
                value += 2
            row.append(-value - (j == i))
        cost.append(row)
    return _assign(cost)
