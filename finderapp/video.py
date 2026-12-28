"""Extract a representative still frame from a video for captioning.

Videos are indexed by captioning one frame (a cheap, offline proxy for their
visual content). We seek to ~25% of the duration to skip intros/black frames,
falling back to the first frame for very short or unprobeable clips. Uses
ffmpeg from PATH, or the copy that comes with the imageio-ffmpeg package.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def _find_ffmpeg() -> str | None:
    if found := shutil.which("ffmpeg"):
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        return None


FFMPEG = _find_ffmpeg()


def _duration(path: Path) -> float | None:
    """Seconds, read from the summary `ffmpeg -i` prints (so ffprobe isn't needed)."""
    try:
        out = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)],
                             capture_output=True, timeout=20)
    except subprocess.SubprocessError:
        return None
    m = re.search(rb"Duration: (\d+):(\d+):(\d+\.?\d*)", out.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


def extract_frame(path: Path) -> Path | None:
    """Write one JPEG frame to a temp file and return its path (caller deletes)."""
    if FFMPEG is None:
        return None
    seek = 0.0
    dur = _duration(path)
    if dur and dur > 2:
        seek = min(dur * 0.25, dur - 0.5)  # ~25% in, but never past the end
    fd, name = tempfile.mkstemp(prefix="finder_frame_", suffix=".jpg")
    os.close(fd)  # Windows can't delete a file that is still open
    tmp = Path(name)
    try:
        r = subprocess.run(
            [FFMPEG, "-ss", f"{seek:.2f}", "-i", str(path),
             "-frames:v", "1", "-q:v", "3", "-y", str(tmp)],
            capture_output=True, timeout=60,
        )
        if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 0:
            return tmp
    except subprocess.SubprocessError:
        pass
    tmp.unlink(missing_ok=True)
    return None
