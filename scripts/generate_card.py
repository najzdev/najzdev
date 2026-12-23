import json, os, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta

LOGIN = os.environ.get("GH_LOGIN", "najzdev")
NAME = os.environ.get("CARD_NAME", "Hamza Labbaalli")
TOKEN = os.environ.get("GH_TOKEN")
OUT = os.environ.get("OUT", "github-card.svg")


def gql(query):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data:
        sys.exit(str(data["errors"]))
    return data["data"]


def fetch():
    base = gql(f'''{{ user(login:"{LOGIN}") {{ createdAt
      pullRequests {{ totalCount }} issues {{ totalCount }}
      repositoriesContributedTo(first:1, contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]) {{ totalCount }}
      repositories(first:100, ownerAffiliations:OWNER, isFork:false) {{ nodes {{ stargazerCount }} }} }} }}''')["user"]
    first_year = int(base["createdAt"][:4])
    years = range(first_year, date.today().year + 1)
    parts = "\n".join(
        f'y{y}: contributionsCollection(from:"{y}-01-01T00:00:00Z", to:"{y}-12-31T23:59:59Z") '
        f'{{ totalCommitContributions restrictedContributionsCount contributionCalendar {{ totalContributions '
        f'weeks {{ contributionDays {{ date contributionCount }} }} }} }}'
        for y in years
    )
    cols = gql(f'{{ user(login:"{LOGIN}") {{ {parts} }} }}')["user"]
    days, commits, total = [], 0, 0
    for y in years:
        c = cols[f"y{y}"]
        commits += c["totalCommitContributions"] + c["restrictedContributionsCount"]
        total += c["contributionCalendar"]["totalContributions"]
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days.append((d["date"], d["contributionCount"]))
    days.sort()
    stars = sum(r["stargazerCount"] for r in base["repositories"]["nodes"])
    return dict(days=days, commits=commits, total=total, stars=stars,
                prs=base["pullRequests"]["totalCount"], issues=base["issues"]["totalCount"],
                contrib=base["repositoriesContributedTo"]["totalCount"])


def streaks(days):
    today = date.today().isoformat()
    longest, best_span, run, run_start, prev = 0, None, 0, None, None
    for d, n in days:
        if n > 0:
            if run == 0 or prev is None or (datetime.fromisoformat(d) - datetime.fromisoformat(prev)).days != 1:
                run, run_start = 0, d
            run += 1
            if run > longest:
                longest, best_span = run, (run_start, d)
            prev = d
        else:
            run, prev = 0, None
    # current streak (today with 0 doesn't break it yet)
    cur, cur_start = 0, None
    cd = {d: n for d, n in days}
    day = date.today()
    if cd.get(day.isoformat(), 0) == 0:
        day -= timedelta(days=1)
    while cd.get(day.isoformat(), 0) > 0:
        cur += 1
        cur_start = day
        day -= timedelta(days=1)
    return cur, cur_start, longest, best_span


def fmt(d):
    d = d if isinstance(d, date) else date.fromisoformat(d)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def short(n):
    return f"{n/1000:.1f}K" if n >= 1000 else str(n)


def rank(s):
    score = s["commits"] * 0.2 + s["prs"] * 3 + s["issues"] * 2 + s["stars"] * 2 + s["contrib"]
    for letter, t in (("S", 800), ("A+", 400), ("A", 200), ("B+", 100), ("B", 50)):
        if score >= t:
            return letter, min(0.95, 0.55 + score / 4000)
    return "C", 0.3


def render(s):
    cur, cur_start, longest, span = streaks(s["days"])
    first = next((d for d, n in s["days"] if n > 0), s["days"][0][0])
    cur_label = fmt(cur_start) + " - Present" if cur else fmt(date.today())
    long_label = f"{fmt(span[0])} - {fmt(span[1])}" if span else "-"
    letter, pct = rank(s)
    import math
    r = 40
    circ = 2 * math.pi * r
    logo_path = os.path.join(os.path.dirname(__file__), "..", "logo.svg")
    logo = ET.parse(logo_path).getroot().find("{http://www.w3.org/2000/svg}path")
    if logo is None:
        raise ValueError(f"Logo SVG has no path: {logo_path}")
    logo_svg = f'<path d="{logo.attrib["d"]}" fill="{logo.attrib["fill"]}" fill-rule="{logo.attrib["fill-rule"]}"/>'
    rows = [("Total Stars", s["stars"], '<path d="M0-6l1.8 3.7 4 .6-2.9 2.8.7 4L0 5.2l-3.6 1.9.7-4L-5.8-1.7l4-.6z" fill="none" stroke="#6DD0F7" stroke-width="1.2"/>'),
            ("Total Commits", short(s["commits"]), '<circle r="5.5" fill="none" stroke="#6DD0F7" stroke-width="1.2"/><path d="M0-3V0l2.5 1.5" fill="none" stroke="#6DD0F7" stroke-width="1.2"/>'),
            ("Total PRs", s["prs"], '<circle cx="-3" cy="-4" r="1.8" fill="none" stroke="#6DD0F7" stroke-width="1.2"/><circle cx="-3" cy="4" r="1.8" fill="none" stroke="#6DD0F7" stroke-width="1.2"/><circle cx="4" cy="4" r="1.8" fill="none" stroke="#6DD0F7" stroke-width="1.2"/><path d="M-3-2.2v4.4M4 2.2V-2l-2-2" fill="none" stroke="#6DD0F7" stroke-width="1.2"/>'),
            ("Total Issues", s["issues"], '<circle r="5.5" fill="none" stroke="#6DD0F7" stroke-width="1.2"/><path d="M0-3v3.5M0 2.8v.6" stroke="#6DD0F7" stroke-width="1.4"/>'),
            ("Contributed to", s["contrib"], '<rect x="-4.5" y="-5.5" width="9" height="11" rx="1.5" fill="none" stroke="#6DD0F7" stroke-width="1.2"/><path d="M-2 -2h4M-2 1h4" stroke="#6DD0F7" stroke-width="1.2"/>')]
    rows_svg = "".join(
        f'<g transform="translate(648,{92 + i*26})">{ic}<text x="14" y="4" class="sl">{lab}:</text>'
        f'<text x="118" y="4" class="sv">{val}</text></g>'
        for i, (lab, val, ic) in enumerate(rows))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="240" viewBox="0 0 960 240" role="img" aria-label="GitHub stats for {LOGIN}">
