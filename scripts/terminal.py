#!/usr/bin/env python3
"""Generate the animated terminal SVGs (dark + light) for the profile README.

A neofetch-style card: a PCB "chip" on the left whose traces draw in and then
carry pulses of signal, system info on the right, then projects and the latest
posts from the blog's RSS feed. Standard library only.

    python scripts/terminal.py
"""
from __future__ import annotations

import base64
import html
import pathlib
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
FONT_FILE = OUT / "fonts" / "GeistMono-subset.woff"   # Geist Mono, SIL OFL 1.1
FEED = "https://bogdanvelicu.xyz/rss.xml"

# ── content: edit freely ───────────────────────────────────────────────────
USER, HOST = "bogdan", "velicu"
INFO = [
    # Values are clipped to fit (~29 chars) so the card stays phone-sized.
    ("role", "backend @ ING x Cegeka"),
    ("before", "4 yrs fleet + IoT @ 4GPS"),
    ("langs", "java kotlin rust go ts dart"),
    ("backend", "spring · kafka · postgres"),
    ("infra", "docker · k8s · proxmox"),
    ("after 6pm", "reverse eng · esp32 · ctf"),
    ("location", "bucharest, ro · utc+2"),
]
PROJECTS = [  # descriptions: ~40 chars max
    ("rocheck", "romanian company data + risk scores"),
    ("egps", "fleet tracking, ~850 live trackers"),
    ("hydrotech", "irrigation PLCs over OPC UA"),
    ("secure-chat", "e2e chat on the signal protocol"),
    ("obd2-can", "esp32 board that reads a car's can bus"),
]
POSTS = 3

# ── look ───────────────────────────────────────────────────────────────────
THEMES = {
    "dark": dict(bg="#0d1117", border="#30363d", fg="#e6edf3", text="#c9d1d9",
                 dim="#6e7681", accent="#3fb950", glow="#56d364", key="#79c0ff",
                 trace="#3d444d", chip="#161b22",
                 swatches=("#484f58", "#ff7b72", "#3fb950", "#d29922",
                           "#58a6ff", "#bc8cff", "#39c5cf", "#b1bac4")),
    "light": dict(bg="#ffffff", border="#d0d7de", fg="#1f2328", text="#2f363d",
                  dim="#8c959f", accent="#1a7f37", glow="#2da44e", key="#0969da",
                  trace="#d0d7de", chip="#f6f8fa",
                  swatches=("#24292f", "#cf222e", "#1a7f37", "#9a6700",
                            "#0969da", "#8250df", "#1b7c83", "#6e7781")),
}
# Narrow on purpose: GitHub shrinks the image to fit a phone, so fewer
# columns means bigger text there. On desktop it shows at its natural size.
WIDTH = 580
FONT = 15
ART = 0.62               # scale of the 220 x 210 PCB art
CW = FONT * 0.6          # monospace cell; textLength pins every run to it
LH = 22
PAD = 26
TYPE, PAUSE, GAP = 0.05, 0.3, 0.5

# PCB art, in a 220 x 210 box. Each trace leaves a chip pin and ends in a pad.
CHIP = (70, 65, 80, 80)  # x, y, w, h
TRACES = [
    [(150, 85), (175, 85), (190, 70), (190, 28)],
    [(150, 105), (208, 105)],
    [(150, 125), (170, 125), (185, 140), (185, 182)],
    [(70, 85), (45, 85), (30, 70), (30, 28)],
    [(70, 105), (12, 105)],
    [(70, 125), (50, 125), (40, 135), (40, 190)],
    [(85, 65), (85, 30), (70, 15), (48, 15)],
    [(130, 65), (130, 40), (145, 25), (166, 25)],
    [(100, 145), (100, 175), (115, 190), (152, 190)],
    [(130, 145), (130, 174)],
]


def fetch_posts() -> list[tuple[str, str]]:
    try:
        req = urllib.request.Request(FEED, headers={"User-Agent": "profile-readme"})
        with urllib.request.urlopen(req, timeout=15) as r:
            root = ET.fromstring(r.read())
    except Exception as e:  # never fail the build over the feed
        print(f"feed unavailable: {e}")
        return []
    posts = []
    for item in root.iter("item"):
        try:
            date = parsedate_to_datetime(item.findtext("pubDate") or "").strftime("%Y-%m-%d")
        except Exception:
            date = "----------"
        posts.append((date, (item.findtext("title") or "").strip()))
    return posts[:POSTS]


