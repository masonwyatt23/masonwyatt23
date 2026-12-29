#!/usr/bin/env python3
"""Track public Ashlr GitHub stars using daily observed snapshots (no estimates)."""
import datetime as dt
import hashlib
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
        if name in stars or type(count) is not int or count < 0:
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


def record(history, current, now):
    # Keep the measurement time on identical reruns to avoid no-op commits.
    if history and history[-1].get("observed_at"):
        previous = history[-1].copy()
        observed = previous.pop("observed_at")
        if now < observed:
            raise ValueError("Refusing a stale reading")
        if current == previous:
            return history
    return update_history(history, dict(current, observed_at=now))


def observation_time(row):
    return row.get("observed_at", row["date"]).replace("T", " ").removesuffix("Z") + " UTC"


def chart(history):
    cur = history[-1]
    featured = sorted(cur["featured"].items(), key=lambda item: -item[1])
    peak = max(1, *(count for _, count in featured))
    bars = []
    for index, (name, count) in enumerate(featured):
        y = 126 + index * 52
        width = 356 * count / peak
        color = "gold" if name == "spool" else "iris"
        bars.append(f"""<g transform="translate(500 {y})">
<text font-size="21" font-weight="550">{html.escape(name)}</text>
<text x="356" text-anchor="end" font-size="22" font-weight="700">{count:,}</text>
<rect y="12" width="356" height="7" rx="3.5" fill="#293754"/>
<rect y="12" width="{width:.2f}" height="7" rx="3.5" fill="url(#{color})"/>
</g>""")
    note = "Tracking starts today"
    if len(history) > 1:
        prior = history[-2]
        total = cur["total"] - prior["total"]
        spool = cur["spool"] - prior["spool"]
        note = f'Since {prior["date"]}   ·   Ashlr {total:+,}   ·   Spool {spool:+,}'
    size = min(105, 440 // len(f'{cur["total"]:,}'))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 454" role="img" aria-labelledby="title desc">
<title id="title">Ashlr on GitHub</title>
<desc id="desc">{cur['total']} stars across {cur['repositories']} active public repositories, including {cur['spool']} for Spool. Observed {observation_time(cur)}. {note}.</desc>
<defs>
  <linearGradient id="sky" x2="1" y2="1"><stop stop-color="#101b34"/><stop offset="1" stop-color="#090f20"/></linearGradient>
  <radialGradient id="glow"><stop stop-color="#434ab1" stop-opacity=".48"/><stop offset="1" stop-color="#434ab1" stop-opacity="0"/></radialGradient>
  <linearGradient id="iris"><stop stop-color="#6570de"/><stop offset="1" stop-color="#a6baff"/></linearGradient>
  <linearGradient id="gold"><stop stop-color="#f59d42"/><stop offset="1" stop-color="#ffe39a"/></linearGradient>
</defs>
<rect width="900" height="454" rx="24" fill="url(#sky)"/>
<ellipse cx="236" cy="221" rx="236" ry="218" fill="url(#glow)"/>
<g font-family="system-ui, -apple-system, sans-serif" fill="#f4f6ff">
<path d="M42 21l5.1 10.2 11.3 1.7-8.2 8 2 11.2L42 46.8l-10.2 5.3 2-11.2-8.2-8 11.3-1.7z" fill="url(#gold)"/>
<text x="74" y="44" font-size="21" font-weight="700" letter-spacing="2">ASHLR ON GITHUB</text>
<text x="856" y="44" font-size="19" fill="#bdc9ea" text-anchor="end">{observation_time(cur)}</text>
<path d="M37 72H863M37 390H863" stroke="#33405e"/>
<g fill="none" stroke="#8498ff">
  <circle cx="232" cy="231" r="131" opacity=".22"/>
  <circle cx="232" cy="231" r="143" opacity=".35" stroke-dasharray="2 9"/>
  <ellipse cx="232" cy="231" rx="201" ry="95" transform="rotate(-20 232 231)" opacity=".48"/>
  <ellipse cx="232" cy="231" rx="195" ry="120" transform="rotate(19 232 231)" opacity=".22"/>
</g>
<g fill="#ffdc85">
  <path d="M382 114q1 14 15 15-14 1-15 15-1-14-15-15 14-1 15-15M83 296q1 10 11 11-10 1-11 11-1-10-11-11 10-1 11-11"/>
  <circle cx="55" cy="183" r="2.6"/><circle cx="320" cy="338" r="3"/>
</g>
<g fill="#a5b9ff"><circle cx="158" cy="123" r="4"/><circle cx="421" cy="225" r="3"/><circle cx="111" cy="347" r="2"/><circle cx="66" cy="233" r="2"/></g>
<g text-anchor="middle">
  <text x="232" y="239" font-size="{size}" font-weight="750" letter-spacing="-3">{cur['total']:,}</text>
  <text x="232" y="275" font-size="24" font-weight="600" fill="#ffe19b">combined stars</text>
  <text x="232" y="303" font-size="18" fill="#c0ccef">{cur['repositories']:,} active public repos</text>
</g>
<text x="500" y="96" font-size="15" letter-spacing="2" font-weight="650" fill="#aab9ec">FEATURED PROJECTS</text>
{''.join(bars)}
<text x="450" y="430" text-anchor="middle" font-size="20" font-weight="550" fill="#d4ddff">{note}</text>
</g></svg>"""


def markdown_summary(readme, history, svg=None):
    current = history[-1]
    label = "First measured snapshot" if len(history) == 1 else "Latest measured snapshot"
    version = hashlib.sha256(((svg or chart(history)) + "\n").encode()).hexdigest()[:12]
    image = f"https://raw.githubusercontent.com/masonwyatt23/masonwyatt23/main/assets/profile/community.svg?v={version}"
    line = (f"**{label} ({observation_time(current)})** · {current['total']:,} combined stars "
            f"across {current['repositories']:,} public Ashlr projects, including {current['spool']:,} for Spool.\n\n"
            f'<a href="https://github.com/orgs/ashlrai/repositories"><img src="{image}" width="900" '
            'alt="Ashlr stars by featured project and change since the previous observation." /></a>')
    start, end = "<!-- metrics-summary:start -->", "<!-- metrics-summary:end -->"
    if readme.count(start) != 1 or readme.count(end) != 1 or readme.index(start) > readme.index(end):
        raise ValueError("Missing or ambiguous public metrics summary markers")
    front, rest = readme.split(start)
    _, back = rest.split(end)
    return front + start + "\n" + line + "\n" + end + back


def main():
    entries = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else repos()
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    current = snapshot(entries, now[:10])
    prior = json.loads(HISTORY.read_text()) if HISTORY.exists() else []
    history = record(prior, current, now)
    svg = chart(history)
    readme = ROOT / "README.md"
    updated = markdown_summary(readme.read_text(), history, svg)
    HISTORY.write_text(json.dumps(history, indent=2) + "\n")
    (OUT / "community.svg").write_text(svg + "\n")
    readme.write_text(updated)


if __name__ == "__main__":
    main()