<style>
text{{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif}}
.num{{font-size:34px;font-weight:700;fill:#FF6B8B}}
.lab{{font-size:15px;fill:#FF6B8B}}
.date{{font-size:12px;fill:#fff}}
.sl{{font-size:12px;font-weight:600;fill:#fff}}
.sv{{font-size:12px;font-weight:700;fill:#fff}}
.name{{font-family:Georgia,'Times New Roman',serif;font-size:24px;font-weight:700;fill:#FF6B8B}}
</style>
<rect width="960" height="240" rx="10" fill="#2D2D3A"/>
<g transform="translate(24,24) scale(0.21875)">{logo_svg}</g>
<!-- total -->
<text x="105" y="118" text-anchor="middle" class="num">{s["total"]:,}</text>
<text x="105" y="148" text-anchor="middle" class="lab">Total Contributions</text>
<text x="105" y="178" text-anchor="middle" class="date">{fmt(first)} - Present</text>
<line x1="210" y1="45" x2="210" y2="195" stroke="#fff" stroke-opacity=".8"/>
<!-- current streak -->
<circle cx="315" cy="105" r="44" fill="none" stroke="#EB2CF0" stroke-width="6"/>
<rect x="297" y="55" width="36" height="16" fill="#2D2D3A"/>
<path transform="translate(315,60)" d="M0-10C4-4 8-2 8 4 8 9 4 12 0 12-4 12-8 9-8 4-8 0-5-2-4-6-2-4-1-6 0-10Z" fill="#2D2D3A" stroke="#EB2CF0" stroke-width="2.5" stroke-linejoin="round"/>
<text x="315" y="115" text-anchor="middle" style="font-size:32px;font-weight:700;fill:#6DD0F7">{cur}</text>
<text x="315" y="178" text-anchor="middle" style="font-size:15px;font-weight:700;fill:#EB2CF0">Current Streak</text>
<text x="315" y="200" text-anchor="middle" class="date">{cur_label}</text>
<line x1="420" y1="45" x2="420" y2="195" stroke="#fff" stroke-opacity=".8"/>
<!-- longest -->
<text x="520" y="118" text-anchor="middle" class="num">{longest}</text>
<text x="520" y="148" text-anchor="middle" class="lab">Longest Streak</text>
<text x="520" y="178" text-anchor="middle" class="date">{long_label}</text>
<!-- stats panel -->
<line x1="625" y1="30" x2="625" y2="210" stroke="#8A8A99" stroke-opacity=".6"/>
<text x="648" y="56" class="name">{NAME}</text>
{rows_svg}
<g transform="translate(885,140)">
<circle r="{r}" fill="none" stroke="#FF6B8B" stroke-opacity=".2" stroke-width="6"/>
<circle r="{r}" fill="none" stroke="#FF6B8B" stroke-width="6" stroke-linecap="round" stroke-dasharray="{circ*pct:.1f} {circ:.1f}" transform="rotate(-90)"/>
<text y="13" text-anchor="middle" style="font-size:36px;font-weight:600;fill:#fff">{letter}</text>
</g>
</svg>'''


if __name__ == "__main__":
    if os.environ.get("DEMO"):
        # static preview using numbers from the screenshot
        days = [("2022-09-29", 1), ("2024-09-30", 1)]
        s = dict(days=days, commits=4600, total=4686, stars=167, prs=3, issues=2, contrib=62)
        svg = render(s).replace("Sep 29, 2022 - Sep 29, 2022", "Sep 30, 2024 - Jan 9, 2025").replace(">1</text>\n<text x=\"520\"", ">102</text>\n<text x=\"520\"")
    else:
        if not TOKEN:
            sys.exit("Set GH_TOKEN")
        svg = render(fetch())
    open(OUT, "w", encoding="utf-8").write(svg)
