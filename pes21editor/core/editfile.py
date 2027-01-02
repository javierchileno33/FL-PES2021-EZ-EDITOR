"""Football Life / PES 2021 Option File (`EDIT00000000`) decryptor, editor, and re-encryptor.

Uses pesXdecrypter's symmetric Mersenne Twister stream cipher (public domain).
Preserves the exact file headers, logo, description, and string table so re-encryption is 100% lossless.
"""

import os
import struct

import numpy as np

from .backup import write_atomic
from .pesdb import P_REC, FormationSlot

HEADER = 320
FILE_HEADER = 208
KEY_SIZE = 64

P_START = 0x7C
P_MAX = 30000
T_START = 0x8ED2FC
T_SIZE = 588
R_START = 0x9D4648
R_SIZE = 284
GP_START = 0xA09880
GP_SIZE = 628
GP_LINEUP_OFF = 0x1E4
# Captain / corner / free-kick / penalty takers: six bytes, each an index into the team's 40 squad ids
# (0xFF = nobody). Which byte is which role is not fully known, but all six must follow their player.
GP_ROLE_OFF = 0x20C
GP_ROLE_COUNT = 6
GP_NO_ROLE = 0xFF
# Players created inside the game get ids from here up; they are never in Player.bin.
CREATED_PLAYER_BASE = 0x80000000
GP_VARIANT_OFFS = (0x004, 0x025, 0x046)
# A game plan holds three presets, and each one three formations (kick-off, in possession, defending).
GP_PRESET_OFFS = (0x004, 0x0A4, 0x144)
# Leagues and their clubs: u32 list of team ids (0 / 0x3FFFF = empty).
L_START = 0xA08650
L_COUNT = 0x1230 // 4
MIN_CLUB_SQUAD = 16  # a league club with fewer players makes the save file invalid
MAX_SHIRT = 999


class _MT:
    def __init__(self, key_words: list[int]):
        mt = [0] * 624
        mt[0] = 19650218
        for i in range(1, 624):
            mt[i] = (1812433253 * (mt[i - 1] ^ (mt[i - 1] >> 30)) + i) & 0xFFFFFFFF
        i, j = 1, 0
        n = len(key_words)
        for _ in range(max(624, n)):
            mt[i] = ((mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525)) + key_words[j] + j) & 0xFFFFFFFF
            i += 1
            j += 1
            if i >= 624:
                mt[0] = mt[623]
                i = 1
            if j >= n:
                j = 0
        for _ in range(623):
            mt[i] = ((mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941)) - i) & 0xFFFFFFFF
            i += 1
            if i >= 624:
                mt[0] = mt[623]
                i = 1
        mt[0] = 0x80000000
        self.mt = np.array(mt, dtype=np.uint32)
        self.i = 624

    def _twist(self) -> None:
        m = self.mt
        up, low = np.uint32(0x80000000), np.uint32(0x7FFFFFFF)
        mag = np.uint32(0x9908B0DF)
        for a in range(0, 623, 227):
            b = min(a + 227, 623)
            y = (m[a:b] & up) | (m[a + 1:b + 1] & low)
            src = m[(np.arange(a, b) + 397) % 624]
            m[a:b] = src ^ (y >> 1) ^ np.where(y & 1, mag, np.uint32(0))
        y = (m[623] & up) | (m[0] & low)
        m[623] = m[396] ^ (y >> 1) ^ (mag if y & 1 else np.uint32(0))
        self.i = 0

    def words(self, n: int) -> np.ndarray:
        out = np.empty(n, dtype=np.uint32)
        pos = 0
        while pos < n:
            if self.i >= 624:
                self._twist()
            take = min(624 - self.i, n - pos)
            y = self.mt[self.i:self.i + take].copy()
            y ^= y >> np.uint32(11)
            y ^= (y << np.uint32(7)) & np.uint32(0x9D2C5680)
            y ^= (y << np.uint32(15)) & np.uint32(0xEFC60000)
            y ^= y >> np.uint32(18)
            out[pos:pos + take] = y
            pos += take
            self.i += take
        return out


def _rol(a, s):
    return (a << np.uint32(s)) | (a >> np.uint32(32 - s))


def _ror(a, s):
    return (a >> np.uint32(s)) | (a << np.uint32(32 - s))


