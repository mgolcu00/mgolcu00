"""Builds the profile images in assets/: light and dark SVG for each block.

Text is drawn as outlines (Anybody, OFL) so it renders the same everywhere.
Star counts come from the GitHub API when GITHUB_TOKEN is set, else from the last build.

    pip install fonttools brotli uharfbuzz
    python tools/build.py
"""

import io
import json
import os
import urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
STATE = ROOT / "tools" / "stars.json"

_woff = TTFont(ROOT / "tools" / "fonts" / "Anybody.woff2")
_woff.flavor = None
_buf = io.BytesIO()
_woff.save(_buf)
FACE = hb.Face(hb.Blob(_buf.getvalue()))
UPEM = FACE.upem

THEMES = {
    "light": dict(ink="#17202B", muted="#5D6878", rule="#C9D1DC", fill="#2B54D9", soft="#DCE4FB", faint="#EEF1F5"),
    "dark": dict(ink="#E7ECF3", muted="#8C97A8", rule="#3A4555", fill="#7A97FF", soft="#22305A", faint="#1A212C"),
}

W = 880  # viewBox width; GitHub scales it to the column


# ---------- text as outlines ----------

def text(s, x, y, size, color, wght=400, wdth=100, anchor="start", track=0):
    """Returns (svg, width). y is the baseline."""
    font = hb.Font(FACE)
    font.set_variations({"wght": wght, "wdth": wdth})
    buf = hb.Buffer()
    buf.add_str(s)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    scale = size / UPEM
    adv = sum(p.x_advance for p in buf.glyph_positions) * scale + track * (len(s) - 1)
    if anchor == "end":
        x -= adv
    elif anchor == "middle":
        x -= adv / 2
    pen_x = 0.0
    paths = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        sp = SVGPathPen(None, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        tp = TransformPen(sp, (scale, 0, 0, -scale, x + pen_x + pos.x_offset * scale, y - pos.y_offset * scale))
        font.draw_glyph_with_pen(info.codepoint, tp)
        d = sp.getCommands()
        if d:
            paths.append(d)
        pen_x += pos.x_advance * scale + track
    return f'<path fill="{color}" d="{" ".join(paths)}"/>', adv


def fit(s, x, y, size, color, maxw, wght=400, wdth=100, **kw):
    """Like text(), but narrows the width axis until the line fits in maxw."""
    while True:
        t, w = text(s, x, y, size, color, wght=wght, wdth=wdth, **kw)
        if w <= maxw or wdth <= 60:
            return t, w
        wdth -= 2


def svg(height, body, title):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img">'
        f"<title>{title}</title>"
        f"{body}</svg>"
    )


def write(name, height, build, title):
    for theme, c in THEMES.items():
        (ASSETS / f"{name}-{theme}.svg").write_text(svg(height, build(c), title))


def hatch(id_, color):
    return (
        f'<defs><pattern id="{id_}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<line x1="0" y1="0" x2="0" y2="6" stroke="{color}" stroke-width="2"/></pattern></defs>'
    )


# ---------- stars ----------

def stars():
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    token = os.environ.get("GITHUB_TOKEN")
    for repo in ("mgolcu00/freeimage-local", "mgolcu00/rigbrew", "mgolcu00/pqmsg", "mgolcu00/askzip", "alexturkey/VideoTurko"):
        try:
            req = urllib.request.Request(f"https://api.github.com/repos/{repo}")
            if token:
                req.add_header("Authorization", f"Bearer {token}")
            with urllib.request.urlopen(req, timeout=10) as r:
                state[repo] = json.load(r)["stargazers_count"]
        except Exception:
            pass
    STATE.write_text(json.dumps(state, indent=2) + "\n")
    return state


def count(n):
    return f"{n:,} star" + ("" if n == 1 else "s")


# ---------- blocks ----------

