#!/usr/bin/env python3
"""Builds the Remielle-style profile cards + README.md from live GitHub data.
Usage:  GITHUB_TOKEN=... python scripts/generate.py      (real data)
        python scripts/generate.py --mock                 (offline preview)
Only the Python standard library is needed."""
import base64, datetime as dt, html, json, math, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
USER = CFG["username"]

CW = 412        # card width
INK, DIM, LILAC, CORAL, ROSE = "#34284f", "#6c6088", "#b8a8e3", "#ee6a80", "#b52d4c"
LANG_TINT = ["#ee6a80", "#8f7fd0", "#f4a3b3", "#b8a8e3", "#6c6088"]
FONTS = json.load(open(os.path.join(ROOT, "assets/fonts.json")))    # Bodoni Moda, Barlow Semi Condensed (OFL)
LANG_FALLBACK = {"JavaScript": "#f1e05a", "TypeScript": "#3178c6", "CSS": "#a78bca",
                 "Python": "#3572a5", "HTML": "#e34c26", "C": "#8a8a8a"}

def esc(s): return html.escape(str(s), quote=True)

# ------------------------------------------------------------------ data
QUERY = """
query($login:String!){
  user(login:$login){
    createdAt
    followers{totalCount}
    following{totalCount}
    repositories(first:100, ownerAffiliations:OWNER, privacy:PUBLIC,
                 orderBy:{field:STARGAZERS, direction:DESC}){
      totalCount
      nodes{
        name url description stargazerCount isFork pushedAt
        languages(first:10, orderBy:{field:SIZE, direction:DESC}){
          edges{size node{name color}}
        }
      }
    }
    contributionsCollection{
      contributionCalendar{
        totalContributions
        weeks{contributionDays{date weekday contributionCount}}
      }
    }
  }
}"""

def fetch():
    tok = os.environ.get("GITHUB_TOKEN")
    if not tok:
        sys.exit("GITHUB_TOKEN is not set (use --mock for an offline preview)")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json",
                 "User-Agent": "profile-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit(json.dumps(data["errors"]))
    return data["data"]["user"]

def mock():
    import random
    random.seed(4)
    today = dt.date(2026, 12, 6)
    start = today - dt.timedelta(days=today.weekday() + 1 + 52 * 7)  # a Sunday
    weeks, d = [], start
    while d <= today:
        days = []
        for _ in range(7):
            if d > today: break
            n = random.choice([0] * 12 + [1, 2, 3, 6]) if d.month in (5, 6, 8, 9, 10) else 0
            days.append({"date": d.isoformat(), "weekday": (d.weekday() + 1) % 7, "contributionCount": n})
            d += dt.timedelta(days=1)
        weeks.append({"contributionDays": days})
    weeks[-1]["contributionDays"][-1]["contributionCount"] = 3
    L = lambda *a: {"edges": [{"size": s, "node": {"name": n, "color": c}} for n, s, c in a]}
    repos = [
        dict(name="f1-race-predictor", url="https://github.com/Kummorrii/f1-race-predictor", description=None, stargazerCount=4, isFork=False, pushedAt="2026-10-01", languages=L(("Python", 9000, "#3572a5"))),
        dict(name="Kummorrii", url="https://github.com/Kummorrii/Kummorrii", description=None, stargazerCount=2, isFork=False, pushedAt="2026-12-06", languages=L()),
        dict(name="Project-Cosima", url="https://github.com/Kummorrii/Project-Cosima", description=None, stargazerCount=2, isFork=False, pushedAt="2026-09-01", languages=L(("TypeScript", 7000, "#3178c6"), ("CSS", 4000, "#563d7c"))),
        dict(name="asa-g", url="https://github.com/Kummorrii/asa-g", description="suepr gps by g", stargazerCount=2, isFork=False, pushedAt="2026-08-01", languages=L(("JavaScript", 12000, "#f1e05a"))),
        dict(name="Personal-Website", url="https://github.com/Kummorrii/Personal-Website", description="My personal website :D", stargazerCount=1, isFork=False, pushedAt="2026-07-01", languages=L(("JavaScript", 8000, "#f1e05a"), ("HTML", 300, "#e34c26"))),
        dict(name="Orlanes-Version-c-command-line-projects", url="https://github.com/Kummorrii/Orlanes-Version-c-command-line-projects", description="C command line projects", stargazerCount=1, isFork=True, pushedAt="2026-11-01", languages=L(("C", 3000, "#555555"))),
    ]
    return {"createdAt": "2026-05-12T00:00:00Z", "followers": {"totalCount": 8}, "following": {"totalCount": 2},
            "repositories": {"totalCount": 7, "nodes": repos},
            "contributionsCollection": {"contributionCalendar": {"totalContributions": 142, "weeks": weeks}}}

