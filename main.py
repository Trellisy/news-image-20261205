#!/usr/bin/env python3
"""Draw the one-day world overview for Saturday 5 December 2026.

Everything on the picture is drawn in code with Pillow: no photos, no
network, no copied pixels. The program renders at 2048x2048 and
downscales to 1024x1024, then writes /output/entry.png (or wherever
MAKEFUN_OUTPUT_DIR points). Running it twice writes identical bytes.

Round 2 (2026-12-05): fonts now come from Pillow's built-in default
font instead of system .ttf files, and the star/tick marks are drawn
in code. Round 1 exited 1 on the grader because the system font paths
did not exist there.

Layout, top to bottom: masthead with the counts, the date headline,
the three biggest stories in red, a numbers strip, region chips, a
UTC timeline, 13 drawn scene cards (3 large + 10 small), a world map
with 13 numbered pins, 26 more one-line stories, a credibility
legend, a date-check bar naming other days' news left out, and a
footer. 39 stories across 11 regions.
"""

from __future__ import annotations

import os
import struct
import sys
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------- design
W, H = 2048, 2048          # design canvas; downscaled to 1024 on save
OUT_W, OUT_H = 1024, 1024
M = 24                     # outer margin
CW = W - 2 * M             # content width

# ---------------------------------------------------------------- colours
NAVY = (11, 37, 69)
NAVY2 = (16, 52, 96)
INK = (24, 24, 28)
RED = (178, 28, 28)
TEAL = (13, 110, 110)
PAPER = (250, 248, 243)
CARD = (255, 255, 255)
LINE = (200, 198, 190)
GREY = (90, 90, 96)
SKY = (188, 217, 234)
LAND = (232, 220, 192)
SAND = (238, 222, 178)
SEA = (168, 205, 226)
GREEN = (46, 125, 60)
GOLD = (212, 160, 40)
YELLOW_BG = (255, 243, 196)

BADGE_FILL = {
    "DONE": (22, 110, 45),
    "SAID": (176, 96, 10),
    "REPORTED": (30, 90, 168),
    "OFFICIAL": (96, 52, 140),
    "CONFIRMED": (22, 110, 45),
    "CLAIM": (160, 40, 40),
}

# ---------------------------------------------------------------- fonts
# Round 2 (2026-12-05): round 1 died on the grader with exit code 1
# because the old code loaded DejaVu/Liberation from absolute system
# paths (/usr/share/fonts/...) that exist on this VM but not in the
# grader's pinned python:3.13 image. The fix is Pillow's own default
# font: it ships inside Pillow, so it exists wherever Pillow exists.
# load_default(size=...) works on Pillow >= 10.1 (Aileron at that size);
# older Pillow raises TypeError on the size argument, so fall back to
# the plain default font. No bold weight ships with the default font,
# so hierarchy now comes from size and colour alone.
def mkfont(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


F_TITLE = mkfont(92)
F_TOP = mkfont(30)
F_TOP_R = mkfont(23)
F_RED = mkfont(34)
F_NUM = mkfont(46)
F_NUML = mkfont(23)
F_CHIP = mkfont(22)
F_TL_T = mkfont(23)
F_TL_L = mkfont(20)
F_SEC = mkfont(27)
F_REG = mkfont(22)
F_BADGE = mkfont(20)
F_HEAD_L = mkfont(32)
F_BODY_L = mkfont(24)
F_WHY_L = mkfont(23)
F_SRC_L = mkfont(21)
F_HEAD_S = mkfont(26)
F_BODY_S = mkfont(21)
F_WHY_S = mkfont(20)
F_SRC_S = mkfont(19)
F_REG_S = mkfont(20)
F_BADGE_S = mkfont(18)
F_ALSO = mkfont(19)
F_LEG = mkfont(22)
F_DC = mkfont(20)
F_FOOT = mkfont(20)
F_PIN = mkfont(22)
F_MAP_L = mkfont(22)
F_TEAL = mkfont(26)


def text_w(d: ImageDraw.ImageDraw, s: str, f: ImageFont.FreeTypeFont) -> int:
    return int(d.textlength(s, font=f))


def wrap(d: ImageDraw.ImageDraw, s: str, f: ImageFont.FreeTypeFont,
         max_w: int, max_lines: int) -> list[str]:
    """Greedy word wrap, capped at max_lines; overlong tail gets '...'."""
    words = s.split()
    lines: list[str] = []
    cur = ""
    dropped = False
    for word in words:
        trial = f"{cur} {word}".strip()
        if text_w(d, trial, f) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
            if len(lines) == max_lines:
                dropped = True
                break
    if len(lines) < max_lines and cur:
        lines.append(cur)
    if dropped:
        print(f"WARN: truncated text: {s!r}", file=sys.stderr)
        last = lines[-1]
        while text_w(d, last + "...", f) > max_w and len(last) > 1:
            last = last[:-1].rstrip()
        lines[-1] = last + "..."
    return lines


def draw_wrapped(d: ImageDraw.ImageDraw, x: int, y: int, s: str,
                 f: ImageFont.FreeTypeFont, max_w: int, fill, max_lines: int,
                 lh: int) -> int:
    lines = wrap(d, s, f, max_w, max_lines)
    for ln in lines:
        d.text((x, y), ln, font=f, fill=fill)
        y += lh
    return y


def pill(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
         fill, outline=None) -> None:
    d.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=fill,
                        outline=outline, width=2)


def badge(d: ImageDraw.ImageDraw, x: int, y: int, label: str,
          f: ImageFont.FreeTypeFont) -> int:
    w = text_w(d, label, f) + 18
    h = 28 if f is F_BADGE else 26
    d.rounded_rectangle([x, y, x + w, y + h], radius=5,
                        fill=BADGE_FILL[label])
    d.text((x + 9, y + 3), label, font=f, fill=(255, 255, 255))
    return w


def draw_star(d: ImageDraw.ImageDraw, cx: int, cy: int, r: int,
              fill) -> None:
    """Five-pointed star drawn in code: the default font has no star."""
    import math
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rr = r if i % 2 == 0 else int(r * 0.45)
        pts.append((cx + int(rr * math.cos(ang)),
                    cy + int(rr * math.sin(ang))))
    d.polygon(pts, fill=fill)


