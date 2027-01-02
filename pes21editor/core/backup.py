"""Safe timestamped backup helper — never overwrite game or save files without a backup."""

import datetime
import os
import shutil


def make_backup(path: str, backup_root: str | None = None) -> str | None:
    """Create a timestamped backup copy of `path` if it exists. Returns backup path or None."""
    if not path or not os.path.isfile(path):
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    if backup_root:
        os.makedirs(backup_root, exist_ok=True)
        base = os.path.basename(path)
        dst = os.path.join(backup_root, f"{base}.bak-{stamp}")
    else:
        dst = f"{path}.bak-{stamp}"
    idx = 1
    cand = dst
    while os.path.exists(cand):
        cand = f"{dst}-{idx}"
        idx += 1
    shutil.copy2(path, cand)
    return cand


def write_atomic(path: str, blob: bytes) -> None:
    """Write next to `path`, check it, then swap: a crash or a full disk never leaves half a file."""
    tmp = f"{path}.tmp"
    try:
        with open(tmp, "wb") as fh:
            fh.write(blob)
            fh.flush()
            os.fsync(fh.fileno())
        with open(tmp, "rb") as fh:
            if fh.read() != blob:
                raise OSError(f"{os.path.basename(path)} could not be written correctly; the old file was kept.")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