def _l32(a: int, s: int) -> int:
    return ((a << s) | (a >> (32 - s))) & 0xFFFFFFFF


def _r32(a: int, s: int) -> int:
    return ((a >> s) | (a << (32 - s))) & 0xFFFFFFFF


def crypt_stream(key: bytes, data: bytes) -> bytes:
    n = len(data)
    nw = (n + 3) // 4
    mt = _MT(list(struct.unpack("<16I", key)))
    c = mt.words(4)
    r = mt.words(nw)
    full = np.concatenate([np.zeros(4, dtype=np.uint32), r])
    k = r.copy()
    k ^= _ror(full[3:3 + nw], 13)
    k ^= _ror(full[2:2 + nw], 6)
    k ^= _rol(full[1:1 + nw], 5)
    k ^= _ror(full[0:nw], 10)
    c0, c1, c2, c3 = (int(x) for x in c)
    rl = [int(x) for x in r[:4]]
    for i in range(min(4, nw)):
        k[i] = (rl[i] ^ c3 ^ c2 ^ c1 ^ c0) & 0xFFFFFFFF
        c0, c1, c2, c3 = _r32(c1, 15), _l32(c2, 11), _l32(c3, 7), _r32(rl[i], 13)
    ks = k.tobytes()[:n]
    return (np.frombuffer(bytes(data), dtype=np.uint8) ^ np.frombuffer(ks, dtype=np.uint8)).tobytes()


def _xor_rep(out: bytes, inp: bytes) -> bytes:
    buf = bytearray(out)
    for i, b in enumerate(inp):
        buf[i & 63] ^= b
    return bytes(buf)


def _rev_longs(k: bytes) -> bytes:
    return b"".join(k[i * 8:i * 8 + 8][::-1] for i in range(8))


def _xor_long(b: bytes, p: int) -> bytes:
    return b"".join(struct.pack("<Q", struct.unpack_from("<Q", b, i * 8)[0] ^ p) for i in range(8))


def _headers(raw: bytes, key: bytes) -> tuple[bytes, bytes]:
    hk = _xor_rep(raw[256:320], _rev_longs(key))
    eh = crypt_stream(hk, raw[:HEADER])
    eh = eh[:256] + raw[256:320]
    rk = _xor_rep(eh[:64], eh[64:320])
    fh = crypt_stream(_xor_long(rk, FILE_HEADER), raw[HEADER:HEADER + FILE_HEADER])
    return rk, fh


def key_fits(raw: bytes, key: bytes) -> bool:
    if len(raw) < HEADER + FILE_HEADER or len(key) != KEY_SIZE:
        return False
    _, fh = _headers(raw, key)
    ds, ls, dsc, sl = struct.unpack_from("<4I", fh, 64)
    return HEADER + FILE_HEADER + ds + ls + dsc + sl * 2 == len(raw)


def find_key(blob: bytes, raw: bytes) -> bytes | None:
    if len(blob) == KEY_SIZE:
        return blob if key_fits(raw, blob) else None
    tried = set()
    for off in [14080] + list(range(0, len(blob) - KEY_SIZE + 1, 8)):
        if off in tried or off + KEY_SIZE > len(blob):
            continue
        tried.add(off)
        k = blob[off:off + KEY_SIZE]
        if len(set(k)) < 24:
            continue
        if key_fits(raw, k):
            return k
    return None


def _cstr(b: bytes | bytearray) -> str:
    return bytes(b).split(b"\0", 1)[0].decode("utf-8", errors="replace").strip()