def hero(c):
    out = []
    t, _ = text("Mert Gölcü", 0, 78, 76, c["ink"], wght=820, wdth=128, track=-1)
    out.append(t)
    lines = [
        "I make big AI models run on small machines,",
        "and build messaging that stays private after quantum computers.",
    ]
    for i, line in enumerate(lines):
        t, _ = text(line, 2, 132 + i * 32, 23, c["ink"], wght=400, wdth=96)
        out.append(t)
    t, _ = text("Founder and engineer. iOS, Android, Rust, web.", 2, 212, 16, c["muted"], wght=420, wdth=100)
    out.append(t)
    return "".join(out)


def left(c, name, lines, meta):
    """Project title, two description lines, a muted meta line."""
    out = []
    t, _ = fit(name, 0, 34, 27, c["ink"], X0 - 36, wght=720, wdth=118)
    out.append(t)
    for i, line in enumerate(lines):
        t, _ = text(line, 0, 66 + i * 22, 15.5, c["ink"], wght=400, wdth=98)
        out.append(t)
    t, _ = text(meta, 0, 66 + len(lines) * 22 + 10, 13.5, c["muted"], wght=460, wdth=100)
    out.append(t)
    return "".join(out)


X0 = 420  # diagrams start here
GB = 42  # px per GB, shared by the memory diagrams so the bars compare honestly


def figure(c, big, caption, x, y):
    """A large figure with its caption set after it on the same baseline."""
    t1, w = text(big, x, y, 30, c["ink"], wght=720, wdth=112)
    t2, _ = text(caption, x + w + 12, y, 13.5, c["muted"], wght=440)
    return t1 + t2


def freeimage(c, s):
    out = [hatch("h", c["rule"])]
    out.append(left(c, "freeimage-local",
                    ["Z-Image Turbo at full speed on a 6 GB", "laptop GPU. The engine behind freeimage.dev."],
                    f"{count(s.get('mgolcu00/freeimage-local', 0))}    MIT"))
    vram = 6 * GB
    weights = 10.5 * GB
    y = 46
    out.append(f'<rect x="{X0}" y="{y}" width="{weights}" height="26" fill="url(#h)"/>')
    out.append(f'<rect x="{X0}" y="{y}" width="{vram}" height="26" fill="{c["fill"]}"/>')
    out.append(f'<rect x="{X0 - 4}" y="{y - 10}" width="{vram + 8}" height="46" fill="none" stroke="{c["ink"]}" stroke-width="1.5"/>')
    t, _ = text("6 GB of VRAM", X0 - 4, y - 18, 13.5, c["ink"], wght=560)
    out.append(t)
    t, _ = text("10.5 GB of weights, streamed from RAM", X0 + weights, y - 18, 13.5, c["muted"], wght=440, anchor="end")
    out.append(t)
    out.append(figure(c, "12.6 s", "per 1024² image, RTX 3060 Laptop", X0, y + 72))
    return "".join(out)


def videoturko(c, s):
    out = []
    out.append(left(c, "VideoTurko",
                    ["Text-to-video with sound on a 2016", "graphics card. Contributor."],
                    f"{count(s.get('alexturkey/VideoTurko', 0))}    MIT"))
    cap = 4 * GB
    used = 3777 / 1024 * GB
    y = 46
    out.append(f'<rect x="{X0}" y="{y}" width="{cap}" height="26" fill="{c["faint"]}"/>')
    out.append(f'<rect x="{X0}" y="{y}" width="{used:.1f}" height="26" fill="{c["fill"]}"/>')
    out.append(f'<rect x="{X0 - 4}" y="{y - 10}" width="{cap + 8}" height="46" fill="none" stroke="{c["ink"]}" stroke-width="1.5"/>')
    t, _ = text("4 GB of VRAM, GTX 1050 Ti", X0 - 4, y - 18, 13.5, c["ink"], wght=560)
    out.append(t)
    t, _ = text("3.7 GB peak", X0 + cap + 16, y + 18, 13.5, c["muted"], wght=440)
    out.append(t)
    out.append(figure(c, "209 frames", "8.7 seconds of video in one pass", X0, y + 72))
    return "".join(out)


