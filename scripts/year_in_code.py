#!/usr/bin/env python3
"""Generate assets/year-in-code.svg from the owner's real GitHub data.

Runs in GitHub Actions (see .github/workflows/year-in-code.yml) using the
built-in GITHUB_TOKEN. No third-party packages: standard library only.
"""
import html
import json
import math
import os
import random
import sys
import urllib.request
from datetime import date
from pathlib import Path

LOGIN = os.environ.get("LOGIN") or (sys.argv[1] if len(sys.argv) > 1 else "sultanofficial717")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
OUT = Path(__file__).resolve().parent.parent / "assets" / "year-in-code.svg"
OUT_COMET = Path(__file__).resolve().parent.parent / "assets" / "contribution-comet.svg"

MINT, TEAL, SKY, VIOLET, AMBER = "#34F5C5", "#2DD4BF", "#4CC9F0", "#9B8CFF", "#FFB454"
TEXT, SOFT, MUTED = "#F4F7F9", "#C7D5DC", "#93A9B4"
PALETTE = [MINT, TEAL, SKY, VIOLET, AMBER]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def fetch():
    if not TOKEN:
        sys.exit("GITHUB_TOKEN is not set; this script is meant to run in GitHub Actions.")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"Bearer {TOKEN}",
                 "Content-Type": "application/json",
                 "User-Agent": "year-in-code-readme"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        sys.exit(f"GitHub API error: {payload['errors']}")
    return payload["data"]["user"]


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in rgb)


def mix(a, b, t):
    return rgb_to_hex(tuple(x + (y - x) * t for x, y in zip(hex_to_rgb(a), hex_to_rgb(b))))


def shade(color, factor):
    return rgb_to_hex(tuple(c * factor for c in hex_to_rgb(color)))


def ramp(t):
    """Colour along the year: mint -> teal -> sky -> violet -> amber."""
    stops = len(PALETTE) - 1
    pos = max(0.0, min(1.0, t)) * stops
    i = min(int(pos), stops - 1)
    return mix(PALETTE[i], PALETTE[i + 1], pos - i)


def esc(s):
    return html.escape(str(s), quote=True)


