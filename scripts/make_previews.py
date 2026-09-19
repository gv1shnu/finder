#!/usr/bin/env python3
"""Generate SVG "terminal" preview cards for the README.

Pure-stdlib, offline, deterministic. Each preview is a small terminal mock that
illustrates one finder flow. Output goes to docs/previews/*.svg (GitHub renders
SVG inline in Markdown). Re-run after changing the sample sessions below.
"""
from __future__ import annotations

import html
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "previews"

# Palette (matches a typical dark terminal).
BG = "#0d1117"
BAR = "#161b22"
FG = "#c9d1d9"
DIM = "#6e7681"
GREEN = "#3fb950"
CYAN = "#39c5cf"
YELLOW = "#d29922"
WHITE = "#f0f6fc"
RED = "#f85149"

FONT = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"
CH = 8.2       # char width at 14px mono
LH = 21        # line height
PAD = 18       # inner padding
TOPBAR = 34    # title-bar height


def color_for(line: str) -> str:
    s = line.lstrip()
    if line.startswith("$ "):
        return WHITE
    if s.startswith("Top ") or s.startswith("─── ") or s.startswith("Task:"):
        return CYAN
    if s.startswith(("1.", "2.", "3.", "4.", "5.")) and "%]" in s:
        return FG
    if s.startswith("Opened ") or s == "Done." or s.startswith("Created "):
        return GREEN
    if "RISKY" in s or s.startswith("This may"):
        return RED
    if s.startswith(("zip ", "touch ", "rm ", "veracrypt", "mkdir", "cp ", "mv ")):
        return YELLOW
    if s.startswith("Run this command?") or s.startswith("Proposed command"):
        return FG
    # description lines are indented ~8 spaces
    if line.startswith("        "):
        return DIM
    return FG


def render_line(line: str, y: int) -> str:
    # Split a leading "$ " prompt so the $ can be green.
    spans = []
    x = PAD
    if line.startswith("$ "):
        spans.append(f'<tspan x="{x}" fill="{GREEN}">$</tspan>')
        rest = line[1:]
        spans.append(f'<tspan fill="{WHITE}">{html.escape(rest)}</tspan>')
    else:
        col = color_for(line)
        # Highlight the [NN%] token in green within result lines.
        if "%]" in line and "[" in line:
            pre, rest = line.split("[", 1)
            pct, post = rest.split("]", 1)
            spans.append(f'<tspan x="{x}" fill="{col}">{html.escape(pre)}</tspan>')
            spans.append(f'<tspan fill="{GREEN}">[{html.escape(pct)}]</tspan>')
            spans.append(f'<tspan fill="{col}">{html.escape(post)}</tspan>')
        else:
            spans.append(f'<tspan x="{x}" fill="{col}">{html.escape(line) or " "}</tspan>')
    return f'<text y="{y}" xml:space="preserve" font-family="{FONT}" font-size="14">{"".join(spans)}</text>'


def build_svg(title: str, lines: list[str]) -> str:
    width = 780
    height = TOPBAR + PAD * 2 + LH * len(lines)
    dots = "".join(
        f'<circle cx="{18 + i*20}" cy="17" r="6" fill="{c}"/>'
        for i, c in enumerate((RED, YELLOW, GREEN))
    )
    body = []
    y = TOPBAR + PAD + 14
    for ln in lines:
        body.append(render_line(ln, y))
        y += LH
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">
  <rect width="{width}" height="{height}" rx="10" fill="{BG}"/>
  <rect width="{width}" height="{TOPBAR}" rx="10" fill="{BAR}"/>
  <rect y="{TOPBAR-10}" width="{width}" height="10" fill="{BAR}"/>
  {dots}
  <text x="{width/2}" y="22" text-anchor="middle" font-family="{FONT}" font-size="12" fill="{DIM}">{html.escape(title)}</text>
  {"".join(body)}
</svg>
'''


SESSIONS = {
    "find-image": ("finder — find an image by content", [
        '$ finder "find me the image which contains kids playing in rain"',
        "",
        "Top image matches for 'kids playing in rain':",
        "",
        "  1. [ 91%] ~/Pictures/2025/monsoon_day.jpg",
        "        Two children in red raincoats splashing in puddles on a wet street.",
        "  2. [ 74%] ~/Pictures/camp/IMG_2231.jpg",
        "        A group of kids under umbrellas during heavy rain in a park.",
    ]),
    "find-video": ("finder — find a video by content", [
        '$ finder "find the video of a sunset over the ocean"',
        "",
        "Top video matches for 'sunset over the ocean':",
        "",
        "  1. [ 88%] ~/Movies/clips/beach_evening.mp4",
        "        Waves rolling onto a sandy shore as the sun sets over the ocean.",
        "  2. [ 70%] ~/Movies/vacation/day3_pier.mp4",
        "        People on a wooden pier at dusk with the sea in the background.",
    ]),
    "find-document": ("finder — find a document by content", [
        '$ finder "find the document containing my expense tracker of 2025"',
        "",
        "Top document matches for 'expense tracker':",
        "",
        "  1. [ 89%] ~/Documents/finance/expenses_2025.xlsx",
        "        [sheet: 2025] Rent Groceries Utilities Transport Savings January...",
        "  2. [ 58%] ~/Documents/finance/tax_notes_2024.pdf",
        "        Deductions and receipts summary for the 2024 filing year.",
    ]),
    "multi-action": ("finder — several actions in one request", [
        '$ finder "find my photoshoot from jan 2026, and open lightroom"',
        "",
        "─── step 1/2: find_image ───",
        "Top image matches for 'photoshoot' (between 2026-01-01 and 2026-01-31):",
        "",
        "  1. [ 84%] ~/Pictures/shoots/2026-01-18_studio/DSC_0142.jpg",
        "        Studio portrait session, softbox lighting, grey backdrop.",
        "",
        "─── step 2/2: open_app ───",
        "Opened Adobe Lightroom.",
    ]),
    "veracrypt": ("finder — create an encrypted VeraCrypt container", [
        '$ finder "create a new veracrypt container with 50gb, ask me for the password"',
        "",
        "About to create a VeraCrypt container:",
        "  path:        ~/finder-container-50gb.hc",
        "  size:        50 GB",
        "  encryption:  AES",
        "  hash:        sha-512",
        "  filesystem:  exFAT",
        "Proceed? (yes/no) yes",
        "",
        "VeraCrypt will now ask you for the password.",
        "Created ~/finder-container-50gb.hc",
    ]),
    "shell-action": ("finder — anything else (propose, confirm, run)", [
        '$ finder "zip all the pdfs in my Downloads into archive.zip"',
        "",
        "Task: zip all PDF files in ~/Downloads into archive.zip",
        "Proposed command (safe):",
        "",
        "    zip -j ~/Downloads/archive.zip ~/Downloads/*.pdf",
        "",
        "  Creates archive.zip containing every PDF in Downloads.",
        "",
        "Run this command? (yes/no) yes",
        "Done.",
    ]),
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (title, lines) in SESSIONS.items():
        svg = build_svg(title, lines)
        (OUT / f"{name}.svg").write_text(svg)
        print(f"wrote {OUT / (name + '.svg')}")


if __name__ == "__main__":
    main()