def rigbrew(c, s):
    out = [hatch("r", c["rule"])]
    out.append(left(c, "rigbrew",
                    ["Reads your Mac and runs the open models", "that fit it: chat, pictures, voice, video."],
                    f"{count(s.get('mgolcu00/rigbrew', 0))}    Apache-2.0    Rust"))
    frame = 270
    y = 34
    # versions of one model, heaviest first: the lightest one that passes the quality bar wins
    bars = [(1.34, "too big", "x"), (1.1, "too big", "x"), (0.76, "picked", "ok"), (0.5, "not good enough", "low")]
    for i, (frac, label, kind) in enumerate(bars):
        yy = y + i * 19
        w = frame * frac
        if kind == "ok":
            out.append(f'<rect x="{X0}" y="{yy}" width="{w:.1f}" height="12" fill="{c["fill"]}"/>')
        elif kind == "x":
            out.append(f'<rect x="{X0}" y="{yy}" width="{w:.1f}" height="12" fill="url(#r)"/>')
        else:
            out.append(f'<rect x="{X0 + .5}" y="{yy + .5}" width="{w - 1:.1f}" height="11" fill="none" stroke="{c["muted"]}"/>')
        t, _ = text(label, X0 + w + 10, yy + 11, 12.5, c["ink"] if kind == "ok" else c["muted"], wght=600 if kind == "ok" else 430)
        out.append(t)
    out.append(f'<line x1="{X0 + frame}" y1="{y - 12}" x2="{X0 + frame}" y2="{y + 4 * 19 + 2}" stroke="{c["ink"]}" stroke-width="1.5"/>')
    t, _ = text("what your Mac can spare", X0 + frame - 6, y - 18, 13.5, c["ink"], wght=560, anchor="end")
    out.append(t)
    t, _ = text("Every version is measured against the original before it ships.", X0, y + 4 * 19 + 26, 13.5, c["muted"], wght=440)
    out.append(t)
    return "".join(out)


def pqmsg(c, s):
    out = []
    out.append(left(c, "pqmsg",
                    ["Post-quantum messaging you run yourself.", "Curves, lattices and codes in every session."],
                    f"{count(s.get('mgolcu00/pqmsg', 0))}    MIT or Apache-2.0    Rust"))
    mb = 40  # px per MB
    y = 30
    rows = [(1.2, "pqmsgd, one static binary, 1.2 MB", True), (5.0, "Docker image with the demo, 5 MB", False)]
    for i, (size, label, solid) in enumerate(rows):
        yy = y + i * 24
        w = size * mb
        if solid:
            out.append(f'<rect x="{X0}" y="{yy}" width="{w:.1f}" height="14" fill="{c["fill"]}"/>')
        else:
            out.append(f'<rect x="{X0 + .75}" y="{yy + .75}" width="{w - 1.5:.1f}" height="12.5" fill="none" stroke="{c["ink"]}" stroke-width="1.5"/>')
        t, _ = text(label, X0 + w + 12, yy + 12, 13.5, c["ink"] if solid else c["muted"], wght=560 if solid else 440)
        out.append(t)
    out.append(figure(c, "10,000", "messages a second, end to end, one laptop", X0, y + 92))
    return "".join(out)


def askzip(c, s):
    out = []
    out.append(left(c, "askzip",
                    ["A folder in one file, smaller than a zip,", "that answers questions without unpacking."],
                    f"{count(s.get('mgolcu00/askzip', 0))}    MIT or Apache-2.0    Rust"))
    px = 230 / 6.13  # px per MB, zip fills 230
    y = 30
    t, _ = text("zip -9", X0, y + 12, 13.5, c["muted"], wght=440)
    out.append(t)
    out.append(f'<rect x="{X0 + 70}" y="{y}" width="{6.13 * px:.1f}" height="14" fill="{c["rule"]}"/>')
    t, _ = text("6.1 MB", X0 + 70 + 6.13 * px + 10, y + 12, 13.5, c["muted"], wght=440)
    out.append(t)
    y += 24
    t, _ = text("askzip", X0, y + 12, 13.5, c["ink"], wght=600)
    out.append(t)
    out.append(f'<rect x="{X0 + 70}" y="{y}" width="{3.85 * px - 1.5:.1f}" height="14" fill="{c["fill"]}"/>')
    out.append(f'<rect x="{X0 + 70 + 3.85 * px:.1f}" y="{y}" width="{1.77 * px:.1f}" height="14" fill="{c["soft"]}"/>')
    t, _ = text("5.6 MB, searchable", X0 + 70 + 5.62 * px + 10, y + 12, 13.5, c["ink"], wght=560)
    out.append(t)
    out.append(figure(c, "93%", "of questions answered in the top 5, offline", X0, y + 68))
    return "".join(out)


