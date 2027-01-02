"""Export/Import helpers for FL 2027 teams (.fl27team), players (.fl27player), and emblem/logo PNGs."""

import base64
import io
import json
import os

from PIL import Image

from . import backup
from .pesdb import P_REC, FormationSlot, PlayerRecord, wesys_unpack


def fit_emblem_png(img: Image.Image, size: int) -> Image.Image:
    """Trim transparent borders and center-fit an emblem/logo into a square `size x size` RGBA canvas."""
    rgba = img.convert("RGBA")
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    w, h = rgba.size
    if w <= 0 or h <= 0:
        return Image.new("RGBA", (size, size), (0, 0, 0, 0))
    margin = max(2, int(size * 0.04))
    inner = size - margin * 2
    scale = min(inner / float(w), inner / float(h))
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    resized = rgba.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(resized, ((size - nw) // 2, (size - nh) // 2), resized)
    return canvas


MIN_SQUAD, MAX_SQUAD = 16, 40  # players the game accepts per club

# Real crest names, then the fake-crest names an unlicensed club (Team.bin +0x54 = 0x04) is drawn with.
EMBLEM_SIZES = (
    ("_r_ll.png", 512), ("_r_l.png", 256), ("_r.png", 128),
    ("_f_ll.png", 512), ("_f_l.png", 256), ("_f.png", 128),
)


def import_team_emblem(
    out_root: str,
    team_id: int,
    src_img_path: str,
    backup_root: str | None = None,
) -> list[str]:
    """Write team emblem PNGs (`e_XXXXXX_r_l.png`, `_r_ll.png`, `_r.png`) into livecpk output root.

    Also writes the fake-crest names (`_f_ll`, `_f_l`, `_f`): an unlicensed club (Team.bin +0x54 = 0x04)
    is drawn with those, so the new crest shows even if the club is still marked as fake."""
    img = Image.open(src_img_path)
    flag_dir = os.path.join(out_root, "common", "render", "symbol", "flag")
    os.makedirs(flag_dir, exist_ok=True)
    written: list[str] = []
    for suffix, sz in EMBLEM_SIZES:
        dst = os.path.join(flag_dir, f"e_{team_id:06d}{suffix}")
        if os.path.isfile(dst):
            backup.make_backup(dst, backup_root)
        fitted = fit_emblem_png(img, sz)
        fitted.save(dst, "PNG")
        written.append(dst)
    return written


def restore_team_emblem(out_root: str, team_id: int, backup_root: str | None = None) -> list[str]:
    """Remove editor emblem overrides in `out_root` so original CPK/Sider emblem takes effect."""
    flag_dir = os.path.join(out_root, "common", "render", "symbol", "flag")
    removed: list[str] = []
    for suffix in ("_r_ll.png", "_r_l.png", "_r.png", "_r_w_l.png", "_r_w.png", "_f_ll.png", "_f_l.png", "_f.png"):
        dst = os.path.join(flag_dir, f"e_{team_id:06d}{suffix}")
        if os.path.isfile(dst):
            backup.make_backup(dst, backup_root)
            os.remove(dst)
            removed.append(dst)
    return removed


def import_comp_logo(
    out_root: str,
    comp_id: int,
    src_img_path: str,
    backup_root: str | None = None,
) -> list[str]:
    """Write competition logo PNGs (`emb_XXXX_l.png`, `_ll.png`, `_w_l.png`, `_b_l.png`) into livecpk."""
    img = Image.open(src_img_path)
    logo_dir = os.path.join(out_root, "common", "render", "symbol", "emblemLc")
    os.makedirs(logo_dir, exist_ok=True)
    written: list[str] = []
    for suffix, sz in (
        ("_ll.png", 512),
        ("_l.png", 256),
        ("_w_ll.png", 512),
        ("_w_l.png", 256),
        ("_b_ll.png", 512),
        ("_b_l.png", 256),
    ):
        dst = os.path.join(logo_dir, f"emb_{comp_id:04d}{suffix}")
        if os.path.isfile(dst):
            backup.make_backup(dst, backup_root)
        fitted = fit_emblem_png(img, sz)
        fitted.save(dst, "PNG")
        written.append(dst)
    return written


def restore_comp_logo(out_root: str, comp_id: int, backup_root: str | None = None) -> list[str]:
    logo_dir = os.path.join(out_root, "common", "render", "symbol", "emblemLc")
    removed: list[str] = []
    for suffix in ("_ll.png", "_l.png", "_w_ll.png", "_w_l.png", "_b_ll.png", "_b_l.png"):
        dst = os.path.join(logo_dir, f"emb_{comp_id:04d}{suffix}")
        if os.path.isfile(dst):
            backup.make_backup(dst, backup_root)
            os.remove(dst)
            removed.append(dst)
    return removed


def give_new_team_kits(session, source_tid: int, new_tid: int) -> list[str]:
    """Kits for a new club, shared logic with FL: OTPE (core/kitreg.py, conocimiento doc 09):
    definitions named ``(tid & 0x23FFF)+tag`` and an entry in UniformParameter.bin, otherwise
    Sider's kits.lua says "the team is unlicensed" and the club plays in the fallback kit."""
    from . import kitreg

    try:
        return kitreg.clone_team_kits(session, source_tid, new_tid)
    except (FileNotFoundError, ValueError):
        # UniformParameter.bin not reachable: legacy copy (club will look unlicensed to Sider)
        return clone_team_kits(session.game_files, session.output_livecpk_dir, source_tid, new_tid)


def clone_team_kits(game_files, out_root: str, source_tid: int, new_tid: int) -> list[str]:
    """Clone `realUni.bin` kit config files from `source_tid` to `new_tid` in livecpk so new teams have kits in-game."""
    if not out_root:
        return []
    prefix = f"common/character0/model/character/uniform/team/{source_tid}/"
    src_files = sorted(game_files.names(prefix))
    if not src_files:
        return []
    dst_dir = os.path.join(
        out_root, "common", "character0", "model", "character", "uniform", "team", str(new_tid)
    )
    os.makedirs(dst_dir, exist_ok=True)
    written: list[str] = []
    src_prefix = f"{source_tid}_"
    dst_prefix = f"{new_tid}_"
    for inner in src_files:
        raw = game_files.read(inner)
        if not raw:
            continue
        bn = inner.rsplit("/", 1)[-1]
        new_bn = (dst_prefix + bn[len(src_prefix):]) if bn.startswith(src_prefix) else bn
        dst_path = os.path.join(dst_dir, new_bn)
        with open(dst_path, "wb") as fh:
            fh.write(raw)
        written.append(dst_path)
    return written


def export_player(player: PlayerRecord, dst_path: str) -> None:
    payload = {
        "format": "fl27player",
        "version": 1,
        "id": player.id,
        "name": player.name,
        "shirt_name": player.shirt_name,
        "raw_b64": base64.b64encode(player.to_bytes()).decode("ascii"),
    }
    with open(dst_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)


def import_player_into(target_player: PlayerRecord, src_path: str, keep_id: bool = True) -> None:
    with open(src_path, encoding="utf-8") as fh:
        payload = json.load(fh)
    if payload.get("format") != "fl27player" or "raw_b64" not in payload:
        raise ValueError("Invalid .fl27player file")
    raw = base64.b64decode(payload["raw_b64"])
    imported = PlayerRecord.from_bytes(raw)
    orig_id = target_player.id
    target_player.names = list(imported.names)
    target_player.reg_pos = imported.reg_pos
    target_player.height = imported.height
    target_player.weight = imported.weight
    target_player.age = imported.age
    target_player.nation = imported.nation
    target_player.foot = imported.foot
    target_player.weak_use = imported.weak_use
    target_player.weak_acc = imported.weak_acc
    target_player.form = imported.form
    target_player.injury = imported.injury
    target_player.style = imported.style
    target_player.pos_rating = list(imported.pos_rating)
    target_player.abil = list(imported.abil)
    target_player.skill = list(imported.skill)
    target_player.raw = bytearray(imported.raw)
    if keep_id:
        target_player.id = orig_id
    target_player.to_bytes()
    target_player.dirty = True


def team_payload(session, team_id: int) -> dict:
    team = session.db.teams[team_id]
    squad = session.db.team_squads.get(team_id, [])
    players_out = []
    for a in squad:
        p = session.db.players.get(a.player_id)
        if p is not None:
            players_out.append(
                {
                    "id": p.id,
                    "name": p.name,
                    "shirt_num": a.shirt_num,
                    "raw_b64": base64.b64encode(p.to_bytes()).decode("ascii"),
                }
            )
    form_slots = session.team_formation(team_id, 0)
    emblem_raw = session.game_files.read_crest(team_id)
    payload = {
        "format": "fl27team",
        "version": 1,
        "id": team.id,
        "name": team.name,
        "short_name": team.short_name,
        "stadium_id": team.stadium_id,
        "emblem_b64": base64.b64encode(emblem_raw).decode("ascii") if emblem_raw else None,
        "formation": [
            {"place": s.place, "role": s.role, "depth": s.depth, "width": s.width}
            for s in form_slots
        ],
        "players": players_out,
    }
    return payload


def export_team(session, team_id: int, dst_path: str) -> None:
    payload = team_payload(session, team_id)
    with open(dst_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)


def import_team_into(session, team_id: int, src_path: str) -> dict:
    with open(src_path, encoding="utf-8") as fh:
        payload = json.load(fh)
    if payload.get("format") != "fl27team":
        raise ValueError("Invalid .fl27team file")
    return apply_team_payload(session, team_id, payload)


def _original_players(game_files) -> dict[int, bytes]:
    """{player id: record} of the newest Player.bin inside the game's own .cpk files (no Sider copies)."""
    inner = "common/etc/pesdb/Player.bin"
    for arc in getattr(game_files, "cpks", None) or []:
        if inner in arc.files:
            raw = wesys_unpack(arc.read(inner))[0]
            return {int.from_bytes(raw[k + 8:k + 12], "little"): raw[k:k + P_REC]
                    for k in range(0, len(raw) - P_REC + 1, P_REC)}
    return {}


def _same_person(a: PlayerRecord, b: PlayerRecord) -> bool:
    return a.name.strip().casefold() == b.name.strip().casefold()


def _overwritten(current: PlayerRecord, original: bytes | None) -> bool:
    """True when the game's own record of this id is somebody else (an old import wrote over him)."""
    if original is None:
        return False
    o = PlayerRecord.from_bytes(original)
    return not _same_person(o, current) and (o.nation, o.height, o.foot) != (current.nation, current.height, current.foot)


def _replace_squad(session, team_id: int, rows: list[dict]) -> dict:
    """Make the squad of ``team_id`` the players of the file, in the file's order.

    A player the club already has (same name) is updated and keeps his id. Everybody else comes in as a
    new player: faces, minifaces and callnames go by id, and the old player may be in other teams too
    (*Create new team* shares the squad of the copied club). Players that leave stay in their other
    teams, or without a club. Where an older version wrote over a player of the game, he gets his own
    record back.
    """
    db = session.db
    out = {"players_updated": 0, "players_created": 0, "players_restored": 0, "player_ids": []}
    if not rows:
        return out
    originals = _original_players(getattr(session, "game_files", None))
    old = list(db.team_squads.get(team_id, []))
    free = [a.player_id for a in old if a.player_id in db.players]
    ids: list[int] = []
    for row in rows:
        imp = PlayerRecord.from_bytes(base64.b64decode(row["raw_b64"]))
        pid = next((p for p in free if _same_person(db.players[p], imp)), None)
        if pid is not None:
            free.remove(pid)
            if _overwritten(db.players[pid], originals.get(pid)):
                db.players[pid] = PlayerRecord.from_bytes(originals[pid])
                session.mark_player_modified(pid)
                out["players_restored"] += 1
                pid = None
        if pid is None:
            pid = db.create_player_from_raw(imp.to_bytes()).id
            out["players_created"] += 1
        else:
            imp.id = pid
            imp.to_bytes()
            db.players[pid] = imp
            out["players_updated"] += 1
        session.mark_player_modified(pid)
        ids.append(pid)
    out["player_ids"] = list(ids)
    ids += free[:max(0, MIN_SQUAD - len(ids))]  # a short file must not leave the club under the game's minimum

    numbers = {a.player_id: a.shirt_num for a in old}
    for pid in {a.player_id for a in old} - set(ids):
        db.remove_player_from_team(pid, team_id)
    for pid in ids:
        db.add_player_to_team(pid, team_id, numbers.get(pid, 0))
    for pid, row in zip(ids, rows):
        if row.get("shirt_num"):
            db.set_shirt_number(team_id, pid, int(row["shirt_num"]))
    squad = {a.player_id: a for a in db.team_squads[team_id]}
    for place, pid in enumerate(ids):
        squad[pid].order = place
    db.rebuild_indexes()
    session.mark_squad_modified(team_id)
    return out


def apply_team_payload(session, team_id: int, payload: dict) -> dict:
    """Apply a ``fl27team`` payload (also the ``team.json`` inside a ``.fl27pack``) to ``team_id``."""
    team = session.db.teams[team_id]
    if payload.get("name"):
        team.name = payload["name"]
    if payload.get("short_name"):
        team.short_name = payload["short_name"][:3].upper()
    if payload.get("name") and not team.licensed:
        # Importing a real club over a fake one (e.g. Ceres Negros): make it licensed, otherwise
        # the game keeps the fake crest and kits.lua drops its Kitserver kits.
        team.licensed = True
    if "stadium_id" in payload:
        team.stadium_id = int(payload["stadium_id"])
    session.mark_team_modified(team_id)

    # Update formation if provided
    if payload.get("formation"):
        slots = [
            FormationSlot(int(s["place"]), int(s["role"]), int(s["depth"]), int(s["width"]))
            for s in payload["formation"][:11]
        ]
        if len(slots) == 11:
            session.update_formation(team_id, 0, slots)

    rep = _replace_squad(session, team_id, payload.get("players", [])[:MAX_SQUAD])

    emblem_written = False
    if payload.get("emblem_b64") and session.profile.output_livecpk_dir():
        emblem_bytes = base64.b64decode(payload["emblem_b64"])
        img = Image.open(io.BytesIO(emblem_bytes))
        flag_dir = os.path.join(session.profile.output_livecpk_dir(), "common", "render", "symbol", "flag")
        os.makedirs(flag_dir, exist_ok=True)
        for suffix, sz in EMBLEM_SIZES:
            fit_emblem_png(img, sz).save(os.path.join(flag_dir, f"e_{team_id:06d}{suffix}"), "PNG")
        session.game_files.invalidate_crest(team_id)
        emblem_written = True

    return {**rep, "emblem_written": emblem_written}
