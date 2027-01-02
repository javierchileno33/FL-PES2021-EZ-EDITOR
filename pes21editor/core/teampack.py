"""Portable ``.fl27pack``: one club with everything the game needs to show it identically elsewhere.

A pack is a zip.  ``manifest.json`` lists the clubs; each club lives in ``teams/<n>/``:

* ``team.json``            the ``.fl27team`` payload (name, stadium, formation, squad records, shirt numbers)
* ``crest/*.png``          every ``e_<tid>_*.png`` crest (livecpk copy, else the game's)
* ``kits/uniform/<kind>.bin``       the club's UniformParameter.bin definitions (1st/2nd/GK..., realUni)
* ``kits/texture/<name>.ftex``      the kit textures those definitions name
* ``kits/sider/<slot>/<file>``      Kitserver folder (``content/kits/<folder>/p1`` ...) when map.txt has one
* ``faces/<i>/<rel path>``          ``face/real/<player id>/`` of squad member ``i`` (face.fpk, tattoos, ...)
* ``faces/<i>/appearance.bin``      his 60-byte PlayerAppearance.bin record
* ``faces/<i>/miniface.dds``       his 128x128 DXT5 miniface ``common/render/symbol/player/<id>.dds``
                                   (path inferred from the regen pack, doc 19; same as Misc. Editor)

Players are matched **by name**, never by id: one the club already has keeps his id, the others come in
as new players (``team_io._replace_squad``). Faces are copied to the id each one ends up with.

Import journals every file it overwrites under ``BACKUP_DIR/<game>/pack-<stamp>/`` so it can be
undone (:func:`undo_last_import`).  Database tables (Team/Player/PlayerAssignment) are edited in
memory like any other edit and only reach the disk on File > Save, so closing without saving
also undoes them.  EDIT00000000 is never touched here.

Not verified yet in game: that a copied ``face.fpk`` still shows when its player id differs from
the one it was exported from (doc 15 says the lookup is by folder name only).
"""

from __future__ import annotations

import datetime
import json
import os
import shutil
import struct
import zipfile

from . import appearance, ftex, kitreg, team_io, uniparam
from .pesdb import wesys_pack, wesys_unpack

FORMAT = "fl27pack"
VERSION = 1
FLAG_DIR = "common/render/symbol/flag/"
TEX_DIR = "Asset/model/character/uniform/texture/#windx11/"
JOURNAL = "journal.json"
MINI_DIR = "common/render/symbol/player/"


# ------------------------------------------------------------------------------ export
def _crest_files(session, tid: int) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    gf = session.game_files
    prefix = f"e_{tid:06d}_"
    for inner in sorted(gf.names(FLAG_DIR)):
        fn = inner.rsplit("/", 1)[-1]
        if fn.startswith(prefix) and fn.lower().endswith(".png"):
            data = gf.read(inner)
            if data:
                out[fn] = data
    if not out:
        raw = gf.read_crest(tid)
        if raw:
            out[f"e_{tid:06d}_r_l.png"] = raw
    return out


def _kit_parts(session, tid: int):
    """-> (uniform blobs {kind: bytes}, textures {name: bytes}, sider {slot/file: bytes})."""
    try:
        up = kitreg.load_uniparam(session)
        blobs = dict(up.team_entries(tid))
    except (FileNotFoundError, ValueError):
        blobs = {}
    textures: dict[str, bytes] = {}
    for blob in blobs.values():
        if len(blob) < uniparam.REALUNI_SIZE:
            continue
        for k in range(5):
            raw = blob[uniparam.NAMES_AT + 16 * k:uniparam.NAMES_AT + 16 * (k + 1)]
            name = raw.split(b"\0", 1)[0].decode("ascii", "ignore").strip()
            if name and name not in textures:
                data = session.game_files.read(f"{TEX_DIR}{name}.ftex")
                if data:
                    textures[name] = data
    sider: dict[str, bytes] = {}
    try:
        session.kits.refresh_sider_map()
    except Exception:  # noqa: BLE001
        pass
    folder = getattr(session.kits, "sider_map", {}).get(tid)
    if folder and os.path.isdir(folder):
        for dirpath, _d, files in os.walk(folder):
            for fn in files:
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, folder).replace(os.sep, "/")
                with open(full, "rb") as fh:
                    sider[rel] = fh.read()
    return blobs, textures, sider