def draw_check(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
               fill, width: int = 5) -> None:
    """Tick mark drawn with two strokes: the default font has no tick."""
    x0, y0 = x + int(w * 0.15), y + int(h * 0.55)
    x1, y1 = x + int(w * 0.38), y + int(h * 0.82)
    x2, y2 = x + int(w * 0.88), y + int(h * 0.12)
    d.line([x0, y0, x1, y1], fill=fill, width=width)
    d.line([x1, y1, x2, y2], fill=fill, width=width)

# ---------------------------------------------------------------- data
# Lead cards: (number, region, topic, badge, headline, body, why,
#              source, utc, scene key). Bodies fit 2 lines, whys 1 line.
LEADS = [
    (1, "MIDDLE EAST", "GULF", "REPORTED",
     "F-16 down near Hormuz, pilot rescued",
     "A US F-16 went down near Hormuz; a drone boat rescued the pilot.",
     "War with Iran widens to the skies.",
     "Reuters / Al Jazeera", "02:00", "jet"),
    (2, "N AMERICA", "USA", "DONE",
     "Waltz named White House press secretary",
     "Trump names UN envoy Mike Waltz press secretary from 1 Jan 2027.",
     "A loyalist takes the briefing room.",
     "Reuters", "04:36", "podium"),
    (3, "S & C ASIA", "PAKISTAN", "REPORTED",
     "Militants storm mine, take 20+ hostages",
     "Gunmen hit Barrick's Reko Diq mine in Balochistan; several killed.",
     "Foreign workers seized in Pakistan.",
     "WION / Reuters", "00:30", "mine"),
    (4, "AFRICA", "GAMBIA", "DONE",
     "Gambia votes; Barrow seeks third term",
     "Gambians vote as Adama Barrow seeks a third term.",
     "A third-term bid is tested.",
     "Reuters", "08:00", "ballot"),
    (5, "EAST ASIA", "CHINA", "DONE",
     "Tunnel truck fire kills 26 in Fujian",
     "A truck caught fire inside a Fujian highway tunnel.",
     "A deadly tunnel fire.",
     "CCTV / Reuters", "07:00", "tunnel"),
    (6, "OCEANIA", "NEW ZEALAND", "OFFICIAL",
     "Recount confirms Labour wins electorate",
     "Judicial recount confirms Labour's McAnulty on 19,863 votes.",
     "National's path narrows.",
     "Reuters", "04:38", "nz"),
    (7, "EUROPE", "UKRAINE", "DONE",
     "Russian missiles hit Kyiv homes",
     "Missiles hit Kyiv homes; 2 killed and 17 injured in Dniprovskyi.",
     "Homes hit, not the front.",
     "Reuters / Globe TV", "09:00", "kyiv"),
    (8, "AFRICA", "HEALTH", "OFFICIAL",
     "Ebola outbreak tops 12,500 cases",
     "Africa CDC counts 12,515 cases, 6,166 deaths; fatality 49.3%.",
     "Second-largest outbreak.",
     "Africa CDC", "05:00", "ebola"),
    (9, "N AMERICA", "USA", "OFFICIAL",
     "Huang transcript: 'I do not recall' x138",
     "House releases 253 pages of Nvidia chief Huang's testimony.",
     "Chip smuggling admitted.",
     "Reuters / House panel", "06:00", "papers"),
    (10, "LATIN AMERICA", "VENEZUELA", "DONE",
     "Gonzalez returns from exile in Caracas",
     "Edmundo Gonzalez returns after two years in exile; crowds cheer.",
     "Exile ends for the winner.",
     "Globe TV / AFP", "10:00", "airport"),
    (11, "MIDDLE EAST", "SAUDI", "REPORTED",
     "Houthis hit Riyadh for third night",
     "Air defences down a missile and a drone aimed at Riyadh.",
     "War reaches the capital.",
     "Al Jazeera", "18:00", "riyadh"),
    (12, "SE ASIA", "INDONESIA", "REPORTED",
     "Papua toll rises to 64 in two days",
     "Two days of Papua riots kill 64; thousands displaced, police say.",
     "Worst unrest in years.",
     "Police / Globe TV", "06:00", "papua"),
    (13, "N AMERICA", "USA", "SAID",
     "Trump: US is running Venezuela",
     "At the Reagan Forum, Trump says the US is running Venezuela.",
     "A claim, not confirmed.",
     "Wisevoter / Reuters", "20:00", "dome"),
]

# One-liners 14-39: (number, headline, source)
ALSO = [
    (14, "US destroys 2nd Iranian sea drone laying mines in Hormuz", "CENTCOM"),
    (15, "Trump asks Congress for a $1.5tn defence budget, largest ever in dollars", "Reuters"),
    (16, "Supreme Court clears Fort Hood firing-squad execution, due Saturday", "Globe TV"),
    (17, "ICE agent shoots and wounds a man in San Antonio, Texas", "Reuters"),
    (18, "Iran-linked hackers stole 130GB from US jails, sent bomb threats", "Globe TV"),
    (19, "Israeli forces kill six armed suspects near Syria security zone", "Al Jazeera"),
    (20, "Britain and France call Russian 'transcript' a crude fake", "Xinhua"),
    (21, "King Charles convenes AI chiefs to unveil responsible-AI principles", "Globe TV"),
    (22, "Europe, Ukraine and US envoys hold virtual talks before peace talks", "Globe TV"),
    (23, "Blast at Russia's Sarov nuclear centre kills five; no radiation release", "Xinhua"),
    (24, "Romania marks 20 years in the EU as a $428bn economy", "GaiaDB"),
    (25, "Migrant boat capsizes off Mauritania; more than 100 dead", "Ghanaian Times"),
    (26, "Boat sinks off Tunisia; 23 migrants dead, incl. four children", "Globe TV"),
    (27, "Ethiopia backs switch to a presidential system; Abiy to become president", "Globe TV"),
    (28, "Kenya's wildlife chief arrested in conservation power play", "GaiaDB"),
    (29, "Hong Kong jury convicts three of murdering influencer Abby Choi", "Globe TV"),
    (30, "Gukesh draws Game 9; Sindarov keeps a two-point lead at chess worlds", "myKhel"),
    (31, "Student opens fire at Thai mall; pregnant woman killed, boy hurt", "Inshorts"),
    (32, "Singapore and Malaysia Airlines to offer joint earlier-flight fares", "Reuters"),
    (33, "Leaflet plane drops independence flyers over Havana; Cuba condemns", "Globe TV"),
    (34, "Fire and blasts devastate a chemical plant in Patagonia, Argentina", "Globe TV"),
    (35, "South Africa beat Bangladesh by 123 runs; Pretorius, 20, makes history", "Reuters"),
    (36, "Boise State beat San Diego State 28-17 to win the Pac-12 title", "ESPN"),
    (37, "Hayes defends US women after shock 1-0 defeat to Jamaica", "Reuters"),
    (38, "Australia's south-east faces high bushfire risk in a heatwave", "Reuters"),
    (39, "NASA astronaut to run a marathon on a treadmill aboard the ISS", "Globe TV"),
]

