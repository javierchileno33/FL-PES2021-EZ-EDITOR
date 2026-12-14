"""Number of substitutions per team in a match (Tools > Match rules), for Football Life and PES 2021.

The number of changes a team may make is NOT in the pesdb tables: the game fills it into its match-info
struct when a match starts, and Sider exposes it to Lua through the ``set_match_settings`` event
(``options.substitutions`` = changes in normal time, ``options.substitutions_in_extra_time``; Sider docs,
``scripting.html``).  The official Sider 7 example ``matchset.lua`` sets ``options.substitutions = 5`` for
every non-exhibition match; Football Life's own copy sets it to ``nil`` (= game choice), so FL keeps 3.

This module writes a small Sider module, ``ezsubs.lua``, that raises the number of changes to N (default 5)
in every match (optionally leaving exhibition matches alone).  It only ever *raises*: a mode that already
allows more keeps its number.

Sider gotcha: Sider calls ``set_match_settings`` module by module, in sider.ini order, and **stops at the
first module that returns a table**.  FL's ``matchset.lua`` always returns one, so a module listed after it
never runs.  ``ezsubs.lua`` is therefore registered right *before* ``matchset.lua`` (or at the end of the
module list when there is no matchset).  It returns ``nil`` when it changes nothing, so matchset still runs
then; when it changes the number, matchset is skipped for that match (FL's copy changes nothing anyway).

Undo = ``uninstall`` (removes the sider.ini line; backups first) or restore the backup.
"""

from __future__ import annotations

import os
import re

from . import backup

MODULE_NAME = "ezsubs.lua"
DEFAULT_SUBS = 5
MAX_SUBS = 11  # Sider only accepts 0..11 as a sane value
_CFG_RE = re.compile(r"^local\s+(SUBS|EXHIBITION)\s*=\s*(\w+)", re.M)


def module_path(sider_dir: str) -> str:
    return os.path.join(sider_dir, "modules", MODULE_NAME)


def render_lua(subs: int = DEFAULT_SUBS, exhibition: bool = True) -> str:
    subs = max(1, min(MAX_SUBS, int(subs)))
    return (_LUA_TEMPLATE
            .replace("@SUBS@", str(subs))
            .replace("@EXHIBITION@", "true" if exhibition else "false"))


def _ini_path(sider_dir: str) -> str:
    return os.path.join(sider_dir, "sider.ini")


def _is_mod_line(line: str, name: str) -> bool:
    s = line.strip().lower()
    return s.startswith("lua.module") and name.lower() in s


def is_registered(sider_dir: str) -> bool:
    ini = _ini_path(sider_dir)
    if not os.path.isfile(ini):
        return False
    with open(ini, encoding="utf-8", errors="replace") as fh:
        return any(_is_mod_line(ln, MODULE_NAME) for ln in fh)


def status(sider_dir: str) -> tuple[int, bool] | None:
    """(subs, exhibition) of the installed module, or None when it is not installed and registered."""
    if not sider_dir or not is_registered(sider_dir):
        return None
    path = module_path(sider_dir)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as fh:
        cfg = dict(_CFG_RE.findall(fh.read()))
    try:
        return int(cfg.get("SUBS", DEFAULT_SUBS)), cfg.get("EXHIBITION", "true") == "true"
    except ValueError:
        return DEFAULT_SUBS, True