class EditFile:
    """Decrypted & editable EDIT00000000 container."""

    def __init__(self, path: str, key: bytes):
        self.path = path
        with open(path, "rb") as fh:
            raw = fh.read()
        real_key = find_key(key, raw)
        if real_key is None:
            raise ValueError("Key does not match this EDIT00000000 file")
        self.key = real_key
        self._raw_file = bytearray(raw)
        rk, fh_bytes = _headers(raw, real_key)
        ds, ls, dsc, sl = struct.unpack_from("<4I", fh_bytes, 64)
        self._rk = rk
        self._data_off = HEADER + FILE_HEADER + dsc + ls
        self._data_len = ds
        self.data = bytearray(crypt_stream(_xor_long(rk, 2), raw[self._data_off:self._data_off + ds]))

        if len(self.data) < R_START:
            raise ValueError("Unexpected EDIT00000000 layout")
        self._index()

    def _index(self) -> None:
        """Read players, teams, squads and game plans from `self.data`."""
        self.edited_player_count = struct.unpack_from("<H", self.data, 0x60)[0]
        self.team_count = struct.unpack_from("<H", self.data, 0x64)[0]

        # Players edited or created inside the game. An entry is also 312 bytes, but it is NOT a
        # Player.bin record: id at +0x00, name at +0x36, abilities in other bits, appearance at +0xF0.
        # Only the id is read here; player data is edited in Player.bin.
        self.player_slots: dict[int, int] = {}  # player_id -> slot index
        for i in range(min(self.edited_player_count, P_MAX)):
            pid = struct.unpack_from("<I", self.data, P_START + i * P_REC)[0]
            if pid:
                self.player_slots.setdefault(pid, i)

        self.team_slots: dict[int, int] = {}  # team_id -> slot index
        self.teams: dict[int, tuple[str, str]] = {}  # team_id -> (name, short_name)
        for i in range(self.team_count):
            off = T_START + i * T_SIZE
            tid = struct.unpack_from("<I", self.data, off)[0]
            name = _cstr(self.data[off + 104:off + 174])
            short = _cstr(self.data[off + 174:off + 178])
            self.team_slots[tid] = i
            self.teams[tid] = (name, short)

        self.squad_slots: dict[int, int] = {}
        self.squads: dict[int, list[tuple[int, int]]] = {}
        for i in range(self.team_count):
            off = R_START + i * R_SIZE
            if off + R_SIZE > len(self.data):
                break
            tid = struct.unpack_from("<I", self.data, off)[0]
            if tid not in self.teams:
                break
            ids = struct.unpack_from("<40I", self.data, off + 4)
            nums = struct.unpack_from("<40H", self.data, off + 164)
            self.squad_slots[tid] = i
            self.squads[tid] = [(pid, num) for pid, num in zip(ids, nums) if pid]

        # Game Plans: 3 formation variants + 40-byte lineup index permutation at +0x1E4
        self.gp_slots: dict[int, int] = {}
        self.gp_formations: dict[int, list[list[FormationSlot]]] = {}
        self.gp_lineup_order: dict[int, list[int]] = {}
        for i in range(self.team_count):
            off = GP_START + i * GP_SIZE
            if off + GP_SIZE > len(self.data):
                break
            tid = struct.unpack_from("<I", self.data, off)[0]
            if tid not in self.teams:
                continue
            self.gp_slots[tid] = i
            variants: list[list[FormationSlot]] = []
            for voff in GP_VARIANT_OFFS:
                roles = self.data[off + voff:off + voff + 11]
                coords = self.data[off + voff + 11:off + voff + 33]
                vslots = [
                    FormationSlot(place=k, role=roles[k], depth=coords[k * 2], width=coords[k * 2 + 1])
                    for k in range(11)
                ]
                variants.append(vslots)
            self.gp_formations[tid] = variants
            self.gp_lineup_order[tid] = list(self.data[off + GP_LINEUP_OFF:off + GP_LINEUP_OFF + 40])

    def ordered_squad(self, team_id: int) -> list[tuple[int, int]]:
        """Return [(player_id, shirt_num), ...] in actual Game Plan order (0..10 = Starting XI)."""
        raw_sq = self.squads.get(team_id)
        if not raw_sq:
            return []
        order = self.gp_lineup_order.get(team_id)
        if not order:
            return list(raw_sq)
        seen = set()
        out = []
        for idx in order:
            if 0 <= idx < len(raw_sq) and idx not in seen:
                out.append(raw_sq[idx])
                seen.add(idx)
        for idx, item in enumerate(raw_sq):
            if idx not in seen:
                out.append(item)
        return out

    def misplaced_player_slots(self, known_ids) -> list[int]:
        """Slots holding Player.bin records written by EZ EDITOR <= 0.1.15 / EZ MISC. EDITOR <= 0.1.35.

        Those versions copied the Player.bin record as it is, so its id sits at +0x08 and the game
        reads +0x00 (empty or a youth club id) as the player. `known_ids` holds the Player.bin ids.
        An entry whose +0x00 is a real or in-game created player is the game's own: never listed.
        """
        out = []
        for i in range(min(self.edited_player_count, P_MAX)):
            off = P_START + i * P_REC
            game_id, bin_id = struct.unpack_from("<I4xI", self.data, off)
            if game_id >= CREATED_PLAYER_BASE or (game_id and game_id in known_ids):
                continue
            if bin_id and bin_id in known_ids and _cstr(self.data[off + 0x44:off + 0x44 + 61]):
                out.append(i)
        return out

    def remove_misplaced_players(self, known_ids) -> int:
        """Drop the entries of `misplaced_player_slots`, closing the gaps. Returns how many."""
        bad = set(self.misplaced_player_slots(known_ids))
        if not bad:
            return 0
        count = min(self.edited_player_count, P_MAX)
        kept = b"".join(
            bytes(self.data[P_START + i * P_REC:P_START + (i + 1) * P_REC]) for i in range(count) if i not in bad
        )
        self.data[P_START:P_START + count * P_REC] = kept + b"\0" * (len(bad) * P_REC)
        self._recount_players(count - len(bad))
        return len(bad)

    def _recount_players(self, count: int) -> None:
        self.edited_player_count = count
        struct.pack_into("<H", self.data, 0x60, count)
        self.player_slots = {}
        for i in range(self.edited_player_count):
            pid = struct.unpack_from("<I", self.data, P_START + i * P_REC)[0]
            if pid:
                self.player_slots.setdefault(pid, i)

    def put_team_name(self, team_id: int, name: str, short_name: str) -> bool:
        slot = self.team_slots.get(team_id)
        if slot is None:
            return False
        off = T_START + slot * T_SIZE
        enc = name.encode("utf-8")[:69]
        self.data[off + 104:off + 174] = enc + b"\0" * (70 - len(enc))
        enc_s = short_name.upper().encode("utf-8")[:3]
        self.data[off + 174:off + 178] = enc_s + b"\0" * (4 - len(enc_s))
        self.teams[team_id] = (name, short_name)
        return True

    def _keep_eleven(self, team_id: int, squad: list[tuple[int, int]], fit) -> list[tuple[int, int]]:
        """Squad order that keeps every starter in his formation slot when other starters left.

        Removing a player moves everybody after him up one place, so the XI would end up with a bench
        keeper as striker. Only applies when the squad is the old order minus the players who left plus
        new ones at the end; any other order was chosen on purpose. `fit(player_id, role)` rates a player
        for a slot; each empty slot takes the best one who is not a starter.
        """
        old = [pid for pid, _ in self.ordered_squad(team_id)]
        new = {pid: (pid, num) for pid, num in squad}
        stay = [pid for pid in old if pid in new]
        gone = [i for i, pid in enumerate(old[:11]) if pid not in new]
        if not gone or len(new) != len(squad) or len(squad) < 11 or [p for p, _ in squad[:len(stay)]] != stay:
            return squad
        if len(stay) * 2 < len(old):
            return squad  # a whole new squad (another club imported over this one) brings its own XI
        eleven = [pid if pid in new else None for pid in old[:11]]
        rest = [pid for pid, _ in squad if pid not in eleven]
        slots = self.gp_formations[team_id][0]
        for i in gone:
            best = max(rest, key=lambda pid: fit(pid, slots[i].role))  # first one when equal
            rest.remove(best)
            eleven[i] = best
        return [new[pid] for pid in eleven + rest]

    def repair_roles(self) -> int:
        """Captain / takers that point to an empty squad place go to a starter. Returns teams changed."""
        changed = 0
        for tid, gp_slot in self.gp_slots.items():
            slot = self.squad_slots.get(tid)
            if slot is None:
                continue
            ids = struct.unpack_from("<40I", self.data, R_START + slot * R_SIZE + 4)
            size = sum(1 for pid in ids if pid)
            at = GP_START + gp_slot * GP_SIZE
            lineup = self.data[at + GP_LINEUP_OFF:at + GP_LINEUP_OFF + 40]
            bad = [at + GP_ROLE_OFF + k for k in range(GP_ROLE_COUNT)
                   if self.data[at + GP_ROLE_OFF + k] != GP_NO_ROLE
                   and (self.data[at + GP_ROLE_OFF + k] >= 40 or not ids[self.data[at + GP_ROLE_OFF + k]])]
            if bad and size:
                for off in bad:
                    self.data[off] = lineup[min(10, size - 1)]
                changed += 1
        return changed

    @staticmethod
    def _clean_squad(squad) -> list[tuple[int, int]]:
        """The squad without empty or repeated players, and with one shirt number each (first one keeps it)."""
        out: list[tuple[int, int]] = []
        seen: set[int] = set()
        taken = {num for _, num in squad if 0 < num <= MAX_SHIRT}
        used: set[int] = set()
        for pid, num in squad:
            if not pid or pid in seen:
                continue
            seen.add(pid)
            if num and (num in used or num > MAX_SHIRT):
                num = next(n for n in range(1, MAX_SHIRT + 1) if n not in taken)
                taken.add(num)
            used.add(num)
            out.append((pid, num))
        return out

    def release_elsewhere(self, team_id: int, player_ids, fit=None, keep=()) -> list[int]:
        """A player signed by a league club leaves the other league club that still lists him.

        National teams and the clubs in `keep` are not touched. Returns the clubs that changed.
        """
        clubs = set(self.league_clubs())
        if team_id not in clubs:
            return []
        signed = set(player_ids)
        changed = []
        for tid in sorted(clubs - {team_id} - set(keep)):
            squad = self.ordered_squad(tid)
            if any(pid in signed for pid, _ in squad):
                self.put_squad(tid, [x for x in squad if x[0] not in signed], fit)
                changed.append(tid)
        return changed

    def put_squad(self, team_id: int, squad: list[tuple[int, int]], fit=None) -> bool:
        slot = self.squad_slots.get(team_id)
        if slot is None:
            return False
        off = R_START + slot * R_SIZE
        squad = self._clean_squad(squad)
        if fit is not None and team_id in self.gp_formations:
            squad = self._keep_eleven(team_id, squad, fit)
        trimmed = squad[:40]
        ids = [pid for pid, _ in trimmed] + [0] * (40 - len(trimmed))
        nums = [num for _, num in trimmed] + [0] * (40 - len(trimmed))
        old_ids = struct.unpack_from("<40I", self.data, off + 4)
        struct.pack_into("<40I", self.data, off + 4, *ids)
        struct.pack_into("<40H", self.data, off + 164, *nums)
        self.squads[team_id] = list(trimmed)
        # Since `squad` is already in Game Plan Starting XI order, set lineup_order = 0..39
        gp_slot = self.gp_slots.get(team_id)
        if gp_slot is not None:
            self._move_roles(GP_START + gp_slot * GP_SIZE, old_ids, ids)
            gp_off = GP_START + gp_slot * GP_SIZE + GP_LINEUP_OFF
            identity = list(range(40))
            self.data[gp_off:gp_off + 40] = bytes(identity)
            self.gp_lineup_order[team_id] = identity
        return True

    def _move_roles(self, gp: int, old_ids, new_ids: list[int]) -> None:
        """Keep the captain and set-piece takers on the same players when the squad ids are reordered.

        If one left the squad, the player now in his place of the starting XI takes the role (the last
        starter when he was not a starter). Call before the lineup order is rewritten.
        """
        size = sum(1 for pid in new_ids if pid)
        lineup = list(self.data[gp + GP_LINEUP_OFF:gp + GP_LINEUP_OFF + 40])
        for k in range(GP_ROLE_COUNT):
            at = gp + GP_ROLE_OFF + k
            old = self.data[at]
            if old == GP_NO_ROLE:
                continue
            pid = old_ids[old] if old < 40 else 0
            if pid and pid in new_ids:
                new = new_ids.index(pid)
            elif size == 0:
                new = GP_NO_ROLE
            else:
                place = lineup.index(old) if old in lineup[:11] else 10
                new = min(place, size - 1)
            self.data[at] = new

    def put_gameplan_formation(self, team_id: int, variant: int, slots: list[FormationSlot]) -> bool:
        gp_slot = self.gp_slots.get(team_id)
        if gp_slot is None:
            return False
        v = variant % len(GP_VARIANT_OFFS)
        off = GP_START + gp_slot * GP_SIZE + GP_VARIANT_OFFS[v]
        roles = bytes(max(0, min(12, int(s.role))) for s in slots[:11])
        coords = bytearray()
        for s in slots[:11]:
            coords.append(max(2, min(48, int(s.depth))))
            coords.append(max(2, min(98, int(s.width))))
        self.data[off:off + 11] = roles
        self.data[off + 11:off + 33] = coords
        if team_id in self.gp_formations:
            self.gp_formations[team_id][v] = [
                FormationSlot(i, s.role, s.depth, s.width) for i, s in enumerate(slots[:11])
            ]
        return True

    def encrypt_bytes(self) -> bytes:
        enc_data = crypt_stream(_xor_long(self._rk, 2), bytes(self.data))
        out = bytearray(self._raw_file)
        out[self._data_off:self._data_off + self._data_len] = enc_data
        return bytes(out)

    def league_clubs(self) -> list[int]:
        """Team ids listed in the save's league table (a club listed twice appears twice)."""
        if len(self.data) < L_START + L_COUNT * 4:
            return []
        return [t for t in struct.unpack_from(f"<{L_COUNT}I", self.data, L_START) if t and t in self.teams]

    def problems(self, known_ids=None) -> dict[tuple, str]:
        """Everything that makes the save inconsistent: {key: message}, empty when it is sound.

        The same things the game and other editors rely on: no repeated ids, squads without gaps, one
        club per player, a full starting XI with one keeper place, and captain / takers in the squad.
        `known_ids` (Player.bin ids) also checks that every squad player exists.
        """
        out: dict[tuple, str] = {}
        name = lambda tid: self.teams.get(tid, ("", ""))[0] or str(tid)  # noqa: E731
        d = self.data
        seen: set[int] = set()
        for i in range(min(self.edited_player_count, P_MAX)):
            pid = struct.unpack_from("<I", d, P_START + i * P_REC)[0]
            if pid and pid in seen:
                out["player", pid] = f"edited player {pid} is stored twice"
            seen.add(pid)
        rosters: dict[int, tuple] = {}
        for tid, slot in self.squad_slots.items():
            off = R_START + slot * R_SIZE
            ids = struct.unpack_from("<40I", d, off + 4)
            nums = struct.unpack_from("<40H", d, off + 164)
            rosters[tid] = ids
            pids = [p for p in ids if p]
            shirts = [n for p, n in zip(ids, nums) if p and n]
            if any(ids[len(pids):]):
                out["gap", tid] = f"{name(tid)}: empty places in the middle of the squad"
            if len(set(pids)) != len(pids):
                out["repeat", tid] = f"{name(tid)}: the same player is twice in the squad"
            if len(set(shirts)) != len(shirts):
                out["shirts", tid] = f"{name(tid)}: two players share a shirt number"
            if any(n > MAX_SHIRT for n in shirts):
                out["shirt", tid] = f"{name(tid)}: shirt number over {MAX_SHIRT}"
            if known_ids is not None:
                for p in pids:
                    if p < CREATED_PLAYER_BASE and p not in known_ids and p not in self.player_slots:
                        out["unknown", p] = f"{name(tid)}: player {p} is not in the game's player list"
        clubs = self.league_clubs()
        owner: dict[int, int] = {}
        for tid in dict.fromkeys(clubs):
            if clubs.count(tid) > 1:
                out["league", tid] = f"{name(tid)} is in two leagues"
            pids = [p for p in rosters.get(tid, ()) if p]
            if len(pids) < MIN_CLUB_SQUAD:
                out["small", tid] = f"{name(tid)} has {len(pids)} players (a league club needs at least {MIN_CLUB_SQUAD})"
            for p in pids:
                if owner.setdefault(p, tid) != tid:
                    out["clubs", p] = f"player {p} is in two clubs: {name(owner[p])} and {name(tid)}"
        for tid, slot in self.gp_slots.items():
            ids = rosters.get(tid)
            size = sum(1 for p in ids if p) if ids else 0
            if not size:
                continue
            gp = GP_START + slot * GP_SIZE
            lineup = list(d[gp + GP_LINEUP_OFF:gp + GP_LINEUP_OFF + 40])
            if len(set(lineup[:size])) != size or any(i >= 40 or not ids[i] for i in lineup[:size]):
                out["lineup", tid] = f"{name(tid)}: the line-up points to empty squad places"
            for preset in GP_PRESET_OFFS:
                for voff in (0, 0x21, 0x42):
                    if d[gp + preset + voff:gp + preset + voff + 11].count(0) != 1:
                        out["keeper", tid] = f"{name(tid)}: a formation does not have exactly one goalkeeper place"
            for r in d[gp + GP_ROLE_OFF:gp + GP_ROLE_OFF + GP_ROLE_COUNT]:
                if r != GP_NO_ROLE and (r >= 40 or not ids[r]):
                    out["role", tid] = f"{name(tid)}: captain or a taker points to an empty squad place"
        return out

    def repair(self, known_ids, fit=None) -> int:
        """Fix what has only one right answer: bad player entries, gaps, repeated players and shirts,
        line-ups and roles pointing nowhere. Returns how many things were fixed."""
        fixed = self.remove_misplaced_players(known_ids)
        fixed += self._drop_repeated_players()
        teams = {key[1] for key in self.problems() if key[0] in ("gap", "repeat", "shirts", "shirt", "lineup")}
        for tid in sorted(teams):
            self.put_squad(tid, self.ordered_squad(tid), fit)
        return fixed + len(teams) + self.repair_roles()

    def _drop_repeated_players(self) -> int:
        """Keep only the first entry of each edited player."""
        seen: set[int] = set()
        kept = bytearray()
        count = min(self.edited_player_count, P_MAX)
        for i in range(count):
            rec = self.data[P_START + i * P_REC:P_START + (i + 1) * P_REC]
            pid = struct.unpack_from("<I", rec)[0]
            if pid and pid in seen:
                continue
            seen.add(pid)
            kept += rec
        dropped = count - len(kept) // P_REC
        if dropped:
            self.data[P_START:P_START + count * P_REC] = kept + b"\0" * (dropped * P_REC)
            self._recount_players(count - dropped)
        return dropped

    def save(self, dst_path: str | None = None) -> str:
        target = dst_path or self.path
        blob = self.encrypt_bytes()
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        write_atomic(target, blob)
        self._raw_file = bytearray(blob)
        return target