NUMBERS = [
    ("64", "killed in Papua riots"),
    ("26", "killed in Fujian tunnel fire"),
    ("12,515", "Ebola cases"),
    ("6,166", "Ebola deaths"),
    ("$1.5tn", "US defence budget ask"),
    ("20+", "hostages at Reko Diq"),
]

REGIONS = [
    ("N AMERICA", 7), ("MIDDLE EAST", 4), ("EUROPE", 6), ("AFRICA", 6),
    ("S & C ASIA", 1), ("EAST ASIA", 2), ("SE ASIA", 3),
    ("LATIN AMERICA", 3), ("OCEANIA", 2), ("SPORT", 4), ("SPACE", 1),
]

TIMELINE = [
    ("00:30", "Reko Diq attack"),
    ("02:00", "F-16 pilot rescued"),
    ("04:38", "NZ recount"),
    ("05:00", "Ebola tops 12,500"),
    ("06:00", "Huang transcript"),
    ("07:00", "Fujian toll 26"),
    ("08:00", "Gambia votes"),
    ("18:00", "Houthis hit Riyadh"),
]

# Map pins: (number, lon, lat, place label)
PINS = [
    (1, 56.0, 26.5, "Strait of Hormuz"),
    (2, -77.0, 38.9, "Washington, USA"),
    (3, 64.5, 29.0, "Reko Diq, Pakistan"),
    (4, -16.6, 13.4, "Banjul, Gambia"),
    (5, 118.0, 26.0, "Fujian, China"),
    (6, 175.0, -41.0, "New Zealand"),
    (7, 30.5, 50.4, "Kyiv, Ukraine"),
    (8, 23.0, -2.0, "DR Congo"),
    (9, -74.5, 39.5, "Washington, USA"),
    (10, -66.9, 10.5, "Caracas, Venezuela"),
    (11, 46.7, 24.6, "Riyadh, Saudi Arabia"),
    (12, 139.0, -4.1, "Wamena, Papua"),
    (13, -118.7, 34.3, "Simi Valley, USA"),
]

DATE_CHECK = (
    "DATE CHECK - Left out, from other days: Bolton sentenced "
    "(4 Dec) \u00b7 RBI hikes 50bp (4 Dec) \u00b7 Italy general strike "
    "(4 Dec) \u00b7 Yoon cut to 23 yrs (4 Dec) \u00b7 Kim home by train "
    "(4 Dec) \u00b7 Kyiv mourns 13 (4 Dec) \u00b7 Paris shadow-fleet talks "
    "(4 Dec) \u00b7 Huang testimony (Tue 1 Dec) \u00b7 Permitting overhaul "
    "(3 Dec) \u00b7 Kyiv mall strike (3 Dec)"
)

LEGEND = ("HOW SURE - DONE confirmed event \u00b7 SAID one party's claim "
          "\u00b7 REPORTED a single outlet \u00b7 OFFICIAL from an authority "
          "\u00b7 CONFIRMED second source \u00b7 CLAIM unverified")

FOOTER = ("~ approx. time \u00b7 All art drawn in code \u00b7 No market "
          "moves on a Saturday \u00b7 Sources: Reuters, Al Jazeera, WION, "
          "Xinhua, Africa CDC, Globe TV, CCTV, AFP")

# ---------------------------------------------------------------- scenes
# Every scene draws inside (x, y, w, h) with flat hand-drawn shapes.
# Coordinates are fractions of the box so large and small cards share
# the same code.


def _px(x: int, w: int, f: float) -> int:
    return int(x + w * f)


def _py(y: int, h: int, f: float) -> int:
    return int(y + h * f)


def scene_jet(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=SKY)
    d.ellipse([_px(x, w, .78), _py(y, h, .08), _px(x, w, .94), _py(y, h, .34)],
              fill=(255, 214, 90))
    d.rectangle([x, _py(y, h, .62), x + w, y + h], fill=SEA)
    for i in range(5):  # waves
        wx = _px(x, w, .05 + i * .2)
        d.arc([wx, _py(y, h, .66), wx + 60, _py(y, h, .82)], 180, 360,
              fill=(255, 255, 255), width=4)
    # jet: fuselage + wings + tail, dark silhouette
    cx, cy = _px(x, w, .42), _py(y, h, .38)
    d.polygon([(cx - 90, cy), (cx + 70, cy - 14), (cx + 110, cy),
               (cx + 70, cy + 12)], fill=INK)
    d.polygon([(cx - 10, cy - 6), (cx + 30, cy - 30), (cx + 44, cy - 6)],
              fill=INK)
    d.polygon([(cx - 60, cy + 4), (cx - 20, cy + 34), (cx - 6, cy + 4)],
              fill=INK)
    d.polygon([(cx - 92, cy - 4), (cx - 78, cy - 20), (cx - 66, cy - 4)],
              fill=INK)
    # drone boat
    bx, by = _px(x, w, .62), _py(y, h, .80)
    d.polygon([(bx, by), (bx + 90, by), (bx + 78, by + 16), (bx + 12, by + 16)],
              fill=(120, 60, 30))
    d.rectangle([bx + 34, by - 18, bx + 52, by], fill=(120, 60, 30))
    d.ellipse([bx + 38, by - 26, bx + 48, by - 16], fill=RED)


def scene_podium(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(214, 228, 240))
    # flag stripes behind
    for i, c in enumerate([(178, 28, 28), (255, 255, 255), (30, 90, 168)]):
        d.rectangle([_px(x, w, .08 + i * .10), _py(y, h, .10),
                     _px(x, w, .16 + i * .10), _py(y, h, .55)], fill=c)
    # podium
    px0, py0 = _px(x, w, .38), _py(y, h, .55)
    d.rectangle([px0, py0, px0 + 150, y + h], fill=NAVY2)
    d.ellipse([px0 + 45, py0 + 18, px0 + 105, py0 + 78], fill=GOLD,
              outline=(255, 255, 255), width=3)
    draw_star(d, px0 + 75, py0 + 48, 16, NAVY)
    # microphones
    for mx in (px0 + 30, px0 + 118):
        d.line([mx, py0 - 34, mx, py0], fill=INK, width=5)
        d.ellipse([mx - 9, py0 - 46, mx + 9, py0 - 28], fill=INK)
    # speaker head
    d.ellipse([px0 + 55, _py(y, h, .16), px0 + 95, _py(y, h, .38)],
              fill=(232, 190, 150))
    d.arc([px0 + 50, _py(y, h, .12), px0 + 100, _py(y, h, .34)], 180, 360,
          fill=(90, 70, 60), width=8)


