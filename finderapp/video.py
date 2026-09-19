"""Extract a representative still frame from a video for captioning.

Videos are indexed by captioning one frame (a cheap, offline proxy for their
visual content). We seek to ~25% of the duration to skip intros/black frames,
falling back to the first frame for very short or unprobeable clips. Requires
ffmpeg/ffprobe on PATH.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

HAVE_FFMPEG = shutil.which("ffmpeg") is not None
HAVE_FFPROBE = shutil.which("ffprobe") is not None


def _duration(path: Path) -> float | None:
    if not HAVE_FFPROBE:
        return None
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=20,
        )
        return float(out.stdout.strip())
    except (ValueError, subprocess.SubprocessError):
        return None


def extract_frame(path: Path) -> Path | None:
    """Write one JPEG frame to a temp file and return its path (caller deletes)."""
    if not HAVE_FFMPEG:
        return None
    seek = 0.0
    dur = _duration(path)
    if dur and dur > 2:
        seek = min(dur * 0.25, dur - 0.5)  # ~25% in, but never past the end
    tmp = Path(tempfile.mkstemp(prefix="finder_frame_", suffix=".jpg")[1])
    try:
        r = subprocess.run(
            ["ffmpeg", "-ss", f"{seek:.2f}", "-i", str(path),
             "-frames:v", "1", "-q:v", "3", "-y", str(tmp)],
            capture_output=True, timeout=60,
        )
        if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 0:
            return tmp
    except subprocess.SubprocessError:
        pass
    tmp.unlink(missing_ok=True)
    return None
