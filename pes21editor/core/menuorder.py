"""Position of a league in FL 2027's Kick Off / Edit team league list (MEGA only, doc 18 section 10).

The list is NOT ordered by Competition.bin rows or regulation ids.  FL_2027.exe sorts the headings by
`0x140ead990(slot)`: the slot's place in a fixed list of 89 slots (`0x1427d5920`), and 89 (= "at the very
end", after Classic Teams) for a slot that is not on it.  FL26 Mod Studio's `fl26comptab.lua` can rewrite
that list but only when `fl26world.txt` exists (world mode).  This module writes a small Sider module,
`flmenuorder.lua`, that does the same rewrite from our own `{regulation id = placed right after regulation id}`
pairs, without a world file.

Same shape as `leagueflags.py`: the Lua file is rewritten on every save, registered in sider.ini (after the
fl26 modules so the slot table it reads is already the extended one), backed up first; with no pairs the
module is left as an empty list (does nothing).  Undo = pick "Default position" or restore the backup.
"""

from __future__ import annotations

import os
import re

from . import backup
from .leagueflags import league_reg_id

MODULE_NAME = "flmenuorder.lua"
_LINE_RE = re.compile(r"^\s*\{\s*(\d+)\s*,\s*(\d+)\s*\},\s*--\s*comp=(\d+)\s+after=(\d+)")


def module_path(sider_dir: str) -> str:
    return os.path.join(sider_dir, "modules", MODULE_NAME)


def load(db, sider_dir: str) -> dict[int, int]:
    """Read the saved pairs back into `db.menu_order` ({comp_id: placed-after comp_id})."""
    found: dict[int, int] = {}
    path = module_path(sider_dir) if sider_dir else ""
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = _LINE_RE.match(line)
                if m:
                    found[int(m.group(3))] = int(m.group(4))
    db.menu_order = {c: a for c, a in found.items() if c in db.competitions and a in db.competitions}
    return found


def plan(db) -> list[tuple[int, int, int, int, str]]:
    """[(reg_id, after_reg_id, comp_id, after_comp_id, league name)] in the order they were chosen."""
    out = []
    for cid, after in getattr(db, "menu_order", {}).items():
        comp, ac = db.competitions.get(cid), db.competitions.get(after)
        rid, arid = league_reg_id(db, cid), league_reg_id(db, after)
        if comp is None or ac is None or rid is None or arid is None or rid == arid:
            continue
        out.append((rid, arid, cid, after, comp.name_en or comp.name))
    return out


def _clean(s: str) -> str:
    return re.sub(r"[\r\n\]\[]", " ", s or "")[:60]


def render_lua(entries) -> str:
    rows = [f"  {{ {r}, {a} }}, -- comp={c} after={ac} {_clean(n)}" for r, a, c, ac, n in entries]
    return _LUA_TEMPLATE.replace("--@ENTRIES@", "\n".join(rows))


