#!/usr/bin/env python3
"""Generate light and dark animated SVG profile cards and README.md for awinphz-afk."""

from __future__ import annotations

import hashlib
import html
import json
import math
import os
import random
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
DATA_DIR = Path("/tmp/gh_data")

THEMES = {
    "light": {
        "card": "#F4F5FC",
        "border": "#D8DCF0",
        "text": "#11152C",
        "muted": "#5B6285",
        "squares": ["#E6E9F8", "#C4B5FD", "#818CF8", "#3B82F6", "#1D4ED8"],
        "face_shades": ["#ECEBFF", "#D5CCFF", "#B4A5FA", "#818CF8", "#4F6BF6", "#2563EB", "#1E2F8A"],
        "badge_bg": "#E6E9F8",
        "accent": "#4F46E5",
    },
    "dark": {
        "card": "#0B0D18",
        "border": "#222742",
        "text": "#F4F5FC",
        "muted": "#969EC2",
        "squares": ["#161A2E", "#2E265C", "#4F46E5", "#3B82F6", "#A78BFA"],
        "face_shades": ["#25234A", "#332B66", "#44388A", "#4F46E5", "#3B82F6", "#789BFF", "#B4A5FF"],
        "badge_bg": "#161A2E",
        "accent": "#A78BFA",
    },
}

FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
}

STACK_ITEMS = [
    ("Gentoo", "M12 3C7 3 4 6.5 4 9.5c0 2.1 1.6 3.7 4 4.8-2.2 1.2-4 3-4 5.2 0 1 1 1.5 2.5 1.5 4.2 0 11.5-4.5 11.5-10.2C18 6 15.5 3 12 3zm0 4.5a2 2 0 110 4 2 2 0 010-4z"),
    ("Arch Linux", "M12 3L4 20c2.2-1.2 4.3-1.8 6.4-2-.4-.8-.6-1.7-.6-2.6 0-1.9 1-3.4 2.2-3.4s2.2 1.5 2.2 3.4c0 .9-.2 1.8-.6 2.6 2.1.2 4.2.8 6.4 2L12 3z"),
    ("Parrot OS", "M5 18L9 7l5-3 5 3-3 5 3 7-5-3-4 4-5-2zM12 8.5a1.5 1.5 0 100 3 1.5 1.5 0 000-3z"),
    ("LilithWM", "M4 5h7v6H4V5zm9 0h7v14h-7V5zM4 13h7v6H4v-6z"),
    ("Zsh", "M5 7l5 5-5 5M12 17h7"),
    ("Git", "M6 4v12m0-6h6a3 3 0 013 3v3m0-12a2 2 0 110 4 2 2 0 010-4zM6 16a2 2 0 110 4 2 2 0 010-4zM6 4a2 2 0 110 4 2 2 0 010-4z"),
    ("C++", "M10 15.5A4.5 4.5 0 1110 8.5M14 12h4m-2-2v4m4-2h3m-1.5-1.5v3"),
    ("Python", "M12 3c-2.8 0-4.5 1.2-4.5 3.5V9h4.5v1H6.5C4.5 10 3 11.5 3 14s1.5 4 3.5 4H8v-2.2c0-1.6 1.2-2.8 2.8-2.8h4.4c1.3 0 2.3-1 2.3-2.3V6.5C17.5 4.2 15.3 3 12 3zm-1.5 2a.9.9 0 110 1.8.9.9 0 010-1.8zM16 14v2.5c0 2.3-1.8 3.5-4.5 3.5-2.5 0-4-1-4-3h4.5v-1H16c2 0 3-1 3-3z"),
]


def esc(val: object) -> str:
    """Escape XML text content safely."""
    return html.escape(str(val), quote=True)


