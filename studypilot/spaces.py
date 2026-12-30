"""Private folders for the visitors of a public site, named by a long random code."""

from __future__ import annotations

import os
import re
import secrets
import shutil
import time
from pathlib import Path

KEEP_DAYS = 7
_CODE = re.compile(r"[A-Za-z0-9_-]{16,40}")


def open_space(root: Path, code: str) -> Path:
    """The folder for this code, or a new one if the server never gave out that code.

    Made-up codes are refused, so nobody can pick an easy one that others could guess.
    The pattern also blocks tricks such as "../other".
    """
    folder = root / code
    if not _CODE.fullmatch(code) or not folder.is_dir():
        folder = root / secrets.token_urlsafe(16)
        folder.mkdir(parents=True)
    os.utime(folder)  # remember when it was last used
    return folder


def remove_old_spaces(root: Path, now: float | None = None) -> int:
    """Delete spaces nobody has opened for a week. Returns how many."""
    oldest = (time.time() if now is None else now) - KEEP_DAYS * 24 * 3600
    if not root.is_dir():
        return 0
    old = [folder for folder in root.iterdir()
           if folder.is_dir() and _CODE.fullmatch(folder.name) and folder.stat().st_mtime < oldest]
    for folder in old:
        shutil.rmtree(folder, ignore_errors=True)
    return len(old)
