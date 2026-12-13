"""Install Sider itself (sider.exe / sider.dll / sider.ini) next to PES2021.exe.

Football Life ships with its own Sider (SiderAddons); a plain PES 2021 does not. The official release
(github.com/pes-modding/sider7, by juce) is downloaded, only the files that are needed are copied, and
nothing that already exists is overwritten (sider.ini is backed up first when it has to be replaced).
Data/ and download/ are never touched.
"""

import io
import os
import shutil
import time
import urllib.request
import zipfile

SIDER_VERSION = "7.4.1"
SIDER_URL = f"https://github.com/pes-modding/sider7/releases/download/v{SIDER_VERSION}/sider-{SIDER_VERSION}.zip"
_FILES = ("sider.exe", "sider.dll", "gamepad.ini", "toggle.wav")
_DIRS = ("modules", "livecpk", "content")


def is_sider_installed(game_dir: str) -> bool:
    return all(os.path.isfile(os.path.join(game_dir, n)) for n in ("sider.exe", "sider.dll", "sider.ini"))


def download_sider_zip(url: str = SIDER_URL, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "EZ-EDITOR"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _clean_ini(text: str) -> str:
    """Official sider.ini without the demo modules (they are not copied) and without the ball-root cpk."""
    nl = "\r\n" if "\r\n" in text else "\n"
    out = []
    for ln in text.split(nl):
        t = ln.strip().lower()
        if t.startswith("lua.module") or t.startswith("cpk.root"):
            continue
        out.append(ln)
    return nl.join(out)


def install_sider(game_dir: str, zip_bytes: bytes | None = None, backup_root: str | None = None) -> list[str]:
    """Copy Sider into `game_dir` (the folder with PES2021.exe). Returns the files written."""
    if not game_dir or not os.path.isfile(os.path.join(game_dir, "PES2021.exe")):
        raise ValueError("PES2021.exe not found in the game folder; Sider is installed only next to it.")
    data = zip_bytes if zip_bytes is not None else download_sider_zip()
    zf = zipfile.ZipFile(io.BytesIO(data))
    names = {os.path.basename(n): n for n in zf.namelist() if not n.endswith("/") and "/sider/" in "/" + n
             and n.count("/") <= 2}
    for need in ("sider.exe", "sider.dll", "sider.ini"):
        if need not in names:
            raise ValueError(f"{need} missing in the Sider package.")
    written: list[str] = []
    for name in _FILES:
        dst = os.path.join(game_dir, name)
        if name in names and not os.path.exists(dst):
            with open(dst, "wb") as fh:
                fh.write(zf.read(names[name]))
            written.append(name)
    ini = os.path.join(game_dir, "sider.ini")
    if os.path.isfile(ini):
        if backup_root:
            os.makedirs(backup_root, exist_ok=True)
            shutil.copy2(ini, os.path.join(backup_root, f"sider.ini.{time.strftime('%Y%m%d-%H%M%S')}"))
    else:
        text = zf.read(names["sider.ini"]).decode("utf-8", errors="replace")
        with open(ini, "w", encoding="utf-8", newline="") as fh:
            fh.write(_clean_ini(text))
        written.append("sider.ini")
    for d in _DIRS:
        os.makedirs(os.path.join(game_dir, d), exist_ok=True)
    return written