def _register(sider_dir: str, backup_root: str | None) -> bool:
    """Put `lua.module = "ezsubs.lua"` right before matchset.lua (see module doc). True if sider.ini changed."""
    ini = _ini_path(sider_dir)
    if not os.path.isfile(ini):
        raise FileNotFoundError(f"sider.ini not found in {sider_dir}")
    with open(ini, encoding="utf-8", errors="replace", newline="") as fh:
        lines = fh.readlines()
    eol = "\r\n" if any(ln.endswith("\r\n") for ln in lines) else "\n"
    active = [ln for ln in lines if not ln.strip().startswith(";")]
    mods = [ln for ln in active if ln.strip().lower().startswith("lua.module")]
    has_lua = any(re.match(r"lua\.enabled\s*=\s*1", ln.strip().lower()) for ln in active)
    # Already in place: registered, and (if matchset is there) before it.
    names = [m.strip().lower() for m in mods]
    pos_ez = next((i for i, n in enumerate(names) if MODULE_NAME in n), None)
    pos_ms = next((i for i, n in enumerate(names) if "matchset.lua" in n), None)
    if has_lua and pos_ez is not None and (pos_ms is None or pos_ez < pos_ms):
        return False

    backup.make_backup(ini, backup_root)
    new = [ln for ln in lines if not _is_mod_line(ln, MODULE_NAME)]
    if not has_lua:
        new.append("\tlua.enabled = 1" + eol)
    line = f'\tlua.module = "{MODULE_NAME}"' + eol
    idx = next((i for i, ln in enumerate(new)
                if not ln.strip().startswith(";") and _is_mod_line(ln, "matchset.lua")), None)
    if idx is None:  # no matchset: after the last active module line, else at the end
        last = None
        for i, ln in enumerate(new):
            if not ln.strip().startswith(";") and ln.strip().lower().startswith("lua.module"):
                last = i
        idx = len(new) if last is None else last + 1
    if idx == len(new) and new and not new[-1].endswith("\n"):
        new[-1] += eol
    new.insert(idx, line)
    with open(ini, "w", encoding="utf-8", newline="") as fh:
        fh.writelines(new)
    return True


def install(sider_dir: str, subs: int = DEFAULT_SUBS, exhibition: bool = True,
            backup_root: str | None = None) -> str:
    """Write `modules/ezsubs.lua` and register it in sider.ini (backups first). Returns the module path."""
    if not sider_dir or not os.path.isdir(sider_dir):
        raise FileNotFoundError("Sider folder not configured")
    path = module_path(sider_dir)
    text = render_lua(subs, exhibition)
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
    _register(sider_dir, backup_root)
    return path


def uninstall(sider_dir: str, backup_root: str | None = None) -> bool:
    """Remove the sider.ini line (backup first); the .lua file is left (inert). True if something changed."""
    ini = _ini_path(sider_dir)
    if not os.path.isfile(ini):
        return False
    with open(ini, encoding="utf-8", errors="replace", newline="") as fh:
        lines = fh.readlines()
    new = [ln for ln in lines if not _is_mod_line(ln, MODULE_NAME)]
    if len(new) == len(lines):
        return False
    backup.make_backup(ini, backup_root)
    with open(ini, "w", encoding="utf-8", newline="") as fh:
        fh.writelines(new)
    return True


# Sider sandbox: no next()/pcall(); only pairs, ipairs, string, math, table, tonumber, log... (doc 02).
_LUA_TEMPLATE = r'''--[[
ezsubs -- number of substitutions per team (written by EZ EDITOR, Tools > Match rules).

Raises the number of changes each team may make to SUBS in every match (exhibition / Kick Off
too when EXHIBITION is true). Never lowers it: a mode that already allows more keeps its number.
Must be listed in sider.ini BEFORE matchset.lua: Sider stops at the first module that returns
the options table.
Each match logs a line "ezsubs: tournament ... subs a -> b, extra time c" in sider.log.
]]

local SUBS = @SUBS@
local EXHIBITION = @EXHIBITION@

local m = {}

function m.set_match_settings(ctx, options)
    local exhibition = (ctx.tournament_id == 65535)
    local cur = tonumber(options.substitutions) or 0
    local et = tonumber(options.substitutions_in_extra_time) or -1
    if exhibition and not EXHIBITION then
        log(string.format("ezsubs: tournament %s (exhibition, left alone) subs %d, extra time %d",
            tostring(ctx.tournament_id), cur, et))
        return nil
    end
    if cur >= SUBS then
        log(string.format("ezsubs: tournament %s subs %d (already >= %d), extra time %d",
            tostring(ctx.tournament_id), cur, SUBS, et))
        return nil
    end
    options.substitutions = SUBS
    log(string.format("ezsubs: tournament %s subs %d -> %d, extra time %d",
        tostring(ctx.tournament_id), cur, SUBS, et))
    return options
end

function m.init(ctx)
    ctx.register("set_match_settings", m.set_match_settings)
    log(string.format("ezsubs: %d substitutions per team%s", SUBS, EXHIBITION and "" or " (not in exhibition)"))
end

return m
'''
