"""Install FL Mod Studio's Sider modules (Matozanato, resources/sider_fl27 and sider_pack).

* A module an older EZ EDITOR put there is updated (backup first); `previous_modules.json` has their hashes.
* A file that is neither ours nor an old one of ours (FL Mod Studio's own install, a hand edit) is never
  touched: a module's .lua and .dll must be of the same version, and a career depends on fl26caps.
* sider.ini loads each module once and in FL Mod Studio's order (tools/lbpack.py ORDER): every one checks the
  bytes the ones before it leave, so an fl26 line out of place makes the module refuse the game.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from dataclasses import dataclass, field

from . import backup, chaincups

ENGINE = ("fl26caps.lua", "fl26regs2000.lua", "fl26hdr255.lua", "fl26slots465.lua")
ORDER = (
    "fl26gameguard", "fl26caps", "fl26match", "fl26appcap", "fl26regs600", "fl26slots250", "fl26slot7",
    "fl26guards", "fl26regfast", "fl26walk", "fl26compcache", "fl26joindll", "fl26hdr255", "fl26chain",
    "fl26comptab", "fl26slotnames", "fl26clubs", "fl26regen", "fl26editlist", "fl26edit", "fl26rank",
    "fl26deeprank", "fl26regions", "fl26reg128", "fl26regnames", "fl26catlist", "fl26squadlist",
    "fl26confgroups", "fl26swiss", "fl26augseason", "fl26lateguards", "fl26seasonend", "fl26contrank",
    "fl26cwc", "fl26cwctitle", "fl26wm",
)
# The engine's two modules under FL Mod Studio's names: same patch, so only one of each pair may load.
TWIN = {"fl26regs2000": "fl26regs600", "fl26slots465": "fl26slots250"}


@dataclass
class Installed:
    copied: list[str] = field(default_factory=list)      # new files
    updated: list[str] = field(default_factory=list)     # older files of ours, replaced
    kept: list[str] = field(default_factory=list)        # files of another version, left alone
    registered: list[str] = field(default_factory=list)  # lines added or switched on in sider.ini
    disabled: list[str] = field(default_factory=list)    # second line of a module, switched off
    reordered: bool = False

    def summary(self) -> str:
        out = [f"{len(self.copied)} files copied", f"{len(self.updated)} updated",
               f"{len(self.registered)} registered"]
        if self.disabled:
            out.append("loaded twice, second line switched off: " + ", ".join(self.disabled))
        if self.reordered:
            out.append("load order corrected")
        if self.kept:
            out.append("left alone (another version): " + ", ".join(self.kept))
        return "; ".join(out)


def _resources_dir() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, "pes21editor", "resources")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources")


def _check(sider_dir: str, src_dir: str) -> None:
    if os.path.isfile(os.path.join(sider_dir or "", "PES2021.exe")):
        raise ValueError("The FL26 modules patch FL_2027.exe and stop PES 2021 from starting; they are not installed on PES 2021.")
    if not sider_dir or not os.path.isdir(sider_dir):
        raise ValueError("Sider folder not configured or does not exist.")
    if not os.path.isdir(src_dir):
        raise FileNotFoundError(f"Bundled Sider modules not found: {src_dir}")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data if data[:2] == b"MZ" else data.replace(b"\r\n", b"\n")).hexdigest()


def _read(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def _copy(src_dir: str, names: list[str], mod_dir: str, backup_root: str | None, res: Installed) -> None:
    with open(os.path.join(_resources_dir(), "previous_modules.json"), encoding="utf-8") as fh:
        previous = json.load(fh)
    state: dict[str, str] = {}  # file -> new | same | old | other
    for name in names:
        dst = os.path.join(mod_dir, name)
        if not os.path.isfile(dst):
            state[name] = "new"
            continue
        data = _read(dst)
        if name == "fl26chain.lua":
            data = chaincups.without_block(data)
        digest = _digest(data)
        if digest == _digest(_read(os.path.join(src_dir, name))):
            state[name] = "same"
        else:
            state[name] = "old" if digest in previous.get(name, ()) else "other"

    def family(name: str) -> str:
        return "fl26join" if name.startswith("fl26join") else os.path.splitext(name)[0]

    foreign = {family(n) for n, s in state.items() if s == "other"}
    for name, st in state.items():
        if family(name) in foreign:  # never half a module of another version
            if st == "other":
                res.kept.append(name)
            continue
        src, dst = os.path.join(src_dir, name), os.path.join(mod_dir, name)
        if st == "new":
            shutil.copy2(src, dst)
            res.copied.append(name)
        elif st == "old":
            cups = chaincups.block_of(_read(dst)) if name == "fl26chain.lua" else None
            backup.make_backup(dst, backup_root)
            shutil.copy2(src, dst)
            if cups:
                chaincups.put_block(dst, cups)
            res.updated.append(name)


def _module_of(line: str) -> tuple[str | None, bool]:
    """(module name without .lua, active?) of a `lua.module` line directly in modules\\, else (None, False)."""
    t = line.strip()
    active = not t.startswith((";", "#"))
    t = t.lstrip(";# \t")
    if not t.lower().startswith("lua.module") or "=" not in t:
        return None, False
    name = t.split("=", 1)[1].strip().split(";")[0].strip().strip('"').strip().lower()
    if not name.endswith(".lua") or "\\" in name or "/" in name:
        return None, False
    return name[:-4], active


def _canon(name: str) -> str:
    return TWIN.get(name, name)


def arrange(lines: list[str], want: list[str], res: Installed) -> list[str]:
    """`lines` of sider.ini with every module of `want` active once, all of ours in load order."""
    lines = list(lines)
    rank = {m: i for i, m in enumerate(ORDER)}
    seen: set[str] = set()
    for i, ln in enumerate(lines):
        name, active = _module_of(ln)
        if active and name and _canon(name) in rank:
            if _canon(name) in seen:
                lines[i] = ";" + ln.lstrip()
                res.disabled.append(name + ".lua")
            seen.add(_canon(name))
    for name in want:
        canon = _canon(name)
        if canon in seen:
            continue
        seen.add(canon)
        res.registered.append(name + ".lua")
        off = next((i for i, ln in enumerate(lines) if _module_of(ln) == (name, False)), None)
        if off is not None:
            lines[off] = lines[off].lstrip().lstrip(";# \t")
            continue
        at = after = None
        for i, ln in enumerate(lines):
            other, active = _module_of(ln)
            if not active or _canon(other) not in rank:
                continue
            if rank[_canon(other)] < rank[canon]:
                at = i + 1
            elif after is None:
                after = i
        if at is None:
            at = after
        if at is None:
            at = next((i + 1 for i, ln in enumerate(lines)
                       if ln.strip().lower().startswith("luajit.ext.enabled")), None)
        if at is None:  # before Football Life's own modules
            at = next((i for i, ln in enumerate(lines) if _module_of(ln)[1]
                       or ln.strip().lower().startswith("lua.module")), len(lines))
        lines.insert(at, f'lua.module = "{name}.lua"')
    places = [i for i, ln in enumerate(lines) if _module_of(ln)[1] and _canon(_module_of(ln)[0]) in rank]
    now = [lines[i] for i in places]
    best = sorted(now, key=lambda ln: rank[_canon(_module_of(ln)[0])])
    if best != now:
        for i, ln in zip(places, best):
            lines[i] = ln
        res.reordered = True
    return lines


def _register(sider_dir: str, want: list[str], backup_root: str | None, res: Installed) -> None:
    ini = os.path.join(sider_dir, "sider.ini")
    if not os.path.isfile(ini):
        return
    with open(ini, encoding="utf-8", errors="surrogateescape", newline="") as fh:
        text = fh.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    old = text.split(nl)
    new = arrange(old, want, res)
    if new != old:
        backup.make_backup(ini, backup_root)
        backup.write_atomic(ini, nl.join(new).encode("utf-8", errors="surrogateescape"))


def _install(sider_dir: str, folder: str, pick, backup_root: str | None) -> Installed:
    src_dir = os.path.join(_resources_dir(), folder)
    _check(sider_dir, src_dir)
    mod_dir = os.path.join(sider_dir, "modules")
    os.makedirs(mod_dir, exist_ok=True)
    res = Installed()
    _copy(src_dir, [n for n in sorted(os.listdir(src_dir)) if pick(n)], mod_dir, backup_root, res)
    have = {n.lower() for n in os.listdir(mod_dir)}
    bundled = {os.path.splitext(n)[0] for n in os.listdir(src_dir) if n.endswith(".lua")}
    inverse = {v: k for k, v in TWIN.items()}
    want = [n for m in ORDER for n in (m, inverse.get(m)) if n in bundled and f"{n}.lua" in have]
    _register(sider_dir, want, backup_root, res)
    return res


def install_fl27_leagues_engine(sider_dir: str, backup_root: str | None = None) -> Installed:
    """The four capacity modules (clubs, regulations, competitions, slots)."""
    return _install(sider_dir, "sider_fl27", lambda n: n in ENGINE, backup_root)


def install_fl27_pack_modules(sider_dir: str, backup_root: str | None = None) -> Installed:
    """The rest of FL Mod Studio's modules, .lua and .dll."""
    return _install(sider_dir, "sider_pack", lambda n: n.endswith((".lua", ".dll")), backup_root)