def render(user, today=None):
    today = today or date.today()
    coll = user["contributionsCollection"]
    cal = coll["contributionCalendar"]
    weeks = cal["weeks"]
    days = []  # (week_index, weekday, count, date_str)
    for wi, week in enumerate(weeks):
        for d in week["contributionDays"]:
            days.append((wi, d["weekday"], d["contributionCount"], d["date"]))
    total = cal["totalContributions"]
    active = sum(1 for _, _, c, _ in days if c > 0)
    best = max(days, key=lambda d: d[2]) if days else (0, 0, 0, "")
    streak = run = 0
    for _, _, c, _ in sorted(days, key=lambda d: d[3]):
        run = run + 1 if c > 0 else 0
        streak = max(streak, run)

    repos = user["repositories"]
    stars = sum(n["stargazerCount"] for n in repos["nodes"])
    forks = sum(n["forkCount"] for n in repos["nodes"])
    lang_bytes, lang_color = {}, {}
    for node in repos["nodes"]:
        for edge in node["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_bytes[name] = lang_bytes.get(name, 0) + edge["size"]
            lang_color[name] = edge["node"]["color"] or MUTED
    lang_total = sum(lang_bytes.values()) or 1
    langs = sorted(lang_bytes.items(), key=lambda kv: -kv[1])
    top = langs[:5]
    other = sum(v for _, v in langs[5:])
    if other:
        top = top + [("Other", other)]

    # --- isometric city ---------------------------------------------------
    ox, oy = 96, 392          # origin of week 0 / weekday 0 tile centre
    step_x, step_y = 8.6, 4.3
    tile_w, tile_h = 13.5, 6.75
    n_weeks = max(1, len(weeks))

    def centre(wi, wd):
        return ox + (wi + wd) * step_x, oy + (wi - wd) * step_y

    bars = []
    best_xy = None
    for wi, wd, count, dstr in sorted(days, key=lambda d: d[0] - d[1]):
        cx, cy = centre(wi, wd)
        color = ramp(wi / max(1, n_weeks - 1))
        hw, hh = tile_w / 2, tile_h / 2
        if count == 0:
            bars.append(
                f'<polygon points="{cx-hw:.1f},{cy:.1f} {cx:.1f},{cy-hh:.1f} '
                f'{cx+hw:.1f},{cy:.1f} {cx:.1f},{cy+hh:.1f}" '
                f'fill="#ffffff" fill-opacity=".045"/>')
            continue
        h = min(92.0, 4 + 16 * math.sqrt(count))
        top_y = cy - h
        bars.append(
            f'<polygon points="{cx-hw:.1f},{cy:.1f} {cx:.1f},{cy+hh:.1f} '
            f'{cx:.1f},{top_y+hh:.1f} {cx-hw:.1f},{top_y:.1f}" fill="{shade(color, .55)}"/>'
            f'<polygon points="{cx+hw:.1f},{cy:.1f} {cx:.1f},{cy+hh:.1f} '
            f'{cx:.1f},{top_y+hh:.1f} {cx+hw:.1f},{top_y:.1f}" fill="{shade(color, .78)}"/>'
            f'<polygon points="{cx-hw:.1f},{top_y:.1f} {cx:.1f},{top_y-hh:.1f} '
            f'{cx+hw:.1f},{top_y:.1f} {cx:.1f},{top_y+hh:.1f}" fill="{color}"/>')
        if (wi, wd, count, dstr) == best:
            best_xy = (cx, top_y - hh)

    callout = ""
    if best_xy and best[2] > 0:
        bx, by = best_xy
        label = date.fromisoformat(best[3]).strftime("%d %b %Y")
        box_x = max(40, min(bx - 84, 610))
        box_y = max(150, by - 74)
        callout = f"""
<line x1="{bx:.0f}" y1="{by:.0f}" x2="{box_x+84:.0f}" y2="{box_y+52:.0f}" stroke="{AMBER}" stroke-opacity=".6"/>
<circle cx="{bx:.0f}" cy="{by:.0f}" r="5" fill="{AMBER}"><animate attributeName="r" values="5;8;5" dur="1.8s" repeatCount="indefinite"/></circle>
<rect x="{box_x:.0f}" y="{box_y:.0f}" width="168" height="52" rx="10" fill="#06141B" fill-opacity=".88" stroke="{AMBER}" stroke-opacity=".55"/>
<text x="{box_x+84:.0f}" y="{box_y+22:.0f}" text-anchor="middle" class="mono" font-size="13" fill="{AMBER}">best day · {label}</text>
<text x="{box_x+84:.0f}" y="{box_y+42:.0f}" text-anchor="middle" class="in" font-size="14" fill="{TEXT}">{best[2]} contributions</text>"""

    # --- stat cards -------------------------------------------------------
    stats = [
        ("commits", coll["totalCommitContributions"], "12 months"),
        ("pull requests", coll["totalPullRequestContributions"], "12 months"),
        ("stars earned", stars, "all repos"),
        ("forks", forks, "all repos"),
        ("public repos", repos["totalCount"], "owned"),
        ("best streak", streak, "days in a row"),
    ]
    cards = ""
    for i, (label, value, sub) in enumerate(stats):
        x = 828 + (i % 2) * 172
        y = 96 + (i // 2) * 100
        accent = MINT if i < 2 else TEXT
        cards += f"""
<rect x="{x}" y="{y}" width="156" height="86" rx="14" fill="#ffffff" fill-opacity=".045" stroke="#ffffff" stroke-opacity=".12"/>
<text x="{x+16}" y="{y+28}" class="in" font-size="14" fill="{MUTED}">{label}</text>
<text x="{x+16}" y="{y+58}" class="sg" font-size="30" fill="{accent}">{value:,}</text>
<text x="{x+16}" y="{y+76}" class="in" font-size="12" fill="{MUTED}">{sub}</text>"""

    # --- language donut ---------------------------------------------------
    cx, cy, r = 892, 548, 54
    circumference = 2 * math.pi * r
    offset = 0.0
    segments = ""
    for name, size in top:
        frac = size / lang_total
        color = lang_color.get(name, MUTED)
        segments += (
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
            f'stroke-width="21" stroke-dasharray="{frac*circumference:.1f} {circumference:.1f}" '
            f'stroke-dashoffset="{-offset*circumference:.1f}" '
            f'transform="rotate(-90 {cx} {cy})"/>')
        offset += frac
    legend = ""
    for i, (name, size) in enumerate(top):
        y = 492 + i * 27
        legend += f"""
<circle cx="972" cy="{y-5}" r="6" fill="{lang_color.get(name, MUTED)}"/>
<text x="988" y="{y}" class="in" font-size="15" fill="{TEXT}">{esc(name)}</text>
<text x="1156" y="{y}" text-anchor="end" class="in" font-size="15" fill="{SOFT}">{size/lang_total*100:.1f}%</text>"""

    rng = random.Random(717)
    stars_bg = "".join(
        f'<circle cx="{rng.uniform(20,1180):.0f}" cy="{rng.uniform(16,690):.0f}" '
        f'r="{rng.uniform(.7,1.7):.1f}" fill="#ffffff" fill-opacity="{rng.uniform(.12,.5):.2f}"/>'
        for _ in range(90))

    updated = today.strftime("%d %b %Y")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 720" width="1200" height="720" role="img" aria-label="~/year-in-code: {total:,} contributions in the last 12 months, {active} active days, best streak {streak} days. Updated {updated}.">
<style>
.sg{{font-family:'Space Grotesk',Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif;font-weight:700}}
.in{{font-family:Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif}}
.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-weight:600}}
</style>
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0E2E33"/><stop offset=".55" stop-color="#0A2027"/><stop offset="1" stop-color="#050F16"/></linearGradient>
<clipPath id="pc"><rect width="1200" height="720" rx="22"/></clipPath>
<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="70"/></filter>
</defs>
<g clip-path="url(#pc)">
<rect width="1200" height="720" fill="url(#bg)"/>
<circle cx="180" cy="80" r="190" fill="{VIOLET}" opacity=".32" filter="url(#blur)"/>
<circle cx="1060" cy="640" r="210" fill="#0E7C86" opacity=".4" filter="url(#blur)"/>
{stars_bg}
<text x="44" y="58" class="mono" font-size="17" fill="{MINT}">~/year-in-code</text>
<text x="42" y="122" class="sg" font-size="66" letter-spacing="-2" fill="{TEXT}">{total:,}</text>
<text x="44" y="152" class="in" font-size="18" fill="{SOFT}">contributions in the last 12 months · {active} active days</text>
{''.join(bars)}
{callout}
{cards}
<text x="828" y="452" class="sg" font-size="19" fill="{TEXT}">Top languages</text>
<text x="1156" y="452" text-anchor="end" class="in" font-size="13" fill="{MUTED}">by code size</text>
{segments}
<text x="{cx}" y="{cy+2}" text-anchor="middle" class="sg" font-size="24" fill="{TEXT}">{len(langs)}</text>
<text x="{cx}" y="{cy+24}" text-anchor="middle" class="in" font-size="12" fill="{MUTED}">languages</text>
{legend}
<text x="44" y="684" class="mono" font-size="13" fill="{MUTED}">one building per day · taller = more contributions · updated {updated}</text>
<text x="1156" y="684" text-anchor="end" class="mono" font-size="13" fill="{MUTED}">@{esc(LOGIN)}</text>
</g>
<rect x=".75" y=".75" width="1198.5" height="718.5" rx="22" fill="none" stroke="#ffffff" stroke-opacity=".12" stroke-width="1.5"/>
</svg>
"""


def render_comet(user):
    """Contribution grid with a comet sweeping across it, lighting each
    week as it passes. Replaces the old snake animation."""
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    total = cal["totalContributions"]
    active = sum(1 for w in weeks for d in w["contributionDays"]
                 if d["contributionCount"] > 0)
    n_weeks = max(1, len(weeks))

    tile, gap = 16, 4
    grid_w = n_weeks * (tile + gap) - gap
    x0 = (1200 - grid_w) / 2
    y0 = 96
    dur = 9.0  # seconds for one comet pass

    def tile_color(count):
        if count == 0:
            return "#ffffff", ".05"
        if count <= 2:
            return "#0F766E", ".85"
        if count <= 5:
            return TEAL, ".9"
        if count <= 9:
            return MINT, "1"
        return AMBER, "1"

    tiles = []
    for wi, week in enumerate(weeks):
        t = wi / n_weeks  # when the comet reaches this column
        for d in week["contributionDays"]:
            count = d["contributionCount"]
            color, base_op = tile_color(count)
            x = x0 + wi * (tile + gap)
            y = y0 + d["weekday"] * (tile + gap)
            peak = "1" if count else ".35"
            tiles.append(
                f'<rect x="{x:.0f}" y="{y}" width="{tile}" height="{tile}" rx="4" '
                f'fill="{color}" fill-opacity="{base_op}">'
                f'<animate attributeName="fill-opacity" '
                f'values="{base_op};{base_op};{peak};{base_op};{base_op}" '
                f'keyTimes="0;{max(0, t - 0.015):.3f};{t:.3f};{min(1, t + 0.09):.3f};1" '
                f'dur="{dur}s" repeatCount="indefinite"/></rect>')

    # Comet path: a gentle wave across the middle of the grid.
    mid_y = y0 + 3 * (tile + gap) + tile / 2
    path = (f"M {x0 - 30:.0f} {mid_y:.0f} "
            f"C {x0 + grid_w * 0.25:.0f} {mid_y - 58:.0f}, "
            f"{x0 + grid_w * 0.4:.0f} {mid_y + 58:.0f}, "
            f"{x0 + grid_w * 0.55:.0f} {mid_y:.0f} "
            f"C {x0 + grid_w * 0.7:.0f} {mid_y - 58:.0f}, "
            f"{x0 + grid_w * 0.85:.0f} {mid_y + 58:.0f}, "
            f"{x0 + grid_w + 30:.0f} {mid_y:.0f}")
    comet = ""
    for i, (r, op, begin) in enumerate([
            (11, 1.0, 0), (8.5, .75, -0.14), (6.5, .55, -0.28),
            (4.5, .38, -0.42), (3, .25, -0.56), (2, .16, -0.7)]):
        fill = "#FFFFFF" if i == 0 else MINT
        comet += (
            f'<circle r="{r}" fill="{fill}" fill-opacity="{op}" filter="url(#glow)">'
            f'<animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite" '
            f'path="{path}"/></circle>')

    rng = random.Random(42)
    stars_bg = "".join(
        f'<circle cx="{rng.uniform(20,1180):.0f}" cy="{rng.uniform(14,286):.0f}" '
        f'r="{rng.uniform(.7,1.6):.1f}" fill="#ffffff" '
        f'fill-opacity="{rng.uniform(.1,.45):.2f}"/>'
        for _ in range(70))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 300" width="1200" height="300" role="img" aria-label="~/contributions: {total:,} contributions over {active} active days in the last 12 months, shown as a grid lit by a passing comet.">
<style>
.sg{{font-family:'Space Grotesk',Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif;font-weight:700}}
.in{{font-family:Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif}}
.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-weight:600}}
</style>
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0E2E33"/><stop offset=".55" stop-color="#0A2027"/><stop offset="1" stop-color="#050F16"/></linearGradient>
<clipPath id="pc"><rect width="1200" height="300" rx="18"/></clipPath>
<pattern id="pd" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#ffffff" fill-opacity=".05"/></pattern>
<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="55"/></filter>
<filter id="glow" x="-160%" y="-160%" width="420%" height="420%"><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<g clip-path="url(#pc)">
<rect width="1200" height="300" fill="url(#bg)"/><rect width="1200" height="300" fill="url(#pd)"/>
<circle cx="130" cy="30" r="150" fill="{VIOLET}" opacity=".3" filter="url(#blur)"/>
<circle cx="1100" cy="290" r="160" fill="#0E7C86" opacity=".38" filter="url(#blur)"/>
{stars_bg}
<text x="44" y="52" class="mono" font-size="16" fill="{MINT}">~/contributions</text>
<text x="1156" y="52" text-anchor="end" class="in" font-size="15" fill="{SOFT}">{total:,} contributions · {active} active days</text>
{''.join(tiles)}
{comet}
<text x="44" y="272" class="mono" font-size="13" fill="{MUTED}">one tile per day · brighter = more contributions · amber = big days</text>
<text x="1156" y="272" text-anchor="end" class="mono" font-size="13" fill="{MUTED}">@{esc(LOGIN)}</text>
</g>
<rect x=".75" y=".75" width="1198.5" height="298.5" rx="18" fill="none" stroke="#ffffff" stroke-opacity=".12" stroke-width="1.5"/>
</svg>
"""


def main():
    user = fetch()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(user))
    print(f"Wrote {OUT}")
    OUT_COMET.write_text(render_comet(user))
    print(f"Wrote {OUT_COMET}")


if __name__ == "__main__":
    main()