def _ensure_ini(sider_dir: str, backup_root: str | None) -> bool:
    ini = os.path.join(sider_dir, "sider.ini")
    if not os.path.isfile(ini):
        return False
    with open(ini, encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    active = [ln.strip().lower() for ln in lines if not ln.strip().startswith(";")]
    has_mod = any(MODULE_NAME in s and s.startswith("lua.module") for s in active)
    has_ffi = any(re.match(r"luajit\.ext\.enabled\s*=\s*1", s) for s in active)
    has_lua = any(re.match(r"lua\.enabled\s*=\s*1", s) for s in active)
    if has_mod and has_ffi and has_lua:
        return False
    backup.make_backup(ini, backup_root)
    new = [ln for ln in lines if MODULE_NAME not in ln.lower()]
    if not has_lua:
        new.append("\tlua.enabled = 1\n")
    if not has_ffi:
        idx = next((i for i, ln in enumerate(new) if ln.strip().lower().startswith("lua.enabled")), None)
        line = "\tluajit.ext.enabled = 1\n"
        new.insert(idx + 1, line) if idx is not None else new.append(line)
    idx = None
    for i, ln in enumerate(new):
        s = ln.strip().lower()
        if s.startswith("lua.module") and ("fl26" in s or "flflags" in s):
            idx = i
    if idx is None:
        idx = next((i for i, ln in enumerate(new) if ln.strip().lower().startswith("luajit.ext.enabled")), None)
    line = f'\tlua.module = "{MODULE_NAME}"\n'
    if idx is None:
        new.append(line)
    else:
        new.insert(idx + 1, line)
    with open(ini, "w", encoding="utf-8") as fh:
        fh.writelines(new)
    return True


def install(db, sider_dir: str, backup_root: str | None = None) -> str | None:
    """Write `modules/flmenuorder.lua` for the current choices and register it in sider.ini.

    Does nothing (None) when there are no choices and the module is not installed.
    """
    if not sider_dir or not os.path.isdir(sider_dir):
        return None
    entries = plan(db)
    path = module_path(sider_dir)
    # Written even with no choices: the module then only logs the game's real league order
    # (``flmenuorder: ORDER ...`` in sider.log), which the editor reads to list leagues like the game.
    text = render_lua(entries)
    old = None
    if os.path.isfile(path):
        with open(path, encoding="utf-8", errors="replace") as fh:
            old = fh.read()
    if old != text:
        if old is not None:
            backup.make_backup(path, backup_root)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    _ensure_ini(sider_dir, backup_root)
    return path


_LUA_TEMPLATE = r'''--[[
flmenuorder -- position of NEW leagues in FL 2027's Kick Off / Edit team league list.

Written by FL/PES 2021 MEGA EDITOR (core/menuorder.py). Do not edit by hand: the editor rewrites this
file on every save; choose the position in the editor (league panel, "Menu position").

The list sorts its headings with 0x140ead990(slot): the slot's place in a fixed list of 89 slots
(0x1427d5920), and 89 (the very end) for a slot not on it. This module rebuilds that list in memory with
each league below put right after the league named, and points the function at the new list -- the same
rewrite fl26comptab.lua does for a world file (Matozanato's FootballLife-new-leagues, MIT License), without
needing fl26world.txt. Runtime only; delete this file (or empty the list) to go back to the game's order.

Needs sider.ini: lua.enabled = 1 and luajit.ext.enabled = 1. Load it AFTER the fl26 modules.
--]]

local m = {}

-- { regulation id of the league to move, regulation id of the league it goes right after }
local MOVES = {
--@ENTRIES@
}

local LEA_BY_ID = 0x1414fdbda           -- lea r12,[table]   (4c 8d 25 disp32), lookup by id
local COUNT_GETTER = 0x1414fe1e0        -- mov eax, <rows>   (b8 imm32)
local DEFAULT_BASE, DEFAULT_ROWS = 0x1434fdf00, 165
local STRIDE, OFF_ID, OFF_SLOT = 0x108, 0x00, 0x04
local ORDER_FN, ORDER_TBL, ORDER_N, ORDER_UNLISTED = 0x140ead990, 0x1427d5920, 89, 0x1427d5754
local ORDER_FN_BYTES = "33c0488d15877f92010f1f8000000000390a7410ffc04883c20483f85972f1b859000000c3"
local ORDER_SITES = { { ORDER_FN, ORDER_FN_BYTES }, { ORDER_UNLISTED, "59000000" },
                      { 0x140c9359e, "3b05b021b401" } }   -- cmp eax,[0x1427d5754]

local function u32le(v)
  return string.char(v % 256, math.floor(v / 256) % 256, math.floor(v / 65536) % 256, math.floor(v / 16777216) % 256)
end
local function rd32(s, i)
  local a, b, c, d = s:byte(i, i + 3)
  return a + b * 256 + c * 65536 + d * 16777216
end
local function bin2hex(s) return (s:gsub(".", function(c) return string.format("%02x", c:byte()) end)) end

local function table_base()
  local s = memory.read(LEA_BY_ID, 7)
  local base, rows = DEFAULT_BASE, DEFAULT_ROWS
  if s and #s == 7 and bin2hex(s:sub(1, 3)) == "4c8d25" then
    local d = rd32(s, 4)
    if d >= 0x80000000 then d = d - 0x100000000 end
    base = LEA_BY_ID + 7 + d
  end
  local c = memory.read(COUNT_GETTER, 5)
  if c and #c == 5 and c:byte(1) == 0xb8 then
    local n = rd32(c, 2)
    if n > 0 and n <= 4096 then rows = n end
  end
  return base, rows
end

local function dump(list, ids_by_slot)
  -- the editor reads this line from sider.log to show leagues in the game's own order
  local ids = {}
  for _, sl in ipairs(list) do
    local g = ids_by_slot[sl]
    if g then for _, id in ipairs(g) do ids[#ids + 1] = tostring(id) end end
  end
  log("flmenuorder: ORDER " .. table.concat(ids, ","))
end

function m.init(ctx)
  -- Sider's Lua sandbox has no next() or pcall(): only pairs/ipairs/string/math/table
  for _, s in ipairs(ORDER_SITES) do
    local got = bin2hex(memory.read(s[1], #s[2] / 2))
    if got ~= s[2] then
      log(string.format("flmenuorder: bytes at 0x%x are %s, expected %s -- league order left as it is", s[1], got, s[2]))
      return
    end
  end
  local base, rows = table_base()
  local slot_of, ids_by_slot = {}, {}
  for i = 0, rows - 1 do
    local r = memory.read(base + i * STRIDE, 8)
    if r and #r == 8 then
      local id = rd32(r, OFF_ID + 1)
      if slot_of[id] == nil then
        local sl = rd32(r, OFF_SLOT + 1)
        slot_of[id] = sl
        if ids_by_slot[sl] == nil then ids_by_slot[sl] = {} end
        local g = ids_by_slot[sl]
        g[#g + 1] = id
      end
    end
  end
  local orig = {}
  for i = 0, ORDER_N - 1 do orig[#orig + 1] = rd32(memory.read(ORDER_TBL + 4 * i, 4), 1) end
  if #MOVES == 0 then dump(orig, ids_by_slot); log("flmenuorder: no league positions chosen"); return end
  if ffi == nil then dump(orig, ids_by_slot); log("flmenuorder: global ffi is nil -- set luajit.ext.enabled = 1 in sider.ini"); return end
  ffi.cdef([[ void* flmenuorder_VirtualAlloc(void*, size_t, uint32_t, uint32_t) asm("VirtualAlloc"); ]])
  -- the pairs as slots: slot_after[slot] = slot it follows
  local slot_after, order = {}, {}
  for _, mv in ipairs(MOVES) do
    local sl, an = slot_of[mv[1]], slot_of[mv[2]]
    if not sl or not an or sl == 123 or an == 123 then
      log(string.format("flmenuorder: regulation %d or %d has no slot -- skipped", mv[1], mv[2]))
    elseif sl == an then
      log(string.format("flmenuorder: regulations %d and %d share slot %d -- already together", mv[1], mv[2], sl))
    elseif slot_after[sl] == nil then
      slot_after[sl] = an
      order[#order + 1] = sl
      log(string.format("flmenuorder: regulation %d (slot %d) goes after regulation %d (slot %d)", mv[1], sl, mv[2], an))
    end
  end
  if #order == 0 then dump(orig, ids_by_slot); log("flmenuorder: nothing to place"); return end
  -- the shipped 89 slots, without the ones we move
  local list = {}
  for i = 0, ORDER_N - 1 do
    local sl = rd32(memory.read(ORDER_TBL + 4 * i, 4), 1)
    if not slot_after[sl] then list[#list + 1] = sl end
  end
  local function follows(s, a)          -- s was put after a, directly or through leagues we moved
    for _ = 1, 64 do
      s = slot_after[s]
      if s == nil then return false end
      if s == a then return true end
    end
    return false
  end
  local pending = {}
  for _, sl in ipairs(order) do pending[#pending + 1] = sl end
  local placed = 0
  repeat
    local progress, rest = false, {}
    for _, sl in ipairs(pending) do
      local a, at = slot_after[sl], nil
      for i, v in ipairs(list) do if v == a then at = i; break end end
      if at then
        while list[at + 1] and follows(list[at + 1], a) do at = at + 1 end
        for j = #list, at + 1, -1 do list[j + 1] = list[j] end
        list[at + 1] = sl
        placed, progress = placed + 1, true
      else
        rest[#rest + 1] = sl
      end
    end
    pending = rest
  until not progress or #pending == 0
  local late = {}
  for _, sl in ipairs(pending) do list[#list + 1] = sl; late[#late + 1] = tostring(sl) end
  local n = #list
  dump(list, ids_by_slot)
  local buf = ffi.C.flmenuorder_VirtualAlloc(nil, 4 * n, 0x3000, 0x04)
  if buf == nil then log("flmenuorder: VirtualAlloc failed -- league order left as it is"); return end
  local t = ffi.cast("uint32_t*", buf)
  for i, v in ipairs(list) do t[i - 1] = v end
  local addr = tonumber(ffi.cast("uint64_t", buf))
  local lo, hi = addr % 0x100000000, math.floor(addr / 0x100000000)
  local code = "\72\186" .. u32le(lo) .. u32le(hi) .. "\49\192" .. "\57\10" .. "\116\18" .. "\255\192"
            .. "\72\131\194\4" .. "\61" .. u32le(n) .. "\114\239" .. "\184" .. u32le(n) .. "\195"
  if #code ~= 35 then log("flmenuorder: stub size " .. #code .. ", expected 35 -- league order left as it is"); return end
  memory.write(ORDER_UNLISTED, u32le(n))
  memory.write(ORDER_FN, code)
  log(string.format("flmenuorder: league list -- %d slots, %d placed%s", n, placed,
                    #late > 0 and (", " .. table.concat(late, ",") .. " at the end (anchor not in the list)") or ""))
end

return m
'''


_ORDER_RE = re.compile(r"flmenuorder:\s*ORDER\s+([0-9,]+)")


def find_logs(game_dir: str, sider_dir: str) -> list[str]:
    cands = []
    for d in (sider_dir, os.path.dirname(sider_dir.rstrip("\\/")) if sider_dir else "", game_dir):
        if d:
            p = os.path.join(d, "sider.log")
            if os.path.isfile(p) and p not in cands:
                cands.append(p)
    return cands


def load_game_order(db, game_dir: str, sider_dir: str) -> bool:
    """Read the last ``flmenuorder: ORDER`` line of sider.log into ``db.game_order``
    ({comp_id: position}).  Needs one run of the game with the fl26 pack + flmenuorder.lua."""
    best = None
    for p in find_logs(game_dir, sider_dir):
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    m = _ORDER_RE.search(line)
                    if m:
                        best = (os.path.getmtime(p), m.group(1)) if best is None or os.path.getmtime(p) >= best[0] else best
        except OSError:
            continue
    db.game_order = {}
    if not best:
        return False
    by_reg: dict[int, list[int]] = {}
    for cid, comp in db.competitions.items():
        rid = league_reg_id(db, cid)
        if rid is not None:
            by_reg.setdefault(rid, []).append(cid)
    seq: list[int] = []
    for tok in best[1].split(","):
        if tok.isdigit():
            for cid in by_reg.get(int(tok), []):
                if cid not in seq:
                    seq.append(cid)
    db.game_order = {cid: i for i, cid in enumerate(seq)}
    return bool(seq)