def quantum(c, s):
    out = []
    out.append(left(c, "Post-quantum messaging",
                    ["Hybrid key agreement (X25519 and ML-KEM-768),", "double ratchet, calls. Rust core, native apps."],
                    "RoRo Quantum    rorosecurity.com"))
    # a 2D lattice with two bases for it: a short one (the secret) and a long, skewed one (what an attacker sees)
    b1, b2 = (34, 6), (11, 22)
    ox, oy = X0 + 70, 22
    for i in range(-8, 14):
        for j in range(-6, 8):
            x = ox + i * b1[0] + j * b2[0]
            y = oy + i * b1[1] + j * b2[1]
            if X0 - 4 <= x <= W - 4 and 6 <= y <= 120:
                out.append(f'<circle cx="{x}" cy="{y}" r="2" fill="{c["muted"]}"/>')
    for (a, b) in ((3, 2), (4, 3)):  # 3*3 - 2*4 = 1, so this is a basis of the same lattice
        x, y = ox + a * b1[0] + b * b2[0], oy + a * b1[1] + b * b2[1]
        out.append(f'<line x1="{ox}" y1="{oy}" x2="{x}" y2="{y}" stroke="{c["muted"]}" stroke-width="1.5"/>')
        out.append(f'<circle cx="{x}" cy="{y}" r="3.5" fill="{c["muted"]}"/>')
    for (x, y) in ((ox + b1[0], oy + b1[1]), (ox + b2[0], oy + b2[1])):
        out.append(f'<line x1="{ox}" y1="{oy}" x2="{x}" y2="{y}" stroke="{c["fill"]}" stroke-width="3" stroke-linecap="round"/>')
        out.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{c["fill"]}"/>')
    out.append(f'<circle cx="{ox}" cy="{oy}" r="4.5" fill="{c["ink"]}"/>')
    t, _ = fit("ML-KEM rests on one fact: short lattice vectors are hard to find.", X0, 146, 13.5, c["muted"], W - X0, wght=440)
    out.append(t)
    return "".join(out)


def main():
    ASSETS.mkdir(exist_ok=True)
    s = stars()
    write("hero", 228, hero, "Mert Gölcü. I make big AI models run on small machines, and build messaging that stays private after quantum computers.")
    write("freeimage-local", 150, lambda c: freeimage(c, s), "freeimage-local: 10.5 GB of weights streamed through 6 GB of VRAM, 12.6 s per 1024 by 1024 image.")
    write("videoturko", 150, lambda c: videoturko(c, s), "VideoTurko: 209 frames of video on a 4 GB GTX 1050 Ti, 3.7 GB peak.")
    write("rigbrew", 150, lambda c: rigbrew(c, s), "rigbrew: picks the lightest model version that fits your Mac and passes the quality bar.")
    write("pqmsg", 150, lambda c: pqmsg(c, s), "pqmsg: post-quantum messaging you run yourself. Elliptic curves, lattices and codes in every session; a 1.2 MB server, 10,000 messages a second.")
    write("askzip", 150, lambda c: askzip(c, s), "askzip: 15.6 MB of Wikipedia in 5.6 MB with a search index, smaller than zip; 93% of questions answered in the top 5.")
    write("quantum", 156, lambda c: quantum(c, s), "Post-quantum messaging: hybrid X25519 and ML-KEM-768 key agreement, double ratchet, calls.")


if __name__ == "__main__":
    main()
