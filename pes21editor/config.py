"""Application settings, per-game profiles (FL 2027, FL 2026, PES 2021) and auto-detection."""

import json
import os
import re
from dataclasses import asdict, dataclass, field

APP_DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "PES2021EditorAIo")
SETTINGS_PATH = os.path.join(APP_DATA_DIR, "settings.json")
CACHE_DIR = os.path.join(APP_DATA_DIR, "cache")
BACKUP_DIR = os.path.join(APP_DATA_DIR, "backups")

GAME_IDS = ("fl2027", "fl2026", "pes2021")


@dataclass
class GameProfile:
    game_id: str
    game_dir: str = ""
    sider_dir: str = ""
    pesdb_dir: str = ""
    edit_file: str = ""
    key_file: str = ""
    output_livecpk_name: str = "PES21EditorAIo"

    def is_configured(self) -> bool:
        return bool(self.game_dir and os.path.isdir(self.game_dir))

    def output_livecpk_dir(self) -> str:
        if self.sider_dir and os.path.isdir(self.sider_dir):
            return os.path.join(self.sider_dir, "livecpk", self.output_livecpk_name)
        if self.game_dir:
            return os.path.join(self.game_dir, "SiderAddons", "livecpk", self.output_livecpk_name)
        return ""


@dataclass
class AppConfig:
    language: str = "en"
    last_game: str = "fl2027"
    profiles: dict = field(default_factory=dict)

    def get_profile(self, game_id: str) -> GameProfile:
        raw = self.profiles.get(game_id)
        if isinstance(raw, GameProfile):
            return raw
        if isinstance(raw, dict):
            prof = GameProfile(**{k: v for k, v in raw.items() if k in GameProfile.__dataclass_fields__})
        else:
            prof = auto_detect_profile(game_id)
        self.profiles[game_id] = prof
        return prof

    def save(self) -> None:
        os.makedirs(APP_DATA_DIR, exist_ok=True)
        payload = {
            "language": self.language,
            "last_game": self.last_game,
            "profiles": {
                gid: asdict(p) if isinstance(p, GameProfile) else p
                for gid, p in self.profiles.items()
            },
        }
        with open(SETTINGS_PATH, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls) -> "AppConfig":
        cfg = cls()
        if os.path.isfile(SETTINGS_PATH):
            try:
                with open(SETTINGS_PATH, encoding="utf-8") as fh:
                    raw = json.load(fh)
                cfg.language = raw.get("language", "en")
                cfg.last_game = raw.get("last_game", "fl2027")
                for gid, pdata in raw.get("profiles", {}).items():
                    if isinstance(pdata, dict):
                        cfg.profiles[gid] = GameProfile(
                            **{k: v for k, v in pdata.items() if k in GameProfile.__dataclass_fields__}
                        )
            except (OSError, ValueError, TypeError):
                pass
        for gid in GAME_IDS:
            if gid not in cfg.profiles:
                cfg.profiles[gid] = auto_detect_profile(gid)
            else:
                # Fill missing fields if they exist on disk now
                prof = cfg.profiles[gid]
                if not prof.game_dir or not os.path.isdir(prof.game_dir):
                    detected = auto_detect_profile(gid)
                    if detected.game_dir:
                        cfg.profiles[gid] = detected
                # Migrate legacy v0.1.0 auto-filled tables27 path so Sider livecpk / FL Mod Studio worlds take priority
                if gid == "pes2021" and prof.game_dir:
                    prof.sider_dir = prof.game_dir
                if prof.pesdb_dir and "FL26ModStudio" in prof.pesdb_dir and "tables" in prof.pesdb_dir:
                    prof.pesdb_dir = ""
        return cfg


def _is_game_dir(path: str) -> bool:
    if not path or not os.path.isdir(path):
        return False
    return os.path.isdir(os.path.join(path, "Data")) and any(
        n.lower().endswith(".exe") for n in os.listdir(path)
    )


