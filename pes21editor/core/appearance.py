"""Player appearance as FL 2027 / PES 2021 sees it: real face, tattoos, appearance record.

Verified against FL 2027 (doc 15 of FL-PES-2021-CONOCIMIENTO):

* **Real face**: the game looks for ``Asset/model/character/face/real/<player_id>/#Win/face.fpk``
  by player id alone (CPK facepacks ``download/01_smkdb_fa*.cpk``, ``Data/dt34_g4.cpk`` or any
  Sider ``livecpk`` root). Without it the player is drawn with the generic face built from his
  ``PlayerAppearance.bin`` record.
* **Tattoos**: there is no tattoo field in ``Player.bin`` or ``PlayerAppearance.bin``. Tattoos are
  extra textures in the player's real-face folder:
  ``sourceimages/#windx11/arm_bsm.ftex`` (arms) and ``thigh_bsm.ftex`` (thighs/legs).
  A player without a real-face folder cannot have tattoos.
* **PlayerAppearance.bin** (``common/character0/model/character/appearance/``, WESYS wrapped):
  60-byte records, ``u32`` player id at ``+0`` followed by packed bitfields (skin, build, hair...).
* **fl26regen** (FL26 pack): ``modules/fl26world.txt`` lines ``newfaces a-b c`` /
  ``newfaces3d ...`` give new players a face of the regen pack; ``faceapp <id>:<face id>`` makes
  a player wear the face made for another player.
"""

from __future__ import annotations

import os
import re
import struct
from dataclasses import dataclass, field

FACE_DIR = "Asset/model/character/face/real/"
APPEARANCE_PATH = "common/character0/model/character/appearance/PlayerAppearance.bin"
APPEARANCE_REC = 60

# (file inside sourceimages/#windx11, label key)
TATTOO_FILES = (
    ("arm_bsm.ftex", "arms"),
    ("thigh_bsm.ftex", "thighs"),
)


@dataclass
class PlayerLook:
    player_id: int
    face_source: str | None = None          # "01_smkdb_fa1.cpk" or "livecpk/AI-Faces"
    face_files: list[str] = field(default_factory=list)
    tattoos: list[tuple[str, str, str]] = field(default_factory=list)  # (part, file, source)
    has_appearance_record: bool = False
    regen_face: str | None = None           # "newfaces" / "newfaces3d" / "faceapp <id>"

    @property
    def has_face(self) -> bool:
        return self.face_source is not None

    @property
    def has_tattoos(self) -> bool:
        return bool(self.tattoos)


def face_prefix(player_id: int) -> str:
    return f"{FACE_DIR}{player_id}/"


def texture_path(player_id: int, name: str) -> str:
    return f"{face_prefix(player_id)}sourceimages/#windx11/{name}"


class AppearanceIndex:
    """Lazily answers "has face / tattoos" for any player id from a GameFiles instance."""

    def __init__(self, game_files, sider_dir: str = ""):
        self.gf = game_files
        self.sider_dir = sider_dir or getattr(game_files, "sider_dir", "") or ""
        self._app_ids: set[int] | None = None
        self._world: tuple[list[tuple[int, int, str]], dict[int, int]] | None = None

    # PlayerAppearance.bin --------------------------------------------------------------
    def appearance_ids(self) -> set[int]:
        if self._app_ids is None:
            ids: set[int] = set()
            try:
                raw = self.gf.read(APPEARANCE_PATH) if self.gf else None
                if raw:
                    from .pesdb import wesys_unpack

                    d, _ = wesys_unpack(raw)
                    n = len(d) // APPEARANCE_REC
                    ids = {struct.unpack_from("<I", d, i * APPEARANCE_REC)[0] for i in range(n)}
            except Exception:  # noqa: BLE001 - a broken table only hides this line of the UI
                ids = set()
            self._app_ids = ids
        return self._app_ids

    # fl26world.txt (fl26regen) ---------------------------------------------------------
    def _world_lines(self):
        if self._world is None:
            ranges: list[tuple[int, int, str]] = []
            faceapp: dict[int, int] = {}
            p = os.path.join(self.sider_dir, "modules", "fl26world.txt") if self.sider_dir else ""
            if p and os.path.isfile(p):
                try:
                    with open(p, encoding="utf-8", errors="replace") as fh:
                        for line in fh:
                            m = re.match(r"^\s*(newfaces3d|newfaces)\s+(.*)$", line)
                            if m:
                                for tok in m.group(2).split():
                                    a, _, b = tok.partition("-")
                                    if a.isdigit() and (not b or b.isdigit()):
                                        ranges.append((int(a), int(b or a), m.group(1)))
                                continue
                            m = re.match(r"^\s*faceapp\s+(.*)$", line)
                            if m:
                                for tok in m.group(1).split():
                                    a, _, b = tok.partition(":")
                                    if a.isdigit() and b.isdigit():
                                        faceapp[int(a)] = int(b)
                except OSError:
                    pass
            self._world = (ranges, faceapp)
        return self._world

    # public -----------------------------------------------------------------------------
    def look(self, player_id: int) -> PlayerLook:
        out = PlayerLook(player_id)
        gf = self.gf
        if gf is not None:
            fpk = face_prefix(player_id) + "#Win/face.fpk"
            out.face_source = gf.where(fpk)
            if out.face_source:
                out.face_files = self._face_files(player_id)
            for name, part in TATTOO_FILES:
                src = gf.where(texture_path(player_id, name))
                if src:
                    out.tattoos.append((part, name, src))
        out.has_appearance_record = player_id in self.appearance_ids()
        ranges, faceapp = self._world_lines()
        if player_id in faceapp:
            out.regen_face = f"faceapp {faceapp[player_id]}"
        else:
            for a, b, kind in ranges:
                if a <= player_id <= b:
                    out.regen_face = kind
                    break
        return out

    def _face_files(self, player_id: int) -> list[str]:
        """Every file of the player's face folder, from the CPK index and the livecpk roots."""
        pre = face_prefix(player_id)
        files = {n[len(pre):] for n in getattr(self.gf, "_index", {}) if n.startswith(pre)}
        for root in getattr(self.gf, "roots", []):
            base = os.path.join(root, *pre.rstrip("/").split("/"))
            if not os.path.isdir(base):
                continue
            for dirpath, _dirs, fnames in os.walk(base):
                for fn in fnames:
                    rel = os.path.relpath(os.path.join(dirpath, fn), base).replace(os.sep, "/")
                    files.add(rel)
        return sorted(f for f in files if not f.lower().endswith("desktop.ini"))

    def read_texture(self, player_id: int, name: str):
        """Decoded PIL image (RGB) of a face-folder texture, or None."""
        if self.gf is None:
            return None
        try:
            blob = self.gf.read(texture_path(player_id, name))
            if not blob:
                return None
            from . import ftex

            return ftex.to_image(blob).convert("RGB")  # alpha = hair mask, not transparency (doc 06)
        except Exception:  # noqa: BLE001 - preview only
            return None