def _appearance_record(session, pid: int) -> bytes | None:
    raw = session.game_files.read(appearance.APPEARANCE_PATH)
    if not raw:
        return None
    try:
        d, _ = wesys_unpack(raw)
    except Exception:  # noqa: BLE001
        return None
    for i in range(len(d) // appearance.APPEARANCE_REC):
        rec = d[i * appearance.APPEARANCE_REC:(i + 1) * appearance.APPEARANCE_REC]
        if struct.unpack_from("<I", rec, 0)[0] == pid:
            return bytes(rec)
    return None


def _write_team(session, zf: zipfile.ZipFile, base: str, tid: int, idx_look) -> dict:
    payload = team_io.team_payload(session, tid)
    zf.writestr(f"{base}/team.json", json.dumps(payload, indent=2, ensure_ascii=False))
    stats = {"crests": 0, "kit_defs": 0, "kit_textures": 0, "sider_files": 0, "faces": 0, "tattoos": 0, "minifaces": 0}
    for fn, data in _crest_files(session, tid).items():
        zf.writestr(f"{base}/crest/{fn}", data)
        stats["crests"] += 1
    blobs, textures, sider = _kit_parts(session, tid)
    for kind, data in blobs.items():
        zf.writestr(f"{base}/kits/uniform/{kind}.bin", data)
        stats["kit_defs"] += 1
    for name, data in textures.items():
        zf.writestr(f"{base}/kits/texture/{name}.ftex", data)
        stats["kit_textures"] += 1
    for rel, data in sider.items():
        zf.writestr(f"{base}/kits/sider/{rel}", data)
        stats["sider_files"] += 1
    squad = session.db.team_squads.get(tid, [])
    for i, a in enumerate(squad):
        pid = a.player_id
        files = idx_look._face_files(pid)
        pre = appearance.face_prefix(pid)
        wrote = False
        for rel in files:
            data = session.game_files.read(pre + rel)
            if data:
                zf.writestr(f"{base}/faces/{i}/{rel}", data)
                wrote = True
                if rel.lower().endswith(("arm_bsm.ftex", "thigh_bsm.ftex")):
                    stats["tattoos"] += 1
        if wrote:
            stats["faces"] += 1
        rec = _appearance_record(session, pid)
        if rec:
            zf.writestr(f"{base}/faces/{i}/appearance.bin", rec)
        mini = session.game_files.read(f"{MINI_DIR}{pid}.dds")
        if mini:
            zf.writestr(f"{base}/faces/{i}/miniface.dds", mini)
            stats["minifaces"] += 1
    return {"dir": base, "tid": tid, "name": payload["name"], "players": len(squad), **stats}


def export_pack(session, team_ids: list[int], dst_path: str, kind: str = "team",
                extra: dict | None = None, extra_writer=None) -> dict:
    """Write a ``.fl27pack`` with the given clubs.  ``extra_writer(zf)`` lets the league export
    add its competition files.  Returns a report of what went in."""
    idx_look = appearance.AppearanceIndex(session.game_files, session.sider_dir)
    teams = []
    with zipfile.ZipFile(dst_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for n, tid in enumerate(team_ids):
            teams.append(_write_team(session, zf, f"teams/{n}", tid, idx_look))
        if extra_writer:
            extra_writer(zf)
        manifest = {
            "format": FORMAT,
            "version": VERSION,
            "kind": kind,
            "game": getattr(session.profile, "game_id", ""),
            "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "teams": teams,
            **(extra or {}),
        }
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


# ------------------------------------------------------------------------------ import
class _Journal:
    """Remembers what every written path looked like before, so the import can be undone."""

    def __init__(self, folder: str):
        self.folder = folder
        self.entries: list[dict] = []
        self._seen: set[str] = set()
        os.makedirs(folder, exist_ok=True)

    def snapshot(self, path: str) -> None:
        key = os.path.normcase(os.path.abspath(path))
        if key in self._seen:
            return
        self._seen.add(key)
        if os.path.isfile(path):
            bak = os.path.join(self.folder, f"{len(self.entries):05d}.bak")
            shutil.copy2(path, bak)
            self.entries.append({"path": path, "backup": os.path.basename(bak)})
        else:
            self.entries.append({"path": path, "backup": None})

    def put(self, path: str, data: bytes) -> None:
        self.snapshot(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)

    def save(self) -> None:
        with open(os.path.join(self.folder, JOURNAL), "w", encoding="utf-8") as fh:
            json.dump({"entries": self.entries}, fh, indent=1)


def _pack_dir(session) -> str:
    from ..config import BACKUP_DIR

    return os.path.join(BACKUP_DIR, getattr(session.profile, "game_id", "game"))


def read_manifest(path: str) -> dict:
    with zipfile.ZipFile(path) as zf:
        try:
            m = json.loads(zf.read("manifest.json"))
        except KeyError as exc:
            raise ValueError("Not a .fl27pack (manifest.json missing)") from exc
    if m.get("format") != FORMAT:
        raise ValueError("Not a .fl27pack")
    return m


def _patch_appearance(session, j: _Journal, out_root: str, recs: dict[int, bytes]) -> None:
    """Insert/replace 60-byte records (keyed by target player id) in the livecpk PlayerAppearance.bin."""
    if not recs:
        return
    inner = appearance.APPEARANCE_PATH
    p = os.path.join(out_root, *inner.split("/"))
    raw = None
    if os.path.isfile(p):
        with open(p, "rb") as fh:
            raw = fh.read()
    else:
        raw = session.game_files.read(inner)
    if not raw:
        return
    d, hdr = wesys_unpack(raw)
    n = len(d) // appearance.APPEARANCE_REC
    table = {}
    for i in range(n):
        rec = d[i * appearance.APPEARANCE_REC:(i + 1) * appearance.APPEARANCE_REC]
        table[struct.unpack_from("<I", rec, 0)[0]] = bytes(rec)
    tail = d[n * appearance.APPEARANCE_REC:]
    for pid, rec in recs.items():
        r = bytearray(rec)
        struct.pack_into("<I", r, 0, pid)
        table[pid] = bytes(r)
    out = b"".join(table[k] for k in sorted(table)) + tail
    j.put(p, wesys_pack(out, hdr))


def import_team_from_pack(session, zf: zipfile.ZipFile, base: str, target_tid: int, j: _Journal) -> dict:
    """Apply ``teams/<n>`` of an open pack onto the club ``target_tid`` (must exist in the database)."""
    names = zf.namelist()
    out_root = session.output_livecpk_dir
    if not out_root:
        raise ValueError("No output livecpk folder configured (Tools > Settings)")
    payload = json.loads(zf.read(f"{base}/team.json"))
    payload.pop("emblem_b64", None)  # the PNGs below carry the crests
    rep = team_io.apply_team_payload(session, target_tid, payload)

    # crests (renamed to the target id)
    crests = 0
    for n in names:
        if n.startswith(f"{base}/crest/") and n.endswith(".png"):
            fn = n.rsplit("/", 1)[-1]
            suffix = fn.split("_", 2)[2] if fn.count("_") >= 2 else fn
            j.put(os.path.join(out_root, *FLAG_DIR.split("/"), f"e_{target_tid:06d}_{suffix}"), zf.read(n))
            crests += 1
    if crests:
        session.game_files.invalidate_crest(target_tid)

    # kits: textures first (global names), then definitions under the target id
    kit_dir = f"{base}/kits/"
    kits = 0
    for n in names:
        if n.startswith(kit_dir + "texture/") and n.endswith(".ftex"):
            j.put(os.path.join(out_root, *TEX_DIR.split("/"), n.rsplit("/", 1)[-1]), ftex.safe_kit(zf.read(n)))
            kits += 1
    blobs = {n.rsplit("/", 1)[-1][:-4]: zf.read(n) for n in names
             if n.startswith(kit_dir + "uniform/") and n.endswith(".bin")}
    if blobs:
        for inner in (uniparam.UNIPARAM_PATH, uniparam.UNICOLOR_PATH):
            j.snapshot(os.path.join(out_root, *inner.split("/")))
            for sib in kitreg._sibling_paths(session, inner):
                j.snapshot(sib)
        for kind in blobs:
            j.snapshot(os.path.join(out_root, *uniparam.loose_path(target_tid, kind).split("/")))
        kitreg.register_team_kits(session, target_tid, blobs)
    sider_files = [n for n in names if n.startswith(kit_dir + "sider/") and not n.endswith("/")]
    if sider_files and session.sider_dir:
        folder = os.path.join(session.sider_dir, "content", "kits", f"pack_{target_tid}")
        for n in sider_files:
            rel = n[len(kit_dir + "sider/"):]
            j.put(os.path.join(folder, *rel.split("/")), ftex.safe_kit(zf.read(n)))
        _map_sider_kits(session, j, target_tid, folder)

    # faces + appearance, matched by the player's place in the pack
    ids = rep["player_ids"]
    faces = 0
    recs: dict[int, bytes] = {}
    minis = 0
    for n in names:
        if not n.startswith(f"{base}/faces/") or n.endswith("/"):
            continue
        idx_s, _, rel = n[len(f"{base}/faces/"):].partition("/")
        if not idx_s.isdigit() or int(idx_s) >= len(ids):
            continue
        pid = ids[int(idx_s)]
        if rel == "appearance.bin":
            recs[pid] = zf.read(n)
            continue
        if rel == "miniface.dds":
            j.put(os.path.join(out_root, *MINI_DIR.split("/"), f"{pid}.dds"), zf.read(n))
            minis += 1
            continue
        j.put(os.path.join(out_root, *appearance.face_prefix(pid).rstrip("/").split("/"), *rel.split("/")),
              zf.read(n))
        faces += 1
    _patch_appearance(session, j, out_root, recs)
    return {**rep, "crests": crests, "kit_files": kits + len(blobs) + len(sider_files),
            "face_files": faces, "appearance": len(recs), "minifaces": minis}


def _map_sider_kits(session, j: _Journal, tid: int, folder: str) -> None:
    """Add ``tid,"pack_<tid>"`` to content/kits/map.txt (replacing an older line for the same team)."""
    mp = os.path.join(session.sider_dir, "content", "kits", "map.txt")
    lines = []
    if os.path.isfile(mp):
        with open(mp, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    keep = [ln for ln in lines if not ln.strip().startswith(f"{tid},")]
    keep.append(f'{tid},"{os.path.basename(folder)}"')
    j.put(mp, ("\n".join(keep) + "\n").encode("utf-8"))


def import_pack(session, path: str, targets: dict[int, int]) -> dict:
    """Import clubs of the pack: ``targets`` maps pack club number -> target team id in this database.
    Returns {'folder': journal folder, 'teams': [per-team reports]}."""
    read_manifest(path)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    j = _Journal(os.path.join(_pack_dir(session), f"pack-{stamp}"))
    reports = []
    try:
        with zipfile.ZipFile(path) as zf:
            for n, tid in sorted(targets.items()):
                reports.append({"target": tid, **import_team_from_pack(session, zf, f"teams/{n}", tid, j)})
    finally:
        j.save()
    return {"folder": j.folder, "teams": reports}


def last_import_folder(session) -> str | None:
    root = _pack_dir(session)
    if not os.path.isdir(root):
        return None
    cands = sorted(d for d in os.listdir(root)
                   if d.startswith("pack-") and os.path.isfile(os.path.join(root, d, JOURNAL)))
    return os.path.join(root, cands[-1]) if cands else None


def undo_last_import(session) -> int:
    """Restore every file the last import overwrote (and delete those it created). The journal is
    renamed so the same import cannot be undone twice. Returns the number of files handled."""
    folder = last_import_folder(session)
    if not folder:
        raise FileNotFoundError("No pack import to undo")
    with open(os.path.join(folder, JOURNAL), encoding="utf-8") as fh:
        entries = json.load(fh)["entries"]
    for e in reversed(entries):
        p = e["path"]
        if e["backup"]:
            shutil.copy2(os.path.join(folder, e["backup"]), p)
        elif os.path.isfile(p):
            os.remove(p)
    os.replace(os.path.join(folder, JOURNAL), os.path.join(folder, "undone-" + JOURNAL))
    try:
        session.game_files.invalidate_all() if hasattr(session.game_files, "invalidate_all") else None
    except Exception:  # noqa: BLE001
        pass
    return len(entries)


# ------------------------------------------------------------------------------ league
LOGO_DIR = "common/render/symbol/emblemLc/"


def export_league_pack(session, comp_id: int, dst_path: str) -> dict:
    """Every club of league ``comp_id`` (in slot order) plus the competition itself."""
    import base64

    db = session.db
    comp = db.competitions[comp_id]
    tids = list(db.comp_teams.get(comp_id, []))
    reg = db._find_league_reg(comp_id)

    def extra(zf: zipfile.ZipFile) -> None:
        info = {
            "comp_id": comp_id,
            "name": comp.name,
            "name_es": comp.name_es,
            "name_en": comp.name_en,
            "code": comp.code,
            "conf": comp.conf,
            "area": comp.area,
            "competition_b64": base64.b64encode(comp.raw).decode("ascii"),
            "regulation_b64": base64.b64encode(bytes(reg)).decode("ascii") if reg is not None else None,
        }
        zf.writestr("league/league.json", json.dumps(info, indent=2, ensure_ascii=False))
        prefix = f"emb_{comp_id:04d}_"
        for inner in sorted(session.game_files.names(LOGO_DIR)):
            fn = inner.rsplit("/", 1)[-1]
            if fn.startswith(prefix) and fn.lower().endswith(".png"):
                data = session.game_files.read(inner)
                if data:
                    zf.writestr(f"league/logo/{fn}", data)

    return export_pack(session, tids, dst_path, kind="league",
                       extra={"league": {"comp_id": comp_id, "name": comp.name}}, extra_writer=extra)


def import_league_pack(session, path: str, template_tid: int | None = None) -> dict:
    """Create the league of a pack and fill it.  A club whose id AND name already exist here is
    updated in place; any other club is created as a new team with its own new players."""
    import base64
    import struct as _st

    m = read_manifest(path)
    if m.get("kind") != "league":
        raise ValueError("This pack is not a league pack")
    db = session.db
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    j = _Journal(os.path.join(_pack_dir(session), f"pack-{stamp}"))
    out_root = session.output_livecpk_dir
    reports = []
    try:
        with zipfile.ZipFile(path) as zf:
            info = json.loads(zf.read("league/league.json"))
            tpl = template_tid if template_tid in db.teams else db.template_club(int(info["area"]))
            comp = db.create_new_league(
                name=info["name"], code=info["code"], conf=int(info["conf"]), team_ids=[], area=int(info["area"]),
            )
            comp.name_es, comp.name_en = info.get("name_es") or info["name"], info.get("name_en") or info["name"]
            reg_b64 = info.get("regulation_b64")
            reg = db._find_league_reg(comp.id)
            if reg_b64 and reg is not None:
                src = bytearray(base64.b64decode(reg_b64))
                if len(src) == len(reg):
                    keep = {k: bytes(reg[k:k + 2]) for k in (0, 2, 4, 8, 0x910)}
                    reg[:] = src
                    for k, v in keep.items():
                        reg[k:k + len(v)] = v
                    reg[9] = 4
            for n in zf.namelist():
                if n.startswith("league/logo/") and n.endswith(".png"):
                    suffix = n.rsplit("/", 1)[-1].split("_", 2)[2]
                    j.put(os.path.join(out_root, *LOGO_DIR.split("/"), f"emb_{comp.id:04d}_{suffix}"), zf.read(n))
            session.game_files.invalidate_comp_logo(comp.id)

            for n, entry in enumerate(m["teams"]):
                base = f"teams/{n}"
                payload = json.loads(zf.read(f"{base}/team.json"))
                tid = int(entry["tid"])
                existing = db.teams.get(tid)
                created = False
                if existing is not None and existing.name == payload.get("name"):
                    db.add_team_to_comp(tid, comp.id, remove_from_other_league=True)
                else:
                    nt = db.create_new_team(tpl, payload.get("name") or f"Club {n}",
                                            (payload.get("short_name") or "CLB")[:3], None, share_squad=False)
                    tid = nt.id
                    for pd in payload.get("players", []):
                        rec = db.create_player_from_raw(base64.b64decode(pd["raw_b64"]))
                        db.add_player_to_team(rec.id, tid, int(pd.get("shirt_num") or 0))
                    db.add_team_to_comp(tid, comp.id, remove_from_other_league=False)
                    created = True
                rep = import_team_from_pack(session, zf, base, tid, j)
                reports.append({"target": tid, "name": payload.get("name"), "created": created, **rep})
    finally:
        j.save()
    return {"folder": j.folder, "comp_id": comp.id, "teams": reports}