# ------------------------------------------------------------------ derived
def derive(u):
    repos = u["repositories"]["nodes"]
    stars = sum(r["stargazerCount"] for r in repos)
    days = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    counts = [d["contributionCount"] for d in days]
    cur, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0: i -= 1          # today may simply not have happened yet
    while i >= 0 and counts[i] > 0: cur += 1; i -= 1
    best = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        best = max(best, run)
    active = sum(1 for c in counts if c > 0)
    created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc) if "--mock" not in sys.argv else dt.datetime(2026, 12, 6, tzinfo=dt.timezone.utc)
    months = max(0, (now.year - created.year) * 12 + now.month - created.month)
    uptime = f"{months} months on GitHub" if months < 12 else f"{months // 12} yr {months % 12} mo on GitHub"
    # languages by bytes, own (non-fork) repos only
    tot = {}
    for r in repos:
        if r["isFork"]: continue
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            t = tot.setdefault(n, [0, e["node"]["color"] or LANG_FALLBACK.get(n, "#8b949e")])
            t[0] += e["size"]
    s = sum(v[0] for v in tot.values()) or 1
    langs = sorted(((n, round(100 * v[0] / s), v[1]) for n, v in tot.items()), key=lambda x: -x[1])[:5]
    projects = [r for r in repos if r["name"].lower() != USER.lower()]
    projects.sort(key=lambda r: r["pushedAt"] or "", reverse=True)      # newest first...
    projects.sort(key=lambda r: -r["stargazerCount"])                   # ...then most stars first
    featured = CFG.get("featured", [])                                  # ...after the ones picked in config.json
    projects.sort(key=lambda r: featured.index(r["name"]) if r["name"] in featured else len(featured))
    projects = projects[: CFG.get("max_projects", 6)]
    return dict(stars=stars, cur=cur, best=best, active=active, uptime=uptime, langs=langs,
                projects=projects, days=days, total=u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
                synced=now.strftime("%Y-%m-%d"))

# ------------------------------------------------------------------ svg helpers
# Each card is CW wide. GitHub puts two next to each other on a computer and one per row on a
# phone, so the text never shrinks much. Only the hero has a separate wide version.
def svg(w, h, body, fonts="SX", css=""):
    faces = "".join(f"@font-face{{font-family:{k};src:url(data:font/woff2;base64,{FONTS[k]}) format('woff2')}}" for k in fonts)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><style>{faces}'
            f'text{{font:17px S,"Arial Narrow",Arial,sans-serif;fill:{INK}}}.x{{font-family:X,"Arial Narrow",Arial,sans-serif;font-weight:700}}'
            f'.b{{font-family:B,Georgia,serif;font-style:italic;font-weight:800}}{css}</style>'
            f'<defs><linearGradient id="pearl" x2="1" y2="1"><stop stop-color="#fffdfe"/><stop offset=".55" stop-color="#f8f2fb"/>'
            f'<stop offset="1" stop-color="#e6dcf6"/></linearGradient></defs>' + "\n".join(body) + "</svg>")

def text(x, y, s, size=17, cls="", fill=INK, extra=""):
    return f'<text x="{x}" y="{y}" class="{cls}" style="font-size:{size}px;fill:{fill}" {extra}>{esc(s)}</text>'

def wrap(s, width, lines):
    """Splits text into at most `lines` lines of about `width` characters."""
    out, line = [], ""
    for word in s.split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line); line = word
        else: line = f"{line} {word}".strip()
    out.append(line)
    if len(out) > lines: out = out[:lines]; out[-1] = out[-1][: width - 1].rstrip(" ,.") + "…"
    return out

def star(x, y, r, fill="#fff", cls=""):
    """The four-point star of her hair clip."""
    k = r * .16
    return (f'<path class="{cls}" fill="{fill}" d="M{x} {y-r}Q{x+k} {y-k} {x+r*.72} {y}Q{x+k} {y+k} {x} {y+r}'
            f'Q{x-k} {y+k} {x-r*.72} {y}Q{x-k} {y-k} {x} {y-r}Z"/>')