def _find_sider_dir(game_dir: str) -> str:
    if not game_dir:
        return ""
    for sub in ("SiderAddons", "sider", "Sider"):
        p = os.path.join(game_dir, sub)
        if os.path.isfile(os.path.join(p, "sider.ini")):
            return p
    if os.path.isfile(os.path.join(game_dir, "sider.ini")):
        return game_dir
    return os.path.join(game_dir, "SiderAddons")


def _steam_libraries() -> list[str]:
    roots = []
    for base in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"):
        if os.path.isdir(base):
            roots.append(base)
        vdf = os.path.join(base, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            try:
                with open(vdf, encoding="utf-8", errors="replace") as fh:
                    for m in re.finditer(r'"path"\s+"([^"]+)"', fh.read()):
                        p = m.group(1).replace("\\\\", "\\")
                        if os.path.isdir(p) and p not in roots:
                            roots.append(p)
            except OSError:
                pass
    for drive in ("C", "D", "E", "F"):
        for sub in ("SteamLibrary", "Steam"):
            p = f"{drive}:\\{sub}"
            if os.path.isdir(p) and p not in roots:
                roots.append(p)
    return roots


def _find_fl_key() -> str:
    appdata = os.environ.get("APPDATA", "")
    candidates = [
        os.path.join(APP_DATA_DIR, "fl_key.bin"),
        os.path.join(appdata, "PES6Stealer", "fl_key.bin"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return ""


def _find_fl_pesdb(year: str) -> str:
    appdata = os.environ.get("APPDATA", "")
    short_y = year[-2:]
    for name in (f"tables{short_y}", "tables"):
        p = os.path.join(appdata, "FL26ModStudio", name, "common", "etc", "pesdb")
        if os.path.isfile(os.path.join(p, "Team.bin")) and os.path.isfile(os.path.join(p, "Player.bin")):
            return p
    return ""


def auto_detect_profile(game_id: str) -> GameProfile:
    prof = GameProfile(game_id=game_id)
    docs = os.path.join(os.path.expanduser("~"), "Documents")

    if game_id in ("fl2027", "fl2026"):
        year = "2027" if game_id == "fl2027" else "2026"
        # Check FL Mod Studio settings first if year matches
        appdata = os.environ.get("APPDATA", "")
        try:
            with open(os.path.join(appdata, "FL26ModStudio", "settings.json"), encoding="utf-8") as fh:
                ms_game = json.load(fh).get("game", "")
            if ms_game and year in ms_game and _is_game_dir(ms_game):
                prof.game_dir = ms_game
        except (OSError, ValueError):
            pass

        if not prof.game_dir:
            for drive in ("D", "C", "E", "F"):
                for folder in (f"SP Football Life {year}", f"Football Life {year}"):
                    p = f"{drive}:\\{folder}"
                    if _is_game_dir(p):
                        prof.game_dir = p
                        break
                if prof.game_dir:
                    break

        if prof.game_dir:
            prof.sider_dir = _find_sider_dir(prof.game_dir)

        edit_path = os.path.join(docs, "SPGAME", "Football Life", year, "save", "EDIT00000000")
        if os.path.isfile(edit_path):
            prof.edit_file = edit_path

        # Keep pesdb_dir empty by default so Sider livecpk (including FL Mod Studio worlds) is always read first
        prof.pesdb_dir = ""
        prof.key_file = _find_fl_key()

    elif game_id == "pes2021":
        for lib in _steam_libraries():
            p = os.path.join(lib, "steamapps", "common", "eFootball PES 2021")
            if _is_game_dir(p):
                prof.game_dir = p
                break
        if prof.game_dir:
            prof.sider_dir = prof.game_dir  # plain PES 2021: Sider sits next to PES2021.exe
        base = os.path.join(docs, "KONAMI", "eFootball PES 2021 SEASON UPDATE")
        if os.path.isdir(base):
            found = []
            for entry in os.listdir(base):
                f = os.path.join(base, entry, "save", "EDIT00000000")
                if os.path.isfile(f):
                    found.append(f)
            if found:
                found.sort(key=lambda x: os.stat(x).st_mtime, reverse=True)
                prof.edit_file = found[0]

    return prof