def clip(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


class Svg:
    def __init__(self, theme: dict):
        self.th, self.css, self.parts = theme, [], []

    def text(self, x, y, s, colour="text", cls="", style="", weight=False, size=FONT):
        cw = size * 0.6
        attrs = f' class="{cls}"' if cls else ""
        if size != FONT:
            style = f"font-size:{size}px;{style}"
        attrs += f' style="{style}"' if style else ""
        attrs += ' font-weight="700"' if weight else ""
        self.parts.append(
            f'<text x="{x:.1f}" y="{y}" fill="{self.th[colour]}" textLength="{len(s) * cw:.1f}" '
            f'lengthAdjust="spacingAndGlyphs"{attrs}>{html.escape(s)}</text>')
        return x + len(s) * cw

    def show(self, delay: float):
        self.parts.append(f'<g class="o" style="animation-delay:{delay:.2f}s">')

    def end(self):
        self.parts.append("</g>")

    def command(self, x, y, t, cmd, k):
        """Type a command; returns the time typing finished."""
        dur, cx, w = len(cmd) * TYPE, x + 2 * CW, len(cmd) * CW
        self.css.append(f"@keyframes t{k}{{to{{transform:translateX({w:.1f}px)}}}}")
        anim = f"t{k} {dur:.2f}s steps({len(cmd)}) {t:.2f}s forwards"
        self.show(t)
        self.text(x, y, "$", "accent", weight=True)
        self.text(cx, y, cmd, "fg", weight=True)
        self.parts.append(f'<rect class="cover" x="{cx:.1f}" y="{y - FONT}" width="{w + CW:.1f}" '
                          f'height="{LH}" fill="{self.th["bg"]}" style="animation:{anim}"/>')
        self.parts.append(f'<rect class="tc" x="{cx:.1f}" y="{y - FONT + 2}" width="{CW:.1f}" '
                          f'height="{FONT + 3}" fill="{self.th["fg"]}" '
                          f'style="animation:{anim},hide 0s {t + dur + PAUSE:.2f}s forwards"/>')
        self.end()
        return t + dur


def chip_art(s: Svg, ox: float, oy: float, t: float) -> None:
    """The BV chip. Drawn in a 220 x 210 box, scaled by ART."""
    th = s.th
    s.parts.append(f'<g transform="translate({ox},{oy}) scale({ART})">')
    g = ['<g fill="none" stroke-linecap="round" stroke-linejoin="round">']
    for i, pts in enumerate(TRACES):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        g.append(f'<path d="{d}" pathLength="1" stroke="{th["trace"]}" stroke-width="3" class="draw" '
                 f'style="animation-delay:{t + i * 0.08:.2f}s"/>')
    timing = []
    for i, pts in enumerate(TRACES):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        dur, delay = 2.2 + (i * 0.37) % 1.6, t + 1.2 + (i * 0.53) % 2.4
        timing.append(f"animation-duration:{dur:.2f}s;animation-delay:{delay:.2f}s")
        g.append(f'<path d="{d}" pathLength="1" stroke="{th["glow"]}" stroke-width="3.6" class="pulse" '
                 f'filter="url(#glow)" style="{timing[-1]}"/>')
    for i, pts in enumerate(TRACES):
        x, y = pts[-1]
        g.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{th["bg"]}" stroke="{th["dim"]}" stroke-width="2.5" '
                 f'class="o" style="animation-delay:{t + 0.6 + i * 0.08:.2f}s"/>')
        # flashes in step with its trace's pulse, the moment the pulse lands
        g.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{th["glow"]}" class="flash" '
                 f'filter="url(#glow)" style="{timing[i]}"/>')
    cx, cy, cw, ch = CHIP
    pins = []
    for v in (85, 105, 125):
        pins += [(cx - 6, v - 3, 6, 6), (cx + cw, v - 3, 6, 6)]
    for v in (85, 100, 115, 130):
        pins += [(v - 3, cy - 6, 6, 6), (v - 3, cy + ch, 6, 6)]
    g.append(f'<g class="o" style="animation-delay:{t:.2f}s">')
    g += [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{th["dim"]}"/>' for x, y, w, h in pins]
    g.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="6" fill="{th["chip"]}" '
             f'stroke="{th["dim"]}" stroke-width="2"/>')
    g.append(f'<circle cx="{cx + 11}" cy="{cy + 11}" r="4" fill="{th["accent"]}"/>')
    g.append("</g></g>")
    s.parts += g
    s.show(t + 0.15)
    s.text(cx + cw / 2 - 2 * 30 * 0.6 / 2, cy + ch / 2 + 10, "BV", "fg", weight=True, size=30)
    s.text(cx + cw / 2 - 3 * 12 * 0.6 / 2, cy + ch - 10, "v26", "dim", size=12)
    s.end()
    s.parts.append("</g>")