def scene_mine(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(250, 226, 160))
    d.ellipse([_px(x, w, .80), _py(y, h, .06), _px(x, w, .95), _py(y, h, .32)],
              fill=(255, 200, 60))
    # mountains
    d.polygon([(x, _py(y, h, .55)), (_px(x, w, .25), _py(y, h, .18)),
               (_px(x, w, .5), _py(y, h, .55))], fill=(190, 150, 100))
    d.polygon([(_px(x, w, .35), _py(y, h, .55)),
               (_px(x, w, .62), _py(y, h, .12)),
               (_px(x, w, .9), _py(y, h, .55))], fill=(170, 130, 85))
    d.rectangle([x, _py(y, h, .55), x + w, y + h], fill=SAND)
    # open pit
    d.polygon([(_px(x, w, .10), _py(y, h, .62)),
               (_px(x, w, .42), _py(y, h, .62)),
               (_px(x, w, .36), _py(y, h, .92)),
               (_px(x, w, .16), _py(y, h, .92))], fill=(120, 85, 50))
    # dump truck, sized to the box
    tx, ty = _px(x, w, .55), _py(y, h, .64)
    tw, th = int(w * .38), int(h * .20)
    d.rectangle([tx, ty, tx + int(tw * .72), ty + th], fill=(200, 120, 30))
    d.rectangle([tx + int(tw * .72), ty + int(th * .3), tx + tw, ty + th],
                fill=(200, 120, 30))
    d.rectangle([tx + int(tw * .76), ty + int(th * .4),
                 tx + int(tw * .93), ty + int(th * .75)], fill=SKY)
    for wx in (tx + int(tw * .12), tx + int(tw * .52), tx + int(tw * .82)):
        r = int(h * .07)
        d.ellipse([wx, ty + th - 2, wx + 2 * r, ty + th - 2 + 2 * r],
                  fill=INK)
    # dust puffs
    for dx, dy, r in ((.68, .30, 14), (.76, .24, 10), (.72, .38, 9)):
        d.ellipse([_px(x, w, dx) - r, _py(y, h, dy) - r,
                   _px(x, w, dx) + r, _py(y, h, dy) + r],
                  fill=(230, 210, 180))


def scene_ballot(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(226, 240, 226))
    # Gambia flag stripes
    for i, c in enumerate([(206, 30, 40), (30, 90, 168), (46, 125, 60)]):
        d.rectangle([x, _py(y, h, .06 + i * .09), x + w,
                     _py(y, h, .12 + i * .09)], fill=c)
    # ballot box, sized to the box
    bx, by = _px(x, w, .30), _py(y, h, .50)
    bw, bh = int(w * .38), int(h * .42)
    d.rectangle([bx, by, bx + bw, by + bh], fill=(120, 70, 30))
    d.rectangle([bx - int(w * .03), by - int(h * .06),
                 bx + bw + int(w * .03), by], fill=(150, 95, 45))
    d.rectangle([bx + int(w * .14), by - int(h * .04),
                 bx + int(w * .24), by - int(h * .01)], fill=INK)
    # ballot paper being dropped in
    px0, py0 = bx + int(w * .16), by - int(h * .30)
    d.rectangle([px0, py0, px0 + int(w * .08), by - int(h * .06)],
                fill=(255, 255, 255), outline=INK)
    draw_check(d, px0, py0, int(w * .08), by - int(h * .06) - py0, GREEN)
    # hand above the paper
    d.ellipse([bx + int(w * .10), by - int(h * .44),
               bx + int(w * .30), by - int(h * .30)],
              fill=(232, 190, 150))
    # queue dots
    for i, cx in enumerate((.72, .80, .88)):
        d.ellipse([_px(x, w, cx) - 11, _py(y, h, .82) - 11,
                   _px(x, w, cx) + 11, _py(y, h, .82) + 11],
                  fill=(90, 90, 120) if i % 2 else (60, 140, 90))


def scene_tunnel(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(60, 60, 70))
    # tunnel mouth
    d.pieslice([_px(x, w, .22), _py(y, h, .10), _px(x, w, .78), y + h],
               180, 360, fill=(20, 20, 26))
    d.arc([_px(x, w, .22), _py(y, h, .10), _px(x, w, .78), y + h], 180, 360,
          fill=GOLD, width=6)
    # road
    d.polygon([(_px(x, w, .34), y + h), (_px(x, w, .66), y + h),
               (_px(x, w, .58), _py(y, h, .55)),
               (_px(x, w, .42), _py(y, h, .55))], fill=(110, 110, 118))
    # truck
    tx, ty = _px(x, w, .40), _py(y, h, .62)
    d.rectangle([tx, ty, tx + 90, ty + 40], fill=(200, 90, 30))
    d.rectangle([tx + 90, ty + 12, tx + 122, ty + 40], fill=(200, 90, 30))
    d.ellipse([tx + 116, ty + 20, tx + 126, ty + 30], fill=(255, 240, 150))
    # flames + smoke
    for fx, fy, r, c in ((.46, .52, 16, (255, 140, 0)),
                         (.52, .46, 12, (255, 200, 40)),
                         (.42, .40, 20, (120, 120, 120)),
                         (.50, .30, 26, (150, 150, 150))):
        d.ellipse([_px(x, w, fx) - r, _py(y, h, fy) - r,
                   _px(x, w, fx) + r, _py(y, h, fy) + r], fill=c)