def rapier(x, y, n):
    return (f'<g transform="translate({x} {y})"><path fill="{INK}" d="M0-2H26V2H0Z"/><circle r="4" fill="{CORAL}"/>'
            f'<path fill="none" stroke="{INK}" stroke-width="2.5" d="M14 7C26 10 31 4 30 0C31-4 26-10 14-7"/>'
            f'<path fill="{LILAC}" d="M31-2.6L{n} 0L31 2.6Z"/><path fill="#fff" d="M31-2.6L{n} 0L31 0Z"/></g>')

def blade(angle, n, w, fill, ring=0):
    """One feather, pointing right from the shoulder, then turned by angle."""
    o = (f'<path fill="{fill}" stroke="#7d70ab" stroke-width="1.3" stroke-linejoin="round" '
         f'd="M0 {-w*.2:.1f}C{n*.25:.1f} {-w*.75:.1f} {n*.68:.1f} {-w*.55:.1f} {n} 0C{n*.72:.1f} {w*.28:.1f} {n*.4:.1f} {w*.5:.1f} 0 {w*.3:.1f}Z"/>'
         f'<path fill="none" stroke="#b9aedb" stroke-width="1" d="M{n*.16:.1f} {-w*.12:.1f}Q{n*.6:.1f} {-w*.3:.1f} {n*.93:.1f} 0"/>')
    if ring:
        o += (f'<g transform="translate({n*.5:.1f} {-w*.12:.1f}) rotate(-4)"><ellipse rx="{ring*2.5:.1f}" ry="{ring}" fill="#a79cca"/>'
              f'<path fill="{CORAL}" d="M{-ring*1.7:.1f} {-ring*.62:.1f}H{ring*.9:.1f}L{ring*1.5:.1f} {ring*.62:.1f}H{-ring*1.1:.1f}Z"/>'
              f'<path fill="#ffc9d2" d="M{-ring*1.7:.1f} {-ring*.62:.1f}H{ring*.9:.1f}l2 2H{-ring*1.5:.1f}Z"/></g>')
    return f'<g transform="rotate({angle})">{o}</g>'

def wings(cx, cy, k):
    soft = [(70, 128, 40), (57, 150, 44), (44, 166, 46), (31, 178, 46)]
    hard = [(14, 190, 50, 6), (-2, 216, 56, 7), (-17, 242, 62, 8), (-32, 268, 70, 9.5)]
    one = "".join(blade(a, n, w, "url(#down)") for a, n, w in soft) + "".join(blade(a, n, w, "url(#steel)", r) for a, n, w, r in hard)
    side = lambda flip: f'<g transform="translate({cx} {cy}) scale({-k if flip else k} {k})"><g class="wing">{one}</g></g>'
    return side(False) + side(True)

HERO_DEFS = """<defs><linearGradient id="sky" x1=".1" x2=".75" y2="1"><stop stop-color="#8f7fd0"/><stop offset=".5" stop-color="#c9a9e0"/><stop offset="1" stop-color="#ffb9c4"/></linearGradient>
<linearGradient id="steel"><stop stop-color="#cfd3e6"/><stop offset=".45" stop-color="#fff"/><stop offset="1" stop-color="#d9d5ee"/></linearGradient>
<linearGradient id="down"><stop stop-color="#cbbcec"/><stop offset=".5" stop-color="#fbf7ff"/><stop offset="1" stop-color="#f6c6d6"/></linearGradient>
<radialGradient id="glow"><stop stop-color="#fff" stop-opacity=".85"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>"""
HERO_CSS = """.wing{animation:w 5s ease-in-out infinite alternate}@keyframes w{from{transform:rotate(3deg)}to{transform:rotate(-4deg)}}
.tw{animation:t 3.2s ease-in-out infinite alternate}.tw.l{animation-delay:-1.9s}@keyframes t{from{opacity:.25}to{opacity:1}}
@media (prefers-reduced-motion:reduce){.wing,.tw{animation:none}}"""

def portrait(cx, cy, r, k):
    return (f'<circle cx="{cx}" cy="{cy}" r="{r*2.3:.0f}" fill="url(#glow)"/>' + wings(cx, cy + 6, k)
            + f'<circle cx="{cx}" cy="{cy}" r="{r+7}" fill="#fff"/><circle cx="{cx}" cy="{cy}" r="{r+3}" fill="{CORAL}"/>'
            f'<clipPath id="face"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
            f'<image href="data:image/jpeg;base64,{read_avatar()}" x="{cx-r}" y="{cy-r}" width="{2*r}" height="{2*r}" clip-path="url(#face)"/>'
            + star(cx + r * .8, cy - r * .74, 21, "#7d70ab") + star(cx + r * .8, cy - r * .74, 17))