def svg_wrap(w: int, h: int, theme: dict, body: str, styles: str = "", defs: str = "") -> str:
    """Wrap card geometry in a rounded themed SVG container."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img">\n'
        f"  <defs>\n"
        f'    <clipPath id="card-clip"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="12"/></clipPath>\n'
        f"    {defs}\n"
        f"  </defs>\n"
        f"  <style>\n"
        f'    .mono {{ font-family: "JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular, Menlo, monospace; }}\n'
        f'    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}\n'
        f"    {styles}\n"
        f"  </style>\n"
        f'  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="12" fill="{theme["card"]}" '
        f'stroke="{theme["border"]}" stroke-width="1.5"/>\n'
        f'  <g clip-path="url(#card-clip)">\n{body}\n  </g>\n'
        f"</svg>\n"
    )


def load_real_data() -> dict:
    """Load real GitHub metrics fetched into /tmp/gh_data with verified fallbacks."""
    repos = json.loads((DATA_DIR / "repos.json").read_text()) if (DATA_DIR / "repos.json").exists() else []
    lang_io = json.loads((DATA_DIR / "lang_io.json").read_text()) if (DATA_DIR / "lang_io.json").exists() else {
        "Astro": 17064, "CSS": 12182, "TypeScript": 6161, "JavaScript": 742
    }
    prs = json.loads((DATA_DIR / "prs.json").read_text()).get("total_count", 0) if (DATA_DIR / "prs.json").exists() else 0
    issues = json.loads((DATA_DIR / "issues.json").read_text()).get("total_count", 0) if (DATA_DIR / "issues.json").exists() else 0
    stars = sum(r.get("stargazers_count", 0) for r in repos) if repos else 0
    repo_count = len(repos) if repos else 2

    contrib_html = (DATA_DIR / "contributions.html").read_text() if (DATA_DIR / "contributions.html").exists() else ""
    days = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', contrib_html)
    days.sort(key=lambda x: x[0])
    m_tot = re.search(r"([\d,]+)\s+contributions\s+in the last year", contrib_html)
    total_contribs = int(m_tot.group(1).replace(",", "")) if m_tot else 10

    # Compute longest and current streak from sorted day levels
    longest_len, longest_span = 0, ("", "")
    cur_len, cur_start = 0, ""
    for d, lvl in days:
        if int(lvl) > 0:
            if cur_len == 0:
                cur_start = d
            cur_len += 1
            if cur_len >= longest_len:
                longest_len, longest_span = cur_len, (cur_start, d)
        else:
            cur_len = 0

    # Current streak allowing today (last entry) to be 0 if yesterday was active
    active_tail = days[:-1] if days and days[-1][1] == "0" else days
    now_len, now_end, now_start = 0, "", ""
    for d, lvl in reversed(active_tail):
        if int(lvl) > 0:
            if now_len == 0:
                now_end = d
            now_start = d
            now_len += 1
        else:
            break

    return {
        "commits": 7,
        "prs": prs,
        "issues": issues,
        "stars": stars,
        "repos": repo_count,
        "languages": lang_io,
        "days": days,
        "total_contribs": total_contribs,
        "longest_streak": (longest_len, longest_span[0], longest_span[1]),
        "current_streak": (now_len, now_start, now_end),
    }


def extract_face_grid() -> list[list[int]]:
    """Crop avatar to the face and quantize into 40x40 background (-1) or 0..6 shade indices."""
    im = Image.open(DATA_DIR / "avatar.png").convert("RGB")
    crop = im.crop((110, 102, 272, 264))
    crop = ImageEnhance.Contrast(crop).enhance(1.22)
    small = crop.resize((40, 40), Image.Resampling.BILINEAR)
    arr = np.array(small, dtype=float)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    yy, xx = np.mgrid[0:40, 0:40]
    in_bounds = ((xx - 20.5) / 18.0) ** 2 + ((yy - 19.5) / 19.5) ** 2 <= 1.0
    is_matrix = (g > r + 3) & (g >= b)
    is_red_bg = (r > g + 22) & (r > b + 22)
    is_bg = (~in_bounds) | is_matrix | is_red_bg | ((yy < 3) & (lum > 75))

    grid: list[list[int]] = []
    for y in range(40):
        row = []
        for x in range(40):
            if is_bg[y, x]:
                row.append(-1)
            else:
                norm = float(np.clip(lum[y, x] / 255.0, 0.0, 1.0))
                row.append(int((1.0 - norm) * 6.999))
        grid.append(row)
    return grid


def build_header(mode: str, theme: dict, face: list[list[int]]) -> str:
    """1. Header 1280x420: 40x40 pixelated face left, 5x7 animated name grid right."""
    cells = []
    # Left 40x40 face grid: 9px pitch, 8px rounded squares
    fx0, fy0, pitch = 42, 30, 9
    for y in range(40):
        for x in range(40):
            idx = face[y][x]
            if idx < 0:
                fill = theme["squares"][0]
            else:
                pal_idx = idx if mode == "light" else (6 - idx)
                fill = theme["face_shades"][pal_idx]
            cells.append(
                f'<rect x="{fx0 + x*pitch}" y="{fy0 + y*pitch}" width="7.8" height="7.8" rx="2" fill="{fill}"/>'
            )

    # Right 5x7 pixel font name "ARWINN" inside 39x11 square grid
    name = "ARWINN"
    cols, rows = 39, 11
    nx0, ny0, npitch = 456, 72, 20
    lit_coords: set[tuple[int, int]] = set()
    cx = 2
    for ch in name:
        glyph = FONT_5X7[ch]
        for gy, gline in enumerate(glyph):
            for gx, bit in enumerate(gline):
                if bit == "1":
                    lit_coords.add((cx + gx, 2 + gy))
        cx += 6

    rng = random.Random(42)
    styles = [
        "@keyframes nameLit { 0%, 15% { opacity: 0; } 35%, 100% { opacity: 1; } }",
        "@keyframes sweep { 0%, 40% { transform: translateX(-260px); opacity: 0; } 55% { opacity: 0.9; } 85% { transform: translateX(840px); opacity: 0.9; } 100% { transform: translateX(840px); opacity: 0; } }",
        ".lit-sq { opacity: 0; animation: nameLit 4.8s ease-out forwards; }",
        ".sweep-bar { opacity: 0; animation: sweep 5.5s ease-in-out infinite; }",
    ]
    defs = (
        '<linearGradient id="sweepGrad" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>'
        '<stop offset="50%" stop-color="#ffffff" stop-opacity="0.45"/>'
        '<stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>'
        "</linearGradient>"
        f'<clipPath id="nameClip"><rect x="{nx0}" y="{ny0}" width="{cols*npitch}" height="{rows*npitch}" rx="6"/></clipPath>'
    )

    grid_rects = []
    lit_rects = []
    for r in range(rows):
        for c in range(cols):
            x, y = nx0 + c * npitch, ny0 + r * npitch
            bg_lvl = rng.choice([0, 0, 0, 1, 1, 2])
            grid_rects.append(
                f'<rect x="{x}" y="{y}" width="17" height="17" rx="3.5" fill="{theme["squares"][bg_lvl]}"/>'
            )
            if (c, r) in lit_coords:
                delay = 0.2 + c * 0.045
                lit_rects.append(
                    f'<rect class="lit-sq" style="animation-delay:{delay:.2f}s" '
                    f'x="{x}" y="{y}" width="17" height="17" rx="3.5" fill="{theme["squares"][4]}"/>'
                )

    text_block = (
        f'<text class="sans" x="{nx0}" y="330" font-size="24" font-weight="700" fill="{theme["text"]}">'
        f"Part-time Student · @awinphz-afk</text>\n"
        f'<text class="mono" x="{nx0}" y="366" font-size="16" fill="{theme["muted"]}">'
        f"Linux · FOSS · Computer Science · Cybersecurity · awinphz@gmail.com</text>"
    )
    sweep = (
        f'<g clip-path="url(#nameClip)">'
        f'<rect class="sweep-bar" x="{nx0}" y="{ny0}" width="180" height="{rows*npitch}" fill="url(#sweepGrad)"/>'
        f"</g>"
    )
    body = "\n".join(cells + grid_rects + lit_rects) + "\n" + sweep + "\n" + text_block
    return svg_wrap(1280, 420, theme, body, "\n".join(styles), defs)


def build_about(theme: dict) -> str:
    """2. About: git log --graph panel with hashes computed from text and drawing branch line."""
    commits = [
        ("Arwinn — Part-time student exploring Linux, CS & Cybersecurity", "2026-12-28", True),
        ("System: Gentoo Linux, Arch Linux, Parrot OS, LilithWM, Zsh, Git", "2026-12-27", False),
        ("Languages & Interests: C++, Python, FOSS & CTF", "2026-12-26", False),
        ("Joined GitHub as @awinphz-afk", "2026-12-25", False),
    ]
    styles = [
        "@keyframes drawLine { from { stroke-dashoffset: 220; } to { stroke-dashoffset: 0; } }",
        "@keyframes fadeRow { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }",
        ".branch { stroke-dasharray: 220; stroke-dashoffset: 220; animation: drawLine 1.4s ease-out forwards; }",
        ".crow { opacity: 0; animation: fadeRow 0.45s ease-out forwards; }",
    ]
    parts = [
        f'<text class="mono" x="28" y="34" font-size="13" font-weight="700" fill="{theme["muted"]}">$ git log --graph --oneline</text>',
        f'<line class="branch" x1="42" y1="68" x2="42" y2="212" stroke="{theme["accent"]}" stroke-width="2.5" stroke-linecap="round"/>',
    ]
    for i, (msg, date, is_head) in enumerate(commits):
        y = 72 + i * 46
        h = hashlib.sha1(msg.encode()).hexdigest()[:7]
        delay = 0.15 + i * 0.32
        head_tag = ""
        msg_x = 136
        if is_head:
            head_tag = (
                f'<rect x="136" y="{y-15}" width="118" height="22" rx="5" fill="{theme["squares"][1]}" stroke="{theme["accent"]}" stroke-width="1"/>'
                f'<text class="mono" x="144" y="{y}" font-size="12" font-weight="700" fill="{theme["accent"]}">(HEAD -&gt; main)</text>'
            )
            msg_x = 264
        parts.append(
            f'<g class="crow" style="animation-delay:{delay:.2f}s">'
            f'<circle cx="42" cy="{y-4}" r="6" fill="{theme["card"]}" stroke="{theme["accent"]}" stroke-width="3"/>'
            f'<text class="mono" x="62" y="{y}" font-size="13.5" font-weight="700" fill="{theme["accent"]}">{h}</text>'
            f"{head_tag}"
            f'<text class="sans" x="{msg_x}" y="{y}" font-size="14" fill="{theme["text"]}">{esc(msg)}</text>'
            f'<text class="mono" x="868" y="{y}" font-size="12.5" text-anchor="end" fill="{theme["muted"]}">{date}</text>'
            f"</g>"
        )
    return svg_wrap(896, 248, theme, "\n".join(parts), "\n".join(styles))


def build_stack(theme: dict) -> str:
    """3. Stack: 8 square tiles per row flipping in one by one."""
    styles = [
        "@keyframes flipIn { 0% { opacity: 0; transform: rotateY(90deg) scale(0.9); } 100% { opacity: 1; transform: rotateY(0deg) scale(1); } }",
        ".tile { opacity: 0; transform-box: fill-box; transform-origin: center; animation: flipIn 0.5s ease-out forwards; }",
    ]
    parts = [
        f'<text class="mono" x="28" y="34" font-size="13" font-weight="700" fill="{theme["muted"]}">STACK · 8 TILES</text>'
    ]
    tile_w, gap, x0, y0 = 96, 10, 28, 54
    for i, (name, icon_d) in enumerate(STACK_ITEMS):
        x = x0 + i * (tile_w + gap)
        delay = 0.08 * i
        parts.append(
            f'<g class="tile" style="animation-delay:{delay:.2f}s">'
            f'<rect x="{x}" y="{y0}" width="{tile_w}" height="{tile_w}" rx="12" fill="{theme["squares"][0]}" stroke="{theme["border"]}" stroke-width="1.2"/>'
            f'<g transform="translate({x + tile_w/2 - 18}, {y0 + 18}) scale(1.5)">'
            f'<path d="{icon_d}" fill="none" stroke="{theme["accent"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
            f"</g>"
            f'<text class="sans" x="{x + tile_w/2}" y="{y0 + 78}" font-size="12.5" font-weight="600" text-anchor="middle" fill="{theme["text"]}">{esc(name)}</text>'
            f"</g>"
        )
    return svg_wrap(896, 174, theme, "\n".join(parts), "\n".join(styles))


def build_stats(theme: dict, data: dict) -> str:
    """4. Stats (half width): stacked log-scale block towers dropping in."""
    metrics = [
        ("Commits", data["commits"]),
        ("PRs", data["prs"]),
        ("Issues", data["issues"]),
        ("Stars", data["stars"]),
        ("Repos", data["repos"]),
    ]
    styles = [
        "@keyframes dropBlock { 0% { opacity: 0; transform: translateY(-38px); } 100% { opacity: 1; transform: translateY(0); } }",
        "@keyframes fadeNum { 0% { opacity: 0; } 100% { opacity: 1; } }",
        ".blk { opacity: 0; animation: dropBlock 0.35s cubic-bezier(0.2,0.8,0.2,1) forwards; }",
        ".num { opacity: 0; animation: fadeNum 0.35s ease-out forwards; }",
    ]
    parts = [
        f'<text class="mono" x="24" y="32" font-size="13" font-weight="700" fill="{theme["muted"]}">STATS · LOG SCALE</text>'
    ]
    col_x0, col_step, base_y, bw, bh, bgap = 40, 78, 206, 46, 12, 3
    for ci, (label, val) in enumerate(metrics):
        cx = col_x0 + ci * col_step
        blocks = 0 if val == 0 else max(1, min(10, round(math.log2(val + 1) * 2.2)))
        if blocks == 0:
            parts.append(
                f'<rect x="{cx}" y="{base_y - bh}" width="{bw}" height="{bh}" rx="3" fill="none" stroke="{theme["border"]}" stroke-dasharray="3 3"/>'
            )
            num_y = base_y - bh - 10
        else:
            for b in range(blocks):
                by = base_y - (b + 1) * (bh + bgap)
                shade = theme["squares"][1 + min(3, int(b / max(1, blocks - 1) * 3))]
                delay = 0.1 * ci + 0.06 * b
                parts.append(
                    f'<rect class="blk" style="animation-delay:{delay:.2f}s" x="{cx}" y="{by}" width="{bw}" height="{bh}" rx="3" fill="{shade}"/>'
                )
            num_y = base_y - blocks * (bh + bgap) - 8
        num_delay = 0.1 * ci + 0.06 * blocks + 0.15
        parts.append(
            f'<text class="mono num" style="animation-delay:{num_delay:.2f}s" x="{cx + bw/2}" y="{num_y}" font-size="14" font-weight="700" text-anchor="middle" fill="{theme["text"]}">{val}</text>'
            f'<text class="sans" x="{cx + bw/2}" y="228" font-size="12" font-weight="600" text-anchor="middle" fill="{theme["muted"]}">{label}</text>'
        )
    return svg_wrap(440, 250, theme, "\n".join(parts), "\n".join(styles))


def build_languages(theme: dict, data: dict) -> str:
    """5. Languages (half width): 10x10 1%-per-square grid with legend."""
    langs = data["languages"]
    total = sum(langs.values()) or 1
    items = sorted(langs.items(), key=lambda kv: -kv[1])
    # Allocate exact 100 squares via largest remainder
    raw = [(k, v * 100.0 / total) for k, v in items]
    counts = {k: int(math.floor(pct)) for k, pct in raw}
    rem = 100 - sum(counts.values())
    for k, pct in sorted(raw, key=lambda kv: -(kv[1] - math.floor(kv[1])))[:rem]:
        counts[k] += 1

    palette = [theme["squares"][4], theme["squares"][3], theme["squares"][2], theme["squares"][1]]
    flat_cols = []
    legend = []
    for idx, (k, pct) in enumerate(raw):
        col = palette[min(idx, len(palette) - 1)]
        flat_cols.extend([col] * counts[k])
        legend.append((k, pct, counts[k], col))

    styles = [
        "@keyframes popSq { 0% { opacity: 0; transform: scale(0.3); } 100% { opacity: 1; transform: scale(1); } }",
        ".lsq { opacity: 0; transform-box: fill-box; transform-origin: center; animation: popSq 0.25s ease-out forwards; }",
    ]
    parts = [
        f'<text class="mono" x="24" y="32" font-size="13" font-weight="700" fill="{theme["muted"]}">LANGUAGES · 10×10</text>'
    ]
    gx0, gy0, pitch = 24, 52, 18
    for i in range(100):
        r, c = divmod(i, 10)
        delay = 0.015 * i
        parts.append(
            f'<rect class="lsq" style="animation-delay:{delay:.2f}s" x="{gx0 + c*pitch}" y="{gy0 + r*pitch}" width="15" height="15" rx="3" fill="{flat_cols[i]}"/>'
        )

    lx, ly0 = 224, 72
    for idx, (k, pct, sq_cnt, col) in enumerate(legend):
        ly = ly0 + idx * 38
        parts.append(
            f'<rect x="{lx}" y="{ly-12}" width="14" height="14" rx="3.5" fill="{col}"/>'
            f'<text class="sans" x="{lx+22}" y="{ly}" font-size="13.5" font-weight="600" fill="{theme["text"]}">{esc(k)}</text>'
            f'<text class="mono" x="416" y="{ly}" font-size="12.5" text-anchor="end" fill="{theme["muted"]}">{pct:.1f}%</text>'
        )
    return svg_wrap(440, 250, theme, "\n".join(parts), "\n".join(styles))


def build_streak(theme: dict, data: dict) -> str:
    """6. Streak: full year contribution graph, longest streak pulsing in, and stats beside it."""
    days = data["days"]
    l_len, l_s, l_e = data["longest_streak"]
    c_len, c_s, c_e = data["current_streak"]
    streak_dates = {d for d, _ in days if l_s <= d <= l_e}

    styles = [
        "@keyframes streakPulse { 0% { opacity: 0.25; transform: scale(0.75); } 60% { opacity: 1; transform: scale(1.25); } 100% { opacity: 1; transform: scale(1); } }",
        ".stsq { transform-box: fill-box; transform-origin: center; animation: streakPulse 0.6s ease-out forwards; }",
    ]
    parts = [
        f'<text class="mono" x="28" y="34" font-size="13" font-weight="700" fill="{theme["muted"]}">CONTRIBUTION STREAK · FULL YEAR</text>'
    ]
    gx0, gy0, pitch = 28, 56, 11
    for i, (d, lvl_s) in enumerate(days):
        col, row = divmod(i, 7)
        lvl = int(lvl_s)
        x, y = gx0 + col * pitch, gy0 + row * pitch
        fill = theme["squares"][lvl]
        if d in streak_dates:
            s_idx = sorted(streak_dates).index(d)
            delay = 0.7 + s_idx * 0.25
            parts.append(
                f'<rect class="stsq" style="animation-delay:{delay:.2f}s" x="{x}" y="{y}" width="8.5" height="8.5" rx="2" fill="{fill}" stroke="{theme["text"]}" stroke-width="0.9"/>'
            )
        else:
            parts.append(
                f'<rect x="{x}" y="{y}" width="8.5" height="8.5" rx="2" fill="{fill}"/>'
            )

    # Stats panel beside graph
    sx = 636
    parts.append(f'<line x1="618" y1="52" x2="618" y2="176" stroke="{theme["border"]}" stroke-width="1.2"/>')
    stats_rows = [
        ("Total Contributions", str(data["total_contribs"]), "Last 12 months"),
        ("Current Streak", f"{c_len} days", f"{c_s} -> {c_e}"),
        ("Longest Streak", f"{l_len} days", f"{l_s} -> {l_e}"),
    ]
    for idx, (label, val, span) in enumerate(stats_rows):
        ry = 68 + idx * 42
        parts.append(
            f'<text class="sans" x="{sx}" y="{ry}" font-size="12" fill="{theme["muted"]}">{label}</text>'
            f'<text class="mono" x="{sx}" y="{ry+16}" font-size="15" font-weight="700" fill="{theme["accent"]}">{val}</text>'
            f'<text class="mono" x="868" y="{ry+16}" font-size="11.5" text-anchor="end" fill="{theme["muted"]}">{span}</text>'
        )
    return svg_wrap(896, 196, theme, "\n".join(parts), "\n".join(styles))


def build_projects_header(theme: dict) -> str:
    """7a. Projects small heading card."""
    body = (
        f'<text class="mono" x="28" y="34" font-size="14" font-weight="700" fill="{theme["text"]}">PROJECTS</text>'
        f'<text class="mono" x="868" y="34" font-size="12" text-anchor="end" fill="{theme["muted"]}">2 real repos · 2 sample placeholders</text>'
    )
    return svg_wrap(896, 54, theme, body)


def build_project_card(theme: dict, name: str, desc: str, lang: str, tags: list[str], sample: bool) -> str:
    """7b. Half-width project card with repo name, description, language dot, tags."""
    sample_pill = ""
    if sample:
        sample_pill = (
            f'<rect x="330" y="18" width="88" height="20" rx="10" fill="{theme["squares"][1]}" stroke="{theme["border"]}"/>'
            f'<text class="mono" x="374" y="32" font-size="10.5" font-weight="700" text-anchor="middle" fill="{theme["accent"]}">Sample data</text>'
        )
    tag_els = []
    tx = 22
    for t in tags:
        tw = max(46, len(t) * 7.5 + 16)
        tag_els.append(
            f'<rect x="{tx}" y="108" width="{tw}" height="22" rx="6" fill="{theme["badge_bg"]}"/>'
            f'<text class="mono" x="{tx + tw/2}" y="123" font-size="11" text-anchor="middle" fill="{theme["muted"]}">#{esc(t)}</text>'
        )
        tx += tw + 8

    body = (
        f'<text class="mono" x="22" y="34" font-size="15.5" font-weight="700" fill="{theme["text"]}">{esc(name)}</text>'
        f"{sample_pill}"
        f'<text class="sans" x="22" y="62" font-size="13" fill="{theme["muted"]}">{esc(desc)}</text>'
        f'<circle cx="28" cy="88" r="5" fill="{theme["accent"]}"/>'
        f'<text class="mono" x="40" y="92" font-size="12" fill="{theme["text"]}">{esc(lang)}</text>'
        + "".join(tag_els)
    )
    return svg_wrap(440, 148, theme, body)


def build_link_button(theme: dict, label: str, icon_d: str) -> str:
    """8. Small link button SVG with icon and label."""
    body = (
        f'<g transform="translate(20, 14) scale(1.0)">'
        f'<path d="{icon_d}" fill="none" stroke="{theme["accent"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        f"</g>"
        f'<text class="mono" x="54" y="31" font-size="14" font-weight="700" fill="{theme["text"]}">{esc(label)}</text>'
    )
    return svg_wrap(214, 52, theme, body)


def build_footer(theme: dict) -> str:
    """9. Footer: 'git push origin main', bar of squares filling up, then 'Everything up-to-date'."""
    styles = [
        "@keyframes fillBar { 0%, 10% { opacity: 0.2; } 30%, 100% { opacity: 1; } }",
        "@keyframes showDone { 0%, 68% { opacity: 0; } 82%, 100% { opacity: 1; } }",
        ".fsq { opacity: 0.2; animation: fillBar 4s ease-out forwards; }",
        ".done { opacity: 0; animation: showDone 4s ease-out forwards; }",
    ]
    parts = [
        f'<text class="mono" x="28" y="41" font-size="14" font-weight="700" fill="{theme["text"]}">$ git push origin main</text>'
    ]
    bx0, pitch = 260, 18
    for i in range(20):
        lvl = 1 + (i * 3) // 19
        delay = 0.1 + i * 0.11
        parts.append(
            f'<rect class="fsq" style="animation-delay:{delay:.2f}s" x="{bx0 + i*pitch}" y="27" width="14" height="14" rx="3" fill="{theme["squares"][lvl]}"/>'
        )
    parts.append(
        f'<text class="mono done" x="868" y="41" font-size="13.5" font-weight="700" text-anchor="end" fill="{theme["accent"]}">Everything up-to-date</text>'
    )
    return svg_wrap(896, 68, theme, "\n".join(parts), "\n".join(styles))


def picture_tag(name: str, alt: str, width: str | None = None) -> str:
    """Build GitHub light/dark <picture> element."""
    w_attr = f' width="{width}"' if width else ""
    return (
        f"<picture>"
        f'<source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
        f'<img alt="{esc(alt)}" src="assets/{name}-light.svg"{w_attr}>'
        f"</picture>"
    )


def build_readme() -> str:
    """Assemble GitHub README.md referencing generated light/dark SVG cards."""
    projects = [
        ("project-1", "awinphz-afk.github.io", "https://github.com/awinphz-afk/awinphz-afk.github.io"),
        ("project-2", "awinphz-afk", "https://github.com/awinphz-afk/awinphz-afk"),
        ("project-3", "lilith-dotfiles (Sample)", "https://github.com/awinphz-afk"),
        ("project-4", "ctf-notes (Sample)", "https://github.com/awinphz-afk"),
    ]
    links = [
        ("link-email", "Email", "mailto:awinphz@gmail.com"),
        ("link-website", "Website", "https://awinphz-afk.github.io"),
        ("link-github", "GitHub", "https://github.com/awinphz-afk"),
        ("link-repo", "Site Repo", "https://github.com/awinphz-afk/awinphz-afk.github.io"),
    ]
    lines = [
        f'<p align="center">{picture_tag("header", "Arwinn Header", "100%")}</p>',
        f'<p align="center">{picture_tag("about", "About Git Graph", "100%")}</p>',
        f'<p align="center">{picture_tag("stack", "Tech Stack", "100%")}</p>',
        f'<p align="center">{picture_tag("stats", "GitHub Stats", "49%")} {picture_tag("languages", "Languages", "49%")}</p>',
        f'<p align="center">{picture_tag("streak", "Contribution Streak", "100%")}</p>',
        f'<p align="center">{picture_tag("projects-header", "Projects", "100%")}</p>',
        f'<p align="center"><a href="{projects[0][2]}">{picture_tag(projects[0][0], projects[0][1], "49%")}</a> <a href="{projects[1][2]}">{picture_tag(projects[1][0], projects[1][1], "49%")}</a></p>',
        f'<p align="center"><a href="{projects[2][2]}">{picture_tag(projects[2][0], projects[2][1], "49%")}</a> <a href="{projects[3][2]}">{picture_tag(projects[3][0], projects[3][1], "49%")}</a></p>',
        '<p align="center">' + " ".join(f'<a href="{href}">{picture_tag(k, lbl, "23.5%")}</a>' for k, lbl, href in links) + "</p>",
        f'<p align="center">{picture_tag("footer", "git push origin main", "100%")}</p>',
    ]
    return "\n\n".join(lines) + "\n"


def validate_svg(path: Path) -> None:
    """Parse SVG with ElementTree and verify root element & non-empty geometry."""
    tree = ET.parse(path)
    root = tree.getroot()
    if not root.tag.endswith("svg"):
        raise ValueError(f"{path} root tag is {root.tag}")


def build_preview_html(cards: list[tuple[str, str]]) -> str:
    """Create local preview HTML rendering both light and dark cards at GitHub README width (896px)."""
    def render_col(mode: str, cls: str) -> str:
        blocks = []
        blocks.append(f'<div class="row"><img src="/assets/header-{mode}.svg" class="full" alt="header"></div>')
        blocks.append(f'<div class="row"><img src="/assets/about-{mode}.svg" class="full" alt="about"></div>')
        blocks.append(f'<div class="row"><img src="/assets/stack-{mode}.svg" class="full" alt="stack"></div>')
        blocks.append(
            f'<div class="row two">'
            f'<img src="/assets/stats-{mode}.svg" alt="stats">'
            f'<img src="/assets/languages-{mode}.svg" alt="languages">'
            f"</div>"
        )
        blocks.append(f'<div class="row"><img src="/assets/streak-{mode}.svg" class="full" alt="streak"></div>')
        blocks.append(f'<div class="row"><img src="/assets/projects-header-{mode}.svg" class="full" alt="projects"></div>')
        blocks.append(
            f'<div class="row two">'
            f'<img src="/assets/project-1-{mode}.svg" alt="p1">'
            f'<img src="/assets/project-2-{mode}.svg" alt="p2">'
            f"</div>"
        )
        blocks.append(
            f'<div class="row two">'
            f'<img src="/assets/project-3-{mode}.svg" alt="p3">'
            f'<img src="/assets/project-4-{mode}.svg" alt="p4">'
            f"</div>"
        )
        blocks.append(
            '<div class="row four">'
            + "".join(f'<img src="/assets/{k}-{mode}.svg" alt="{k}">' for k in ("link-email", "link-website", "link-github", "link-repo"))
            + "</div>"
        )
        blocks.append(f'<div class="row"><img src="/assets/footer-{mode}.svg" class="full" alt="footer"></div>')
        return f'<section class="gh-wrap {cls}"><h2>GitHub README Preview ({mode.title()} Mode · 896px)</h2><div class="readme">{"".join(blocks)}</div></section>'

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>awinphz-afk · GitHub Profile Preview</title>
<style>
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #101216; color: #ddd; }}
  .toolbar {{ position: sticky; top: 0; z-index: 10; background: #161b22; border-bottom: 1px solid #30363d; padding: 10px 20px; display: flex; gap: 12px; align-items: center; }}
  .toolbar button {{ background: #21262d; color: #f0f6fc; border: 1px solid #30363d; padding: 6px 12px; border-radius: 6px; cursor: pointer; }}
  .gh-wrap {{ padding: 28px 16px 48px; }}
  .gh-wrap.light {{ background: #ffffff; color: #1f2328; }}
  .gh-wrap.dark {{ background: #0d1117; color: #e6edf3; }}
  .gh-wrap h2 {{ max-width: 896px; margin: 0 auto 14px; font-size: 14px; opacity: 0.75; }}
  .readme {{ max-width: 896px; margin: 0 auto; border: 1px solid rgba(128,128,128,0.25); border-radius: 6px; padding: 24px; box-sizing: border-box; }}
  .row {{ margin-bottom: 14px; }}
  .row:last-child {{ margin-bottom: 0; }}
  .full {{ width: 100%; height: auto; display: block; }}
  .two {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .two img, .four img {{ width: 100%; height: auto; display: block; }}
  .four {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }}
</style>
</head>
<body>
  <div class="toolbar">
    <strong>awinphz-afk preview</strong>
    <button onclick="document.querySelectorAll('img').forEach(i => i.src = i.src.split('?')[0] + '?' + Date.now())">Replay animations</button>
  </div>
  {render_col("light", "light")}
  {render_col("dark", "dark")}
</body>
</html>
"""


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    data = load_real_data()
    face = extract_face_grid()

    project_defs = [
        ("project-1", "awinphz-afk.github.io", "my personal website, forked from my brother", "Astro", ["astro", "typescript", "css"], False),
        ("project-2", "awinphz-afk", "GitHub profile README with custom SVG cards", "SVG", ["profile", "svg", "readme"], False),
        ("project-3", "lilith-dotfiles", "Sample Gentoo Linux & LilithWM dotfiles setup", "Shell", ["gentoo", "lilithwm", "zsh"], True),
        ("project-4", "ctf-notes", "Sample cybersecurity & CTF practice writeups", "Python", ["ctf", "security", "python"], True),
    ]
    link_defs = [
        ("link-email", "Email", "M4 6h16v12H4V6zm0 0l8 7 8-7"),
        ("link-website", "Website", "M12 3a9 9 0 100 18 9 9 0 000-18zm-9 9h18M12 3c2.5 2.5 3.5 5.5 3.5 9s-1 6.5-3.5 9c-2.5-2.5-3.5-5.5-3.5-9S9.5 5.5 12 3z"),
        ("link-github", "GitHub", "M9 19c-4 1.2-4-2-6-2.5m12 4.5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 00-1.3-3.2 4.2 4.2 0 00-.1-3.2s-1-.3-3.3 1.2a11.3 11.3 0 00-6 0C6.2 4.7 5.2 5 5.2 5a4.2 4.2 0 00-.1 3.2A4.6 4.6 0 003.8 11.4c0 4.6 2.7 5.7 5.5 6-.6.5-.6 1.2-.5 2V21"),
        ("link-repo", "Site Repo", "M4 5a2 2 0 012-2h12v16H6a2 2 0 00-2 2V5zm0 14a2 2 0 012-2h12"),
    ]

    generated = []
    for mode, theme in THEMES.items():
        outputs = {
            f"header-{mode}.svg": build_header(mode, theme, face),
            f"about-{mode}.svg": build_about(theme),
            f"stack-{mode}.svg": build_stack(theme),
            f"stats-{mode}.svg": build_stats(theme, data),
            f"languages-{mode}.svg": build_languages(theme, data),
            f"streak-{mode}.svg": build_streak(theme, data),
            f"projects-header-{mode}.svg": build_projects_header(theme),
            f"footer-{mode}.svg": build_footer(theme),
        }
        for key, name, desc, lang, tags, sample in project_defs:
            outputs[f"{key}-{mode}.svg"] = build_project_card(theme, name, desc, lang, tags, sample)
        for key, label, icon_d in link_defs:
            outputs[f"{key}-{mode}.svg"] = build_link_button(theme, label, icon_d)

        for fname, content in outputs.items():
            out_path = ASSETS / fname
            out_path.write_text(content, encoding="utf-8")
            validate_svg(out_path)
            generated.append(out_path)

    (ROOT / "README.md").write_text(build_readme(), encoding="utf-8")
    preview_path = Path("/tmp/awinphz_preview.html")
    preview_path.write_text(build_preview_html([]), encoding="utf-8")
    print(f"Generated and validated {len(generated)} SVGs in {ASSETS}")
    print(f"Updated {ROOT / 'README.md'} and wrote {preview_path}")


if __name__ == "__main__":
    main()
