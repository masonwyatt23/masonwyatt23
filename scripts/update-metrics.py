#!/usr/bin/env python3
"""Track public Ashlr GitHub stars using daily observed snapshots (no estimates)."""
import datetime as dt
import html
import json
import os
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/profile"
HISTORY = OUT / "stars-history.json"
ORG = "ashlrai"
FEATURED = ("spool", "phantom-secrets", "phantom", "ashlr-md", "ashlr-plugin")


def repos():
    token = os.environ.get("GITHUB_TOKEN")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ashlr-public-profile-metrics"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    result = []
    for page in range(1, 101):
        req = urllib.request.Request(
            f"https://api.github.com/orgs/{ORG}/repos?type=public&per_page=100&page={page}",
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            batch = json.load(response)
        if not isinstance(batch, list):
            raise ValueError("GitHub returned an incomplete inventory")
        result.extend(batch)
        if len(batch) < 100:
            return result
    raise ValueError("GitHub inventory exceeded pagination boundary")


def snapshot(items, date):
    public = [r for r in items if r.get("private") is False and not r.get("fork") and not r.get("archived")]
    stars = {}
    for repo in public:
        name, count = repo["name"], repo["stargazers_count"]
        if name in stars or not isinstance(count, int) or count < 0:
            raise ValueError("Invalid or duplicate repository")
        stars[name] = count
    if "spool" not in stars:
        raise ValueError("Spool missing; refusing to publish a partial snapshot")
    return {"date": date, "repositories": len(stars), "total": sum(stars.values()), "spool": stars["spool"],
            "featured": {name: stars[name] for name in FEATURED if name in stars}}


def update_history(history, current):
    # One observed snapshot per UTC day, replacing same-day observations.
    unique = {row["date"]: row for row in history}
    if unique and current["date"] < max(unique):
        raise ValueError("Refusing to rewrite past observations")
    unique[current["date"]] = current
    return [unique[key] for key in sorted(unique)]


def chart(history):
    cur = history[-1]
    esc = html.escape
    featured = list(cur["featured"].items())
    n = len(history)
    scale = max(1, *[row["total"] for row in history])
    def coord(i, value):
        return (42 + (i / max(1, n - 1)) * 390, 323 - value * 140 / scale)
    total = [coord(i, row["total"]) for i, row in enumerate(history)]
    spool = [coord(i, row["spool"]) for i, row in enumerate(history)]
    def line(points, color):
        poly = " ".join(f"{x:.1f},{y:.1f}" for x,y in points)
        x,y = points[-1]
        return f'<polyline points="{poly}" stroke="{color}" stroke-width="3" fill="none"/><circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{color}"/>'
    bars = []
    for i, (name, count) in enumerate(featured):
        y = 180 + i*30
        width = count / max(1, *(v for _,v in featured)) * 175
        bars.append(f'<text x="490" y="{y+13}" font-size="17" fill="#d6def1">{esc(name)}</text><rect x="655" y="{y}" width="175" height="15" rx="7.5" fill="#242e46"/><rect x="655" y="{y}" width="{width:.1f}" height="15" rx="7.5" fill="{"#a2abff" if name=="spool" else "#586a9d"}"/><text x="856" y="{y+13}" text-anchor="end" font-size="17" fill="#f4f6ff">{count}</text>')
    trend_note = "Tracking starts today; growth appears as snapshots accumulate." if n == 1 else f"{history[0]['date']} → {cur['date']} · {n} observed days"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 400" role="img" aria-labelledby="title desc"><title id="title">Ashlr open-source GitHub stars</title><desc id="desc">{cur['total']} combined stars across {cur['repositories']} active public non-fork repositories; Spool {cur['spool']} stars. Measured {cur['date']} UTC. Not a count of unique people.</desc><rect width="900" height="400" rx="18" fill="#101827"/><rect x=".5" y=".5" width="899" height="399" rx="17.5" fill="none" stroke="#33415c"/>
<g font-family="system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif">
<text x="36" y="35" font-size="17" font-weight="600" fill="#a3aeff" letter-spacing="2">OPEN SOURCE / COMMUNITY</text><text x="864" y="35" font-size="16" text-anchor="end" fill="#a9b6cd">UTC {cur['date']}</text>
<text x="36" y="91" font-size="49" font-weight="700" fill="#f1f4ff">{cur['total']}</text><text x="36" y="117" font-size="18" fill="#a9b6cd">combined stars</text>
<text x="340" y="91" font-size="49" font-weight="700" fill="#a2abff">{cur['spool']}</text><text x="340" y="117" font-size="18" fill="#a9b6cd">Spool stars</text>
<text x="643" y="91" font-size="49" font-weight="700" fill="#f1f4ff">{cur['repositories']}</text><text x="643" y="117" font-size="18" fill="#a9b6cd">active public repos</text>
<path d="M36 140H864M460 155V337" stroke="#33415c"/>
<text x="40" y="170" font-size="17" font-weight="600" fill="#d6def1">{"First measured snapshot" if n==1 else "Observed star growth"}</text>
<text x="490" y="170" font-size="17" font-weight="600" fill="#d6def1">Featured repositories</text>
<path d="M42 183H432M42 253H432M42 323H432" stroke="#28364e" stroke-dasharray="3 6"/>
{line(total,"#a2abff")}{line(spool,"#5bdcc5")}
<circle cx="43" cy="347" r="4" fill="#a2abff"/><text x="55" y="353" font-size="15" fill="#a9b6cd">Ashlr total</text><circle cx="170" cy="347" r="4" fill="#5bdcc5"/><text x="182" y="353" font-size="15" fill="#a9b6cd">Spool</text>
{''.join(bars)}<text x="36" y="380" font-size="15" fill="#a9b6cd">{esc(trend_note)}</text>
</g></svg>"""


def markdown_summary(readme, history):
    current = history[-1]
    label = "First measured snapshot" if len(history) == 1 else "Latest measured snapshot"
    line = (f"**{label} ({current['date']} UTC):** {current['total']} combined stars "
            f"across {current['repositories']} active public Ashlr repositories; Spool: {current['spool']} stars.")
    start, end = "<!-- metrics-summary:start -->", "<!-- metrics-summary:end -->"
    if readme.count(start) != 1 or readme.count(end) != 1 or readme.index(start) > readme.index(end):
        raise ValueError("Missing or ambiguous public metrics summary markers")
    front, rest = readme.split(start)
    _, back = rest.split(end)
    return front + start + "\n" + line + "\n" + end + back


def main():
    date = dt.datetime.now(dt.timezone.utc).date().isoformat()
    entries = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else repos()
    current = snapshot(entries, date)
    prior = json.loads(HISTORY.read_text()) if HISTORY.exists() else []
    history = update_history(prior, current)
    svg = chart(history)
    readme = ROOT / "README.md"
    updated = markdown_summary(readme.read_text(), history)
    HISTORY.write_text(json.dumps(history, indent=2) + "\n")
    (OUT / "community.svg").write_text(svg + "\n")
    readme.write_text(updated)


if __name__ == "__main__":
    main()