def read_avatar():
    return base64.b64encode(open(os.path.join(ROOT, CFG["avatar"]), "rb").read()).decode()

# ------------------------------------------------------------------ cards
def hero_text(u, d, x, y, w):
    first, _, last = CFG["name"].rpartition(" ")
    o = [text(x, y, first, 27, "b"), text(x - 3, y + 62, last, 72, "b"), rapier(x + 4, y + 90, w - 4)]
    y += 126
    for label, value in [("Role", CFG["role"]), ("School", CFG["school"]), ("Status", CFG["status"]),
                         ("Currently", CFG["currently"]), ("Here for", d["uptime"].replace(" on GitHub", ""))]:
        o += [text(x, y, label, 17, "x", ROSE), text(x + 78, y, value)]
        y += 26
    y += 22
    for i, (label, n) in enumerate([("repos", u["repositories"]["totalCount"]), ("stars", d["stars"]), ("followers", u["followers"]["totalCount"])]):
        sx = x + i * w / 3
        o += [text(sx, y + 12, n, 38, "b"), text(sx + 12 + 20 * len(str(n)), y + 12, label)]
    return o

def sky(w, h, panel):
    return [HERO_DEFS, f'<clipPath id="card"><rect x="4" y="4" width="{w-8}" height="{h-8}" rx="22"/></clipPath><g clip-path="url(#card)">',
            f'<path fill="url(#sky)" d="M0 0H{w}V{h}H0Z"/><path fill="url(#pearl)" d="{panel}"/>']

def card_hero(u, d):
    h = 664
    return svg(CW, h, sky(CW, h, f"M0 320L{CW} 262V{h}H0Z") + [star(206, 40, 11, cls="tw"), star(40, 236, 9, cls="tw l"), star(376, 226, 7, cls="tw")]
               + [portrait(CW / 2, 172, 68, .88)] + hero_text(u, d, 30, 344, CW - 60) + ["</g>"], "SXB", HERO_CSS)

def card_hero_wide(u, d):
    w, h = 2 * CW + 4, 384
    return svg(w, h, sky(w, h, f"M480 0H{w}V{h}H398Z") + [star(40, 250, 12, cls="tw"), star(218, 44, 10, cls="tw l"), star(112, 340, 9, cls="tw l")]
               + [portrait(218, 206, 80, .92)] + hero_text(u, d, 476, 62, 340) + ["</g>"], "SXB", HERO_CSS)

def pearl(h):
    return f'<rect x="4.75" y="4.75" width="{CW-9.5}" height="{h-9.5}" rx="18" fill="url(#pearl)" stroke="{LILAC}" stroke-width="1.5"/>'

def card_project(r):
    h = 138
    name = r["name"] if len(r["name"]) <= 27 else r["name"][:26] + "…"
    desc = CFG.get("descriptions", {}).get(r["name"]) or r["description"] or ""
    lang = (r["languages"]["edges"] or [{"node": {"name": "", "color": None}}])[0]["node"]
    o = [pearl(h), f'<clipPath id="c"><rect x="5.5" y="5.5" width="{CW-11}" height="{h-11}" rx="17"/></clipPath><g clip-path="url(#c)">'
         f'<path fill="{LILAC}" opacity=".35" d="M{CW} 84C372 92 330 112 300 {h}H{CW}Z"/><path fill="#fff" d="M{CW} 103C384 108 352 120 332 {h}H{CW}Z"/></g>',
         text(24, 40, name, 25, "x")]
    o += [text(24, 65 + i * 21, l) for i, l in enumerate(wrap(desc, 47, 2))]
    if lang["name"]:
        o += [f'<circle cx="30" cy="112" r="6" fill="{lang["color"] or LANG_FALLBACK.get(lang["name"], DIM)}"/>', text(43, 118, lang["name"], 16, "x", DIM)]
    if r["stargazerCount"]:
        o += [star(CW - 50, 112, 11, CORAL), text(CW - 38, 118, r["stargazerCount"], 17, "x")]
    return svg(CW, h, o)