def scene_nz(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(210, 230, 245))
    # beehive-ish tower
    bx, by = _px(x, w, .36), _py(y, h, .18)
    d.rectangle([bx, by + 30, bx + 110, y + h], fill=(180, 190, 200))
    d.polygon([(bx - 8, by + 30), (bx + 55, by - 6), (bx + 118, by + 30)],
              fill=(120, 130, 140))
    for i in range(3):
        d.rectangle([bx + 14, by + 46 + i * 26, bx + 96, by + 60 + i * 26],
                    fill=SKY)
    # ballot box with tick, sized to the box
    qx, qy = _px(x, w, .66), _py(y, h, .52)
    qw, qh = int(w * .26), int(h * .36)
    d.rectangle([qx, qy, qx + qw, qy + qh], fill=(30, 90, 168))
    d.rectangle([qx - 8, qy - int(h * .10), qx + qw + 8, qy],
                fill=(20, 70, 140))
    draw_check(d, qx, qy, qw, qh, (255, 255, 255), width=6)
    # four red stars (Southern Cross hint)
    for sx, sy in ((.12, .18), (.22, .30), (.86, .16), (.80, .34)):
        draw_star(d, _px(x, w, sx), _py(y, h, sy), 12, RED)


def scene_kyiv(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(196, 214, 232))
    # skyline
    base = _py(y, h, .92)
    for i, (bx, bw, bh) in enumerate(((.04, .16, .55), (.22, .12, .72),
                                      (.36, .18, .48), (.56, .12, .66),
                                      (.70, .14, .58), (.86, .12, .44))):
        d.rectangle([_px(x, w, bx), _py(y, h, 1 - bh), _px(x, w, bx + bw),
                     base], fill=(90, 100, 120))
        for wy in range(2):
            d.rectangle([_px(x, w, bx + .03), _py(y, h, 1 - bh + .10 + wy * .18),
                         _px(x, w, bx + bw - .03),
                         _py(y, h, 1 - bh + .16 + wy * .18)], fill=(255, 220, 120))
    # missile streaks
    for mx, my in ((.30, .30), (.62, .18), (.78, .38)):
        d.line([_px(x, w, mx), _py(y, h, my), _px(x, w, mx - .08),
                _py(y, h, my + .22)], fill=RED, width=6)
        d.ellipse([_px(x, w, mx) - 8, _py(y, h, my) - 8,
                   _px(x, w, mx) + 8, _py(y, h, my) + 8], fill=(255, 140, 0))
    # smoke columns
    for sx, sy, r in ((.28, .62, 18), (.60, .58, 22), (.76, .66, 14)):
        d.ellipse([_px(x, w, sx) - r, _py(y, h, sy) - r,
                   _px(x, w, sx) + r, _py(y, h, sy) + r], fill=(140, 140, 145))


