"""Use an installed Finder the way a person would. Run by the Installers workflow."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1])
work = Path(tempfile.mkdtemp())
files = work / "files"
files.mkdir()

(files / "expenses.txt").write_text("2025 expense tracker. Rent 12000, groceries 5400, electricity 1800 rupees per month.")
(files / "trip.md").write_text("Packing list for the Himalayan trek: boots, rain jacket, water bottle, torch.")
import imageio_ffmpeg  # noqa: E402

for name, extra in (("clip.mp4", ["-pix_fmt", "yuv420p"]), ("picture.jpg", ["-frames:v", "1"])):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc=duration=4:size=320x240:rate=5", *extra, str(files / name)], check=True)

# the settings the installer wrote, pointed at the test folder
cfg = json.loads((Path.home() / ".finder" / "config.json").read_text())
cfg["scan_dirs"] = [str(files)]
(work / "home").mkdir()
(work / "home" / "config.json").write_text(json.dumps(cfg))
env = dict(os.environ, FINDER_HOME=str(work / "home"))
finder = root / ("finder.bat" if os.name == "nt" else "finder")


def run(*args, stdin=None):
    r = subprocess.run([str(finder), *args], env=env, cwd=work, input=stdin, capture_output=True,
                       text=True, encoding="utf-8", timeout=1500)
    print("$ finder", *args, "\n" + r.stdout + r.stderr, flush=True)
    assert r.returncode == 0, r.returncode
    return r.stdout


run("index")  # Ollama is stopped at this point: finder has to start it
assert "images=1 videos=1 documents=2" in run("status")
assert "expenses.txt" in run("find the document with my 2025 expense tracker", "--top", "1")
out = run("--interactive", stdin="status\nfind the document about packing for a trek\nquit\n")
assert "documents=2" in out and "trip.md" in out
print("ALL GOOD")