PANEL = 274
def card_langs(d):
    o = [pearl(PANEL), text(24, 46, "Languages", 30, "b")]
    bx, bw = 24, CW - 48
    for i, (n, p, c) in enumerate(d["langs"]):
        y = 76 + i * 37
        o += [text(bx, y, n, 17, "x"), text(bx + bw, y, f"{p}%", 17, "", DIM, 'text-anchor="end"'),
              f'<path fill="{LILAC}" opacity=".45" d="M{bx} {y+7}H{bx+bw}L{bx+bw-6} {y+14}H{bx}Z"/>',
              f'<path fill="{LANG_TINT[i]}" d="M{bx} {y+7}H{bx+max(bw*p/100, 10):.0f}l-6 7H{bx}Z"/>']
    return svg(CW, PANEL, o, "SXB")

def card_activity(d):
    o = [pearl(PANEL), text(24, 46, "Activity", 30, "b"), text(CW - 24, 46, f'updated {d["synced"]}', 15, "", DIM, 'text-anchor="end"')]
    by_week = {}
    for x in d["days"]:
        date = dt.date.fromisoformat(x["date"])
        by_week.setdefault(date - dt.timedelta(days=(date.weekday() + 1) % 7), {})[x["weekday"]] = x["contributionCount"]
    weeks = sorted(by_week)[-22:]
    mx = max([c for w in weeks for c in by_week[w].values()] + [1])
    shades = ["#e4dcf3", "#f9bfca", "#f58fa2", CORAL, "#b52d4c"]
    for ci, w in enumerate(weeks):
        for wd, c in by_week[w].items():
            o.append(f'<rect x="{24+ci*17}" y="{64+wd*17}" width="13" height="13" rx="3" fill="{shades[0 if c == 0 else max(1, math.ceil(4*c/mx))]}"/>')
    for i, (n, label) in enumerate([(d["total"], "contributions"), (d["active"], "active days"), (d["best"], "day best streak")]):
        o += [text(24 + i * 128, 226, n, 34, "b"), text(24 + i * 128, 248, label, 16, "", DIM)]
    return svg(CW, PANEL, o, "SXB")

BUTTON = 152
def button(label):
    return svg(BUTTON, 52, [f'<path fill="url(#pearl)" stroke="{LILAC}" stroke-width="1.5" d="M20 5H{BUTTON-5}L{BUTTON-20} 47H5Z"/>',
                            star(31, 26, 9, CORAL), text(45, 32, label, 18, "x")])

# ------------------------------------------------------------------ main
def write(path, content):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8", newline="\n").write(content)

def main():
    u = mock() if "--mock" in sys.argv else fetch()
    d = derive(u)
    write("assets/hero.svg", card_hero(u, d))
    write("assets/hero-wide.svg", card_hero_wide(u, d))
    for i, r in enumerate(d["projects"]): write(f"assets/project-{i}.svg", card_project(r))
    for j in range(len(d["projects"]), 12):      # drop stale cards
        p = os.path.join(ROOT, f"assets/project-{j}.svg")
        if os.path.exists(p): os.remove(p)
    write("assets/languages.svg", card_langs(d))
    write("assets/activity.svg", card_activity(d))

    links = [("Portfolio", CFG["website"])] if CFG.get("website") else []
    if CFG.get("email"): links.append(("Email", f"mailto:{CFG['email']}"))
    links += [(s["label"], s["url"]) for s in CFG.get("socials", [])]
    btn = []
    for i, (lab, url) in enumerate(links):
        write(f"assets/link-{i}.svg", button(lab))
        btn.append(f'<a href="{esc(url)}"><img src="assets/link-{i}.svg" width="{BUTTON}" alt="{esc(lab)}" /></a>')
    cards = "\n".join(f'<a href="{esc(r["url"])}"><img src="assets/project-{i}.svg" width="{CW-4}" alt="{esc(r["name"])}" /></a>'
                      for i, r in enumerate(d["projects"]))
    nl = "\n"
    write("README.md", f"""<div align="center">

<picture>
<source media="(min-width: 1012px)" srcset="assets/hero-wide.svg">
<img src="assets/hero.svg" width="{2*CW+4}" alt="{esc(CFG['name'])}, {esc(CFG['role'])}. {esc(CFG['school'])}" />
</picture>

{nl.join(btn)}

<h3>Projects</h3>

{cards}

<h3>Stats</h3>

<img src="assets/languages.svg" width="{CW-4}" alt="Languages: {esc(', '.join(f'{n} {p}%' for n, p, _ in d['langs']))}" />
<img src="assets/activity.svg" width="{CW-4}" alt="{d['total']} contributions in the last year" />

</div>
""")
    print("ok:", len(d["projects"]), "projects,", d["total"], "contributions, streak", d["cur"])

if __name__ == "__main__":
    main()