def scene_ebola(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(232, 240, 232))
    # virus: spiked circle, kept inside the box
    cx, cy, r = _px(x, w, .36), _py(y, h, .46), 34
    for ang in range(0, 360, 30):
        import math
        a = math.radians(ang)
        x1, y1 = cx + int(r * math.cos(a)), cy + int(r * math.sin(a))
        x2, y2 = cx + int((r + 13) * math.cos(a)), cy + int((r + 13) * math.sin(a))
        d.line([x1, y1, x2, y2], fill=(120, 40, 40), width=5)
        d.ellipse([x2 - 5, y2 - 5, x2 + 5, y2 + 5], fill=(120, 40, 40))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(178, 60, 60))
    # medical cross badge
    qx, qy = _px(x, w, .68), _py(y, h, .26)
    qw = int(w * .26)
    d.rectangle([qx, qy, qx + qw, qy + qw], fill=(255, 255, 255),
                outline=GREEN, width=4)
    d.rectangle([qx + qw // 2 - 9, qy + 10, qx + qw // 2 + 9,
                 qy + qw - 10], fill=GREEN)
    d.rectangle([qx + 10, qy + qw // 2 - 9, qx + qw - 10,
                 qy + qw // 2 + 9], fill=GREEN)


def scene_papers(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(238, 232, 220))
    # stacked documents, sized to the box
    dw, dh = int(w * .32), int(h * .60)
    for i, (ox, oy) in enumerate(((.10, .28), (.28, .18), (.46, .08))):
        px0, py0 = _px(x, w, ox), _py(y, h, oy)
        d.rectangle([px0, py0, px0 + dw, py0 + dh], fill=(255, 255, 255),
                    outline=INK, width=3)
        for li in range(4):
            ly = py0 + int(dh * (.20 + li * .18))
            d.line([px0 + 12, ly, px0 + dw - 12, ly],
                   fill=(120, 120, 130), width=4)
    # chip
    cx, cy = _px(x, w, .82), _py(y, h, .30)
    cs = min(int(w * .15), int(h * .42))
    d.rectangle([cx, cy, cx + cs, cy + cs], fill=(30, 60, 90))
    for gx in range(3):
        for gy in range(3):
            d.rectangle([cx + cs // 6 + gx * cs // 4,
                         cy + cs // 6 + gy * cs // 4,
                         cx + cs // 6 + gx * cs // 4 + cs // 8,
                         cy + cs // 6 + gy * cs // 4 + cs // 8], fill=GOLD)
    tw = d.textlength("253 pp.", font=F_HEAD_S)
    d.text((x + w - tw - 8, _py(y, h, .76)), "253 pp.", font=F_HEAD_S,
           fill=RED)


def scene_airport(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=SKY)
    d.ellipse([_px(x, w, .84), _py(y, h, .08), _px(x, w, .96), _py(y, h, .28)],
              fill=(255, 214, 90))
    # plane
    cx, cy = _px(x, w, .40), _py(y, h, .34)
    d.polygon([(cx - 100, cy), (cx + 80, cy - 16), (cx + 120, cy),
               (cx + 80, cy + 14)], fill=(255, 255, 255), outline=INK)
    d.polygon([(cx - 10, cy - 8), (cx + 30, cy - 34), (cx + 46, cy - 8)],
              fill=(255, 255, 255), outline=INK)
    d.polygon([(cx - 100, cy - 4), (cx - 86, cy - 22), (cx - 74, cy - 4)],
              fill=(255, 255, 255), outline=INK)
    # runway
    d.rectangle([x, _py(y, h, .72), x + w, y + h], fill=(110, 110, 118))
    for i in range(6):
        d.rectangle([_px(x, w, .05 + i * .16), _py(y, h, .84),
                     _px(x, w, .12 + i * .16), _py(y, h, .88)],
                    fill=(255, 255, 255))
    # crowd
    for i, cc in enumerate(((.14, .60), (.22, .64), (.80, .62), (.88, .58))):
        d.ellipse([_px(x, w, cc[0]) - 9, _py(y, h, cc[1]) - 9,
                   _px(x, w, cc[0]) + 9, _py(y, h, cc[1]) + 9],
                  fill=(200, 60, 60) if i % 2 else (30, 90, 168))
    # flag stripes (Venezuela yellow/blue/red)
    for i, c in enumerate([(255, 210, 0), (30, 90, 200), (200, 30, 30)]):
        d.rectangle([_px(x, w, .60), _py(y, h, .52 + i * .06),
                     _px(x, w, .72), _py(y, h, .57 + i * .06)], fill=c)


def scene_riyadh(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(24, 28, 48))
    # stars
    for sx, sy in ((.10, .14), (.30, .08), (.55, .18), (.85, .10), (.95, .30)):
        draw_star(d, _px(x, w, sx), _py(y, h, sy), 10, (255, 255, 255))
    # towers
    base = _py(y, h, .95)
    d.rectangle([_px(x, w, .10), _py(y, h, .35), _px(x, w, .26), base],
                fill=(70, 90, 130))
    d.rectangle([_px(x, w, .32), _py(y, h, .18), _px(x, w, .52), base],
                fill=(90, 115, 160))
    # Kingdom Centre arch opening
    d.pieslice([_px(x, w, .36), _py(y, h, .20), _px(x, w, .48), _py(y, h, .42)],
               180, 360, fill=(24, 28, 48))
    d.rectangle([_px(x, w, .58), _py(y, h, .45), _px(x, w, .72), base],
                fill=(70, 90, 130))
    for tx in (.14, .40, .64):
        for wy in range(4):
            d.rectangle([_px(x, w, tx), _py(y, h, .50 + wy * .11),
                         _px(x, w, tx + .06), _py(y, h, .55 + wy * .11)],
                        fill=(255, 220, 120))
    # intercept burst
    bx, by = _px(x, w, .78), _py(y, h, .22)
    for ang in range(0, 360, 45):
        import math
        a = math.radians(ang)
        d.line([bx, by, bx + int(34 * math.cos(a)), by + int(34 * math.sin(a))],
               fill=(255, 200, 60), width=5)
    d.ellipse([bx - 12, by - 12, bx + 12, by + 12], fill=(255, 240, 150))


def scene_papua(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(200, 225, 190))
    # highland mountains
    d.polygon([(x, _py(y, h, .60)), (_px(x, w, .22), _py(y, h, .16)),
               (_px(x, w, .45), _py(y, h, .60))], fill=(60, 120, 70))
    d.polygon([(_px(x, w, .32), _py(y, h, .60)),
               (_px(x, w, .58), _py(y, h, .08)),
               (_px(x, w, .85), _py(y, h, .60))], fill=(40, 100, 55))
    d.polygon([(_px(x, w, .55), _py(y, h, .20)),
               (_px(x, w, .58), _py(y, h, .08)),
               (_px(x, w, .62), _py(y, h, .20))], fill=(255, 255, 255))
    d.rectangle([x, _py(y, h, .60), x + w, y + h], fill=(140, 190, 120))
    # houses
    for hx in (.10, .30, .66, .82):
        hx0 = _px(x, w, hx)
        d.polygon([(hx0, _py(y, h, .66)), (hx0 + 22, _py(y, h, .56)),
                   (hx0 + 44, _py(y, h, .66))], fill=(160, 60, 40))
        d.rectangle([hx0 + 4, _py(y, h, .66), hx0 + 40, _py(y, h, .82)],
                    fill=(240, 220, 180))
    # figures
    for fx in (.50, .58):
        d.ellipse([_px(x, w, fx) - 8, _py(y, h, .84) - 8,
                   _px(x, w, fx) + 8, _py(y, h, .84) + 8], fill=INK)
        d.rectangle([_px(x, w, fx) - 5, _py(y, h, .84),
                     _px(x, w, fx) + 5, _py(y, h, .98)], fill=INK)


def scene_dome(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(220, 228, 238))
    # capitol dome
    cx = _px(x, w, .50)
    d.rectangle([_px(x, w, .30), _py(y, h, .55), _px(x, w, .70), _py(y, h, .92)],
                fill=(240, 240, 235))
    d.pieslice([_px(x, w, .38), _py(y, h, .18), _px(x, w, .62), _py(y, h, .60)],
               180, 360, fill=(200, 200, 195))
    d.rectangle([cx - 6, _py(y, h, .10), cx + 6, _py(y, h, .22)], fill=INK)
    for i in range(5):
        d.rectangle([_px(x, w, .32 + i * .075), _py(y, h, .62),
                     _px(x, w, .36 + i * .075), _py(y, h, .88)],
                    fill=(150, 150, 145))
    # podium + mic, speaker
    px0, py0 = _px(x, w, .72), _py(y, h, .66)
    d.rectangle([px0, py0, px0 + 90, y + h], fill=NAVY2)
    d.line([px0 + 20, py0 - 26, px0 + 20, py0], fill=INK, width=4)
    d.ellipse([px0 + 12, py0 - 36, px0 + 28, py0 - 20], fill=INK)
    d.ellipse([px0 + 28, _py(y, h, .34), px0 + 62, _py(y, h, .52)],
              fill=(232, 190, 150))
    # flag stripes
    for i, c in enumerate([(255, 210, 0), (30, 90, 200), (200, 30, 30)]):
        d.rectangle([_px(x, w, .06), _py(y, h, .20 + i * .08),
                     _px(x, w, .16), _py(y, h, .26 + i * .08)], fill=c)


SCENES = {
    "jet": scene_jet, "podium": scene_podium, "mine": scene_mine,
    "ballot": scene_ballot, "tunnel": scene_tunnel, "nz": scene_nz,
    "kyiv": scene_kyiv, "ebola": scene_ebola, "papers": scene_papers,
    "airport": scene_airport, "riyadh": scene_riyadh, "papua": scene_papua,
    "dome": scene_dome,
}

# ---------------------------------------------------------------- map
CONTINENTS = [
    # North America
    [(-168, 66), (-140, 70), (-125, 72), (-110, 73), (-95, 80), (-85, 80),
     (-80, 73), (-70, 62), (-55, 52), (-60, 47), (-70, 42), (-75, 35),
     (-80, 32), (-90, 30), (-97, 26), (-105, 22), (-110, 23), (-117, 32),
     (-125, 40), (-125, 49), (-140, 60), (-155, 58), (-165, 60)],
    # Greenland
    [(-45, 60), (-30, 68), (-20, 70), (-25, 76), (-40, 80), (-55, 76),
     (-60, 70), (-55, 64)],
    # South America
    [(-80, 10), (-75, 12), (-60, 10), (-50, 5), (-35, -5), (-35, -15),
     (-40, -25), (-48, -28), (-55, -35), (-65, -40), (-70, -50),
     (-73, -53), (-70, -40), (-73, -30), (-70, -20), (-80, -15),
     (-81, -5), (-80, 5)],
    # Africa
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (32, 31), (35, 28),
     (40, 15), (43, 11), (48, 11), (51, 10), (46, 0), (40, -10),
     (35, -20), (32, -28), (26, -34), (20, -35), (15, -30), (12, -18),
     (13, -10), (9, 4), (4, 6), (-8, 5), (-13, 8), (-17, 12)],
    # Europe
    [(-10, 36), (-9, 43), (-2, 48), (0, 50), (5, 53), (8, 57), (10, 59),
     (18, 56), (21, 55), (23, 58), (28, 60), (30, 62), (25, 65), (20, 70),
     (15, 70), (5, 60), (5, 58), (-5, 50), (-10, 45)],
    # Asia
    [(30, 62), (40, 68), (60, 70), (80, 73), (100, 77), (120, 76),
     (140, 72), (160, 70), (178, 66), (170, 60), (162, 56), (158, 50),
     (142, 45), (140, 40), (130, 35), (127, 35), (122, 30), (120, 25),
     (110, 20), (105, 10), (100, 8), (98, 15), (95, 16), (90, 22),
     (85, 20), (80, 15), (77, 8), (75, 12), (70, 20), (65, 25), (60, 25),
     (55, 26), (52, 28), (48, 30), (44, 30), (40, 32), (36, 36), (30, 36),
     (28, 41), (30, 45), (35, 50), (40, 55), (35, 60)],
    # Australia
    [(113, -22), (114, -30), (115, -35), (120, -34), (129, -32), (135, -35),
     (140, -38), (145, -38), (150, -37), (153, -32), (153, -27),
     (150, -22), (146, -19), (142, -15), (142, -11), (136, -12),
     (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
]


def lonlat_to_xy(lon: float, lat: float, x0: int, y0: int, w: int,
                 h: int) -> tuple[int, int]:
    px = x0 + int((lon + 170) / 360.0 * w)
    py = y0 + int((85 - lat) / 145.0 * h)
    return px, py


def draw_map(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=SKY, outline=LINE, width=2)
    for poly in CONTINENTS:
        pts = [lonlat_to_xy(lon, lat, x, y, w, h) for lon, lat in poly]
        d.polygon(pts, fill=LAND, outline=(180, 168, 140))
    for num, lon, lat, _place in PINS:
        px, py = lonlat_to_xy(lon, lat, x, y, w, h)
        d.ellipse([px - 15, py - 15, px + 15, py + 15], fill=RED,
                  outline=(255, 255, 255), width=3)
        tw = text_w(d, str(num), F_PIN)
        d.text((px - tw // 2, py - 12), str(num), font=F_PIN,
               fill=(255, 255, 255))


def draw_scene_clipped(img, x, y, w, h, scene):
    """Render a scene on its own layer, clipped to its box."""
    layer = Image.new("RGB", (w, h), (255, 255, 255))
    ld = ImageDraw.Draw(layer)
    SCENES[scene](ld, 0, 0, w, h)
    img.paste(layer, (x, y))


# ---------------------------------------------------------------- cards
def draw_large_card(img, d, x, y, w, h, lead):
    num, region, topic, badge_lbl, head, body, why, src, utc, scene = lead
    d.rectangle([x, y, x + w, y + h], fill=CARD, outline=LINE, width=2)
    sh = 96
    draw_scene_clipped(img, x + 2, y + 2, w - 4, sh, scene)
    d.rectangle([x, y + 2, x + 24, y + 30], fill=RED)
    d.text((x + 6, y + 3), str(num), font=F_PIN, fill=(255, 255, 255))
    cy = y + sh + 8
    d.text((x + 12, cy), f"{region} \u00b7 {topic}", font=F_REG, fill=TEAL)
    bw = badge(d, x + w - text_w(d, badge_lbl, F_BADGE) - 30, cy - 2,
               badge_lbl, F_BADGE)
    cy += 32
    cy = draw_wrapped(d, x + 12, cy, head, F_HEAD_L, w - 24, INK, 2, 34)
    cy += 3
    cy = draw_wrapped(d, x + 12, cy, body, F_BODY_L, w - 24, INK, 2, 26)
    cy += 3
    cy = draw_wrapped(d, x + 12, cy, f"WHY: {why}", F_WHY_L, w - 24, RED,
                      1, 25)
    d.text((x + 12, y + h - 24), f"{src} \u00b7 {utc} UTC", font=F_SRC_L,
           fill=GREY)


def draw_small_card(img, d, x, y, w, h, lead):
    num, region, topic, badge_lbl, head, body, why, src, utc, scene = lead
    d.rectangle([x, y, x + w, y + h], fill=CARD, outline=LINE, width=2)
    sh = 104
    draw_scene_clipped(img, x + 2, y + 2, w - 4, sh, scene)
    d.rectangle([x, y + 2, x + 22, y + 28], fill=RED)
    d.text((x + 5, y + 3), str(num), font=F_PIN, fill=(255, 255, 255))
    cy = y + sh + 6
    d.text((x + 10, cy), f"{region} \u00b7 {topic}", font=F_REG_S, fill=TEAL)
    bw = badge(d, x + w - text_w(d, badge_lbl, F_BADGE_S) - 26, cy - 1,
               badge_lbl, F_BADGE_S)
    cy += 28
    cy = draw_wrapped(d, x + 10, cy, head, F_HEAD_S, w - 20, INK, 2, 28)
    cy += 2
    cy = draw_wrapped(d, x + 10, cy, body, F_BODY_S, w - 20, INK, 2, 23)
    cy += 2
    cy = draw_wrapped(d, x + 10, cy, f"WHY: {why}", F_WHY_S, w - 20, RED,
                      1, 22)
    d.text((x + 10, y + h - 22), f"{src} \u00b7 {utc} UTC", font=F_SRC_S,
           fill=GREY)


# ---------------------------------------------------------------- layout
def render() -> Image.Image:
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    y = 0

    # top bar
    d.rectangle([0, y, W, y + 50], fill=NAVY)
    d.text((M, y + 9), "THE WORLD IN ONE DAY", font=F_TOP,
           fill=(255, 255, 255))
    right = "39 STORIES \u00b7 11 REGIONS \u00b7 13 DRAWN SCENES \u00b7 MAP \u00b7 TIMELINE \u00b7 DATE CHECK"
    d.text((W - M - text_w(d, right, F_TOP_R), y + 13), right, font=F_TOP_R,
           fill=(200, 215, 235))
    y += 58

    # date headline
    d.text((M, y), "Saturday 5 December 2026", font=F_TITLE, fill=NAVY)
    teal = ["ALL HAPPENED OR FIRST REPORTED", "ON SAT 5 DEC 2026"]
    ty = y + 12
    for ln in teal:
        d.text((W - M - text_w(d, ln, F_TEAL), ty), ln, font=F_TEAL,
               fill=TEAL)
        ty += 34
    y += 100

    # red top-3 line
    d.text((M, y), "F-16 down near Hormuz, pilot rescued \u00b7 Waltz named "
           "press secretary \u00b7 Reko Diq attack takes 20+ hostages",
           font=F_RED, fill=RED)
    y += 40

    # numbers strip
    bw = (CW - 5 * 12) // 6
    for i, (num, label) in enumerate(NUMBERS):
        bx = M + i * (bw + 12)
        d.rectangle([bx, y, bx + bw, y + 72], fill=CARD, outline=LINE,
                    width=2)
        nw = text_w(d, num, F_NUM)
        d.text((bx + (bw - nw) // 2, y + 4), num, font=F_NUM, fill=RED)
        lw = text_w(d, label, F_NUML)
        d.text((bx + (bw - lw) // 2, y + 48), label, font=F_NUML, fill=INK)
    y += 82

    # region chips
    cx = M
    for name, count in REGIONS:
        label = f"{name} {count}"
        w = text_w(d, label, F_CHIP) + 22
        pill(d, cx, y, w, 36, NAVY2)
        d.text((cx + 11, y + 6), label, font=F_CHIP, fill=(255, 255, 255))
        cx += w + 8
    y += 44

    # UTC timeline
    d.text((M, y), "THE DAY IN UTC", font=F_SEC, fill=NAVY)
    y += 34
    tl_y = y + 22
    d.line([M + 10, tl_y, W - M - 10, tl_y], fill=NAVY, width=3)
    step = (CW - 20) // len(TIMELINE)
    for i, (t, label) in enumerate(TIMELINE):
        px = M + 10 + i * step + step // 2
        d.ellipse([px - 9, tl_y - 9, px + 9, tl_y + 9], fill=RED,
                  outline=(255, 255, 255), width=2)
        tw = text_w(d, t, F_TL_T)
        d.text((px - tw // 2, y - 4), t, font=F_TL_T, fill=INK)
        lw = text_w(d, label, F_TL_L)
        d.text((px - lw // 2, tl_y + 12), label, font=F_TL_L, fill=GREY)
    y += 62

    # 3 large cards
    lw = (CW - 2 * 16) // 3
    for i in range(3):
        draw_large_card(img, d, M + i * (lw + 16), y, lw, 330, LEADS[i])
    y += 344

    # 10 small cards, two rows of five
    sw = (CW - 4 * 15) // 5
    for row in range(2):
        for i in range(5):
            lead = LEADS[3 + row * 5 + i]
            draw_small_card(img, d, M + i * (sw + 15), y, sw, 300, lead)
        y += 314

    # map + pins legend
    d.text((M, y), "WHERE IT HAPPENED - pins = picture numbers",
           font=F_SEC, fill=NAVY)
    y += 34
    map_w, map_h = 1380, 204
    draw_map(d, M, y, map_w, map_h)
    lx = M + map_w + 24
    d.text((lx, y - 4), "PINS", font=F_SEC, fill=NAVY)
    for i, (num, _lon, _lat, place) in enumerate(PINS):
        if i < 7:
            d.text((lx, y + 30 + i * 28), f"{num}  {place}", font=F_MAP_L,
                   fill=INK)
        else:
            d.text((lx + 300, y + 30 + (i - 7) * 28), f"{num}  {place}",
                   font=F_MAP_L, fill=INK)
    y += map_h + 14

    # also-on list
    d.text((M, y), "ALSO ON SATURDAY - stories 14 to 39", font=F_SEC,
           fill=NAVY)
    y += 34
    col_w = (CW - 40) // 2
    for i, (num, head, src) in enumerate(ALSO):
        col = i // 13
        row = i % 13
        ax = M + col * (col_w + 40)
        ay = y + row * 18
        line = f"{num}. {head} - {src}"
        d.text((ax, ay), line, font=F_ALSO, fill=INK)
    y += 13 * 18 + 12

    # credibility legend
    d.text((M, y), LEGEND, font=F_LEG, fill=GREY)
    y += 28

    # date check
    d.rectangle([M, y, W - M, y + 54], fill=YELLOW_BG, outline=GOLD,
                width=2)
    draw_wrapped(d, M + 12, y + 4, DATE_CHECK, F_DC, CW - 24, INK, 2, 25)
    y += 62

    # footer
    d.text((M, y), FOOTER, font=F_FOOT, fill=GREY)
    y += 26
    if y > H:
        print(f"WARN: content bottom {y} exceeds canvas {H}", file=sys.stderr)
    print(f"content bottom: {y}/{H}")
    return img


# ---------------------------------------------------------------- output
def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        header = handle.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path.name} is not a PNG")
    return struct.unpack(">II", header[16:24])


def fingerprint(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1 << 16)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def output_directory() -> Path:
    return Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))


def main() -> int:
    img = render()
    small = img.resize((OUT_W, OUT_H), Image.LANCZOS)
    dest_dir = output_directory()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "entry.png"
    small.save(dest, format="PNG", optimize=True)
    w, h = png_dimensions(dest)
    nbytes = dest.stat().st_size
    print(f"wrote {dest}: {w}x{h}, {nbytes:,} bytes")
    print(f"sha256: {fingerprint(dest)}")
    problems = []
    if nbytes > 1_048_576:
        problems.append(f"picture over cap: {nbytes:,} bytes")
    if w > 1024 or h > 1024:
        problems.append(f"picture over size: {w}x{h}")
    if len(LEADS) != 13 or len(ALSO) != 26:
        problems.append("story counts wrong")
    if len(LEADS) + len(ALSO) != 39:
        problems.append("total stories != 39")
    if sum(c for _n, c in REGIONS) != 39:
        problems.append("region counts != 39")
    for p in problems:
        print(f"PROBLEM: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