def decrypt_save_file(src_path: str, dst_path: str, key_blob: bytes) -> int:
    """Decrypt any FL 2027 / PES 2021 save file (EDIT00000000, SYSTEM00000000, ML, BAL) to a raw `.dec` payload."""
    with open(src_path, "rb") as fh:
        raw = fh.read()
    real_key = find_key(key_blob, raw)
    if real_key is None:
        raise ValueError("Key does not match this save file")
    rk, fh_bytes = _headers(raw, real_key)
    ds, ls, dsc, _ = struct.unpack_from("<4I", fh_bytes, 64)
    data_off = HEADER + FILE_HEADER + dsc + ls
    dec = crypt_stream(_xor_long(rk, 2), raw[data_off:data_off + ds])
    with open(dst_path, "wb") as fh:
        fh.write(dec)
    return len(dec)


def encrypt_save_file(dec_path: str, template_enc_path: str, dst_path: str, key_blob: bytes) -> int:
    """Re-encrypt a `.dec` payload back into a valid FL 2027 / PES 2021 save file using `template_enc_path` headers."""
    with open(template_enc_path, "rb") as fh:
        raw = fh.read()
    with open(dec_path, "rb") as fh:
        dec = fh.read()
    real_key = find_key(key_blob, raw)
    if real_key is None:
        raise ValueError("Key does not match template save file")
    rk, fh_bytes = _headers(raw, real_key)
    ds, ls, dsc, _ = struct.unpack_from("<4I", fh_bytes, 64)
    if len(dec) != ds:
        raise ValueError(f"Decrypted payload size ({len(dec)}) does not match template data size ({ds})")
    data_off = HEADER + FILE_HEADER + dsc + ls
    enc = crypt_stream(_xor_long(rk, 2), dec)
    out = bytearray(raw)
    out[data_off:data_off + ds] = enc
    with open(dst_path, "wb") as fh:
        fh.write(out)
    return len(out)