def build(theme: dict, posts: list[tuple[str, str]]) -> str:
    s = Svg(theme)
    cols = int((WIDTH - 2 * PAD) / CW)
    k = 0
    t, y = 0.5, 70

    # $ neofetch: chip on the left, centred against the info column
    k += 1
    t = s.command(PAD, y, t, "neofetch", k) + PAUSE
    top = y + 14
    info_h = 18 + (LH - 4) + len(INFO) * LH + 30
    art_w, art_h = 220 * ART, 210 * ART
    chip_art(s, PAD - 4, top + (info_h - art_h) / 2, t)
    ix = PAD + art_w + 14
    iy = top + 18
    s.show(t)
    x = s.text(ix, iy, USER, "accent", weight=True)
    x = s.text(x, iy, "@", "fg", weight=True)
    s.text(x, iy, HOST, "accent", weight=True)
    s.end()
    iy += LH - 4
    s.show(t + 0.05)
    s.text(ix, iy, "─" * (len(USER) + len(HOST) + 1), "dim")
    s.end()
    kw = max(len(k_) for k_, _ in INFO) + 1
    vcols = int((WIDTH - PAD - ix) / CW) - kw
    for i, (key, val) in enumerate(INFO):
        iy += LH
        s.show(t + 0.1 + i * 0.07)
        x = s.text(ix, iy, key.ljust(kw), "key", weight=True)
        s.text(x, iy, clip(val, vcols), "text")
        s.end()
    iy += 16
    s.show(t + 0.2 + len(INFO) * 0.07)
    for i, c in enumerate(theme["swatches"]):
        s.parts.append(f'<rect x="{ix + i * 28:.1f}" y="{iy}" width="24" height="14" rx="3" fill="{c}"/>')
    s.end()
    y = top + info_h + 34
    t += 0.4 + len(INFO) * 0.07 + GAP

    # $ ls ~/projects
    k += 1
    t = s.command(PAD, y, t, "ls ~/projects", k) + PAUSE
    nw = max(len(n) for n, _ in PROJECTS) + 2
    s.show(t)
    for name, desc in PROJECTS:
        y += LH
        x = s.text(PAD, y, name.ljust(nw), "key", weight=True)
        s.text(x, y, clip("// " + desc, cols - nw), "dim")
    s.end()
    y += LH + 16
    t += GAP

    # $ tail ~/blog
    if posts:
        k += 1
        t = s.command(PAD, y, t, f"tail -n {len(posts)} ~/blog", k) + PAUSE
        s.show(t)
        for date, title in posts:
            y += LH
            x = s.text(PAD, y, date + "  ", "dim")
            s.text(x, y, clip(title, cols - 12), "text")
        s.end()
        y += LH + 16
        t += GAP

    # idle prompt
    s.show(t)
    s.text(PAD, y, "$", "accent", weight=True)
    s.end()
    s.parts.append(f'<rect class="blink" x="{PAD + 2 * CW:.1f}" y="{y - FONT + 2}" width="{CW:.1f}" '
                   f'height="{FONT + 3}" fill="{theme["fg"]}" style="animation-delay:{t:.2f}s"/>')
    height = y + 26

    font = base64.b64encode(FONT_FILE.read_bytes()).decode() if FONT_FILE.exists() else ""
    face = (f'@font-face{{font-family:"Geist Mono";src:url(data:font/woff;base64,{font}) format("woff")}}'
            if font else "")
    th = theme
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="Bogdan Velicu, backend engineer at ING x Cegeka. Projects, stack and latest blog posts.">
<style>
{face}
text{{font-family:"Geist Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:{FONT}px;white-space:pre}}
.o{{opacity:0;animation:show .25s ease-out forwards}}
.draw{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw .7s ease-out forwards}}
.pulse{{stroke-dasharray:.14 1.2;stroke-dashoffset:.14;opacity:0;animation-name:pulse;animation-timing-function:linear;animation-iteration-count:infinite}}
.flash{{opacity:0;animation-name:flash;animation-timing-function:linear;animation-iteration-count:infinite}}
.blink{{opacity:0;animation:blink 1.1s steps(1) infinite}}
@keyframes show{{to{{opacity:1}}}}
@keyframes hide{{to{{opacity:0}}}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@keyframes pulse{{0%{{stroke-dashoffset:.14;opacity:1}}88%{{opacity:1}}100%{{stroke-dashoffset:-1;opacity:0}}}}
@keyframes flash{{0%,85%{{opacity:0}}89%{{opacity:.9}}100%{{opacity:0}}}}
@keyframes blink{{0%{{opacity:1}}50%{{opacity:0}}}}
{chr(10).join(s.css)}
@media (prefers-reduced-motion:reduce){{.o{{opacity:1;animation:none}}.draw{{stroke-dashoffset:0;animation:none}}.pulse,.flash,.cover,.tc{{display:none}}.blink{{opacity:1;animation:none}}}}
</style>
<defs>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <pattern id="grid" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{th["border"]}" opacity=".55"/></pattern>
</defs>
<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="12" fill="{th["bg"]}" stroke="{th["border"]}"/>
<rect x="1" y="38" width="{WIDTH - 2}" height="{height - 39}" rx="11" fill="url(#grid)"/>
<line x1="1" y1="38" x2="{WIDTH - 1}" y2="38" stroke="{th["border"]}"/>
<circle cx="22" cy="19" r="6" fill="#ff5f57"/><circle cx="42" cy="19" r="6" fill="#febc2e"/><circle cx="62" cy="19" r="6" fill="#28c840"/>
<text x="{WIDTH / 2}" y="23" text-anchor="middle" fill="{th["dim"]}" style="font-size:12px">{USER}@{HOST}: ~</text>
{chr(10).join(s.parts)}
</svg>
"""


def main() -> None:
    posts = fetch_posts()
    OUT.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        path = OUT / f"terminal-{name}.svg"
        path.write_text(build(theme, posts), encoding="utf-8")
        print(f"wrote {path.name} ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
