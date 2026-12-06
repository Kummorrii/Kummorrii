#!/usr/bin/env python3
"""Builds the terminal-style profile cards + README.md from live GitHub data.
Usage:  GITHUB_TOKEN=... python scripts/generate.py      (real data)
        python scripts/generate.py --mock                 (offline preview)
Only the Python standard library is needed."""
import base64, datetime as dt, html, json, math, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
USER = CFG["username"]

W = 900
GAP = 10
CARD, BORDER, ROWLINE = "#0d1117", "#30363d", "#21262d"
TXT, DIM, ACC, GRN, PINK = "#c9d1d9", "#6e7681", "#58a6ff", "#3fb950", "#f4a6c6"
FONT = "'SF Mono','Cascadia Code',Consolas,'Courier New',monospace"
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
    projects = projects[: CFG.get("max_projects", 6)]
    return dict(stars=stars, cur=cur, best=best, active=active, uptime=uptime, langs=langs,
                projects=projects, days=days, total=u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
                synced=now.strftime("%Y-%m-%d"))

# ------------------------------------------------------------------ svg helpers
def svg(w, h, body):
    h += GAP   # transparent bottom margin so stacked cards never touch
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<style>.m{{font:14px {FONT}}}.s{{font:12px {FONT}}}.big{{font:bold 26px {FONT}}}'
            f'.blink{{animation:b 1s steps(2) infinite}}@keyframes b{{50%{{opacity:0}}}}</style>'
            + "\n".join(body) + "</svg>")

def frame(h, stroke=BORDER):
    return f'<rect x="2" y="2" width="{W-4}" height="{h-4}" rx="10" fill="{CARD}" stroke="{stroke}" stroke-width="1.5"/>'

def titlebar():
    o = [f'<path d="M2 36 H{W-2}" stroke="{BORDER}"/>']
    for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        o.append(f'<circle cx="{24+i*18}" cy="19" r="5" fill="{c}"/>')
    return o

def prompt(cmd, y=64):
    return (f'<text x="24" y="{y}" class="m" fill="{TXT}"><tspan fill="{GRN}">$</tspan> {esc(cmd)}'
            f'<tspan fill="{GRN}" class="blink"> █</tspan></text>')

def read_avatar():
    p = os.path.join(ROOT, CFG["avatar"])
    return base64.b64encode(open(p, "rb").read()).decode()

# ------------------------------------------------------------------ cards
def card_neofetch(u, d):
    X, V = 320, 490
    rows = []   # (kind, ...)
    rows += [("head", f"{USER.lower()}@github"),
             ("kv", "Name", CFG["name"]), ("kv", "Role", CFG["role"]), ("kv", "School", CFG["school"]),
             ("kv", "Status", CFG["status"]), ("kv", "Uptime", d["uptime"]),
             ("kv", "Languages", ", ".join(n for n, _, _ in d["langs"]) or "-"),
             ("kv", "Currently", CFG["currently"]), ("gap",), ("head", "Contact")]
    if CFG.get("email"): rows.append(("kv", "Email", CFG["email"]))
    rows.append(("kv", "GitHub", f"github.com/{USER}"))
    for s in CFG.get("socials", []): rows.append(("kv", s["label"], s.get("display") or s["url"].replace("https://", "").replace("http://", "").rstrip("/")))
    rows += [("gap",), ("head", "GitHub Stats"),
             ("kv2", "Repos", u["repositories"]["totalCount"], "Stars", d["stars"]),
             ("kv2", "Followers", u["followers"]["totalCount"], "Following", u["following"]["totalCount"]),
             ("kv2", "Contributions", d["total"], "Active days", d["active"])]
    o, y = [], 66
    for r in rows:
        if r[0] == "head":
            o.append(f'<text x="{X}" y="{y}" class="m" fill="{ACC}" font-weight="bold">{esc(r[1])}</text>')
            o.append(f'<path d="M{X+len(r[1])*8.4+10} {y-4} H{W-24}" stroke="{BORDER}"/>'); y += 22
        elif r[0] == "kv":
            o.append(f'<text x="{X}" y="{y}" class="m" fill="{ACC}">{esc(r[1])}</text><text x="{V}" y="{y}" class="m" fill="{TXT}">{esc(r[2])}</text>'); y += 19
        elif r[0] == "kv2":
            o.append(f'<text x="{X}" y="{y}" class="m" fill="{ACC}">{r[1]}</text><text x="{V}" y="{y}" class="m" fill="{TXT}">{r[2]}</text>'
                     f'<text x="{V+130}" y="{y}" class="m" fill="{ACC}">{r[3]}</text><text x="{V+240}" y="{y}" class="m" fill="{TXT}">{r[4]}</text>'); y += 19
        else: y += 9
    h = max(y + 20, 330)
    head = [frame(h, PINK),
            f'<text x="24" y="34" class="m" fill="{TXT}"><tspan fill="{GRN}">{USER.lower()}@github</tspan>:<tspan fill="{ACC}">~</tspan>$ neofetch</text>',
            '<clipPath id="c"><rect x="24" y="56" width="260" height="260" rx="14"/></clipPath>',
            f'<rect x="22" y="54" width="264" height="264" rx="15" fill="none" stroke="{PINK}" stroke-width="2"/>',
            f'<image href="data:image/jpeg;base64,{read_avatar()}" x="24" y="56" width="260" height="260" clip-path="url(#c)" preserveAspectRatio="xMidYMid slice"/>']
    return svg(W, h, head + o)

def card_projects_head():
    return svg(W, 84, [frame(84)] + titlebar() + [prompt("ls ~/projects")])

def card_row(r):
    desc = (r["description"] or "")
    if len(desc) > 38: desc = desc[:37] + "…"
    name = r["name"] + "/"
    if len(name) > 30: name = name[:29] + "…/"
    return svg(W, 48, [
        frame(48),
        f'<text x="24" y="29" class="m" fill="{DIM}">{"dr-x" if r["isFork"] else "drwx"}</text>',
        f'<rect x="80" y="16" width="16" height="16" rx="3" fill="{ACC}" opacity=".85"/>',
        f'<text x="106" y="29" class="m" fill="{ACC}" font-weight="bold" text-decoration="underline">{esc(name)}</text>',
        f'<text x="440" y="29" class="s" fill="{DIM}">{esc(desc)}</text>',
        f'<text x="{W-70}" y="29" class="m" fill="{GRN}" text-anchor="end">★</text>'
        f'<text x="{W-30}" y="29" class="m" fill="{GRN}" text-anchor="end">{r["stargazerCount"]}</text>'])

def card_langs(d):
    langs = d["langs"] or [("none yet", 0, DIM)]
    h = 84 + len(langs) * 34 + 8
    o = [frame(h)] + titlebar() + [prompt("cat languages.txt")]
    bx, bw = 180, W - 24 - 180 - 70
    for i, (n, p, c) in enumerate(langs):
        y = 108 + i * 34
        o += [f'<rect x="24" y="{y-13}" width="16" height="16" rx="3" fill="{c}"/>',
              f'<text x="50" y="{y}" class="m" fill="{TXT}" font-weight="bold">{esc(n)}</text>',
              f'<rect x="{bx}" y="{y-11}" width="{bw}" height="12" rx="6" fill="{ROWLINE}"/>',
              f'<rect x="{bx}" y="{y-11}" width="{max(bw*p/100, 10)}" height="12" rx="6" fill="{c}"/>',
              f'<text x="{W-24}" y="{y}" class="m" fill="{TXT}" text-anchor="end">{p}%</text>']
    return svg(W, h, o)

def card_gitlog(d):
    h = 268
    o = [frame(h)] + titlebar() + [prompt("git log --since=26.weeks")]
    # last 26 weeks, placed by weekday
    days = d["days"]
    by_week = {}
    for x in days:
        date = dt.date.fromisoformat(x["date"])
        sunday = date - dt.timedelta(days=(date.weekday() + 1) % 7)
        by_week.setdefault(sunday, {})[x["weekday"]] = x["contributionCount"]
    weeks = sorted(by_week)[-26:]
    mx = max([c for w in weeks for c in by_week[w].values()] + [1])
    colors = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
    for ci, w in enumerate(weeks):
        for wd, c in by_week[w].items():
            lvl = 0 if c == 0 else max(1, math.ceil(4 * c / mx))
            o.append(f'<rect x="{24+ci*20}" y="{92+wd*20}" width="16" height="16" rx="3" fill="{colors[lvl]}"/>')
    sx = 620
    for i, (k, v) in enumerate([("STREAK", f'{d["cur"]} day{"s" if d["cur"] != 1 else ""}'),
                                ("LONGEST", f'{d["best"]} day{"s" if d["best"] != 1 else ""}'),
                                ("CONTRIBUTIONS · LAST YEAR", str(d["total"]))]):
        o.append(f'<text x="{sx}" y="{98+i*50}" class="s" fill="{DIM}" letter-spacing="1">{k}</text>')
        o.append(f'<text x="{sx}" y="{122+i*50}" class="big" fill="{TXT}">{v}</text>')
    o.append(f'<text x="{W-24}" y="{h-14}" class="s" fill="{DIM}" text-anchor="end">synced {d["synced"]}</text>')
    return svg(W, h, o)

def button(label, color=ACC):
    w = max(120, len(label) * 9 + 56)
    return w, svg(w, 40, [
        f'<rect x="1.5" y="1.5" width="{w-3}" height="37" rx="10" fill="{CARD}" stroke="{BORDER}" stroke-width="1.5"/>',
        f'<circle cx="22" cy="20" r="5" fill="{color}"/>',
        f'<text x="38" y="25" class="m" fill="{TXT}">{esc(label)}</text>'])

# ------------------------------------------------------------------ main
def write(path, content):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(content)

def main():
    u = mock() if "--mock" in sys.argv else fetch()
    d = derive(u)
    write("assets/neofetch.svg", card_neofetch(u, d))
    write("assets/projects-head.svg", card_projects_head())
    for i, r in enumerate(d["projects"]): write(f"assets/project-{i}.svg", card_row(r))
    for j in range(len(d["projects"]), 12):      # drop stale rows
        p = os.path.join(ROOT, f"assets/project-{j}.svg")
        if os.path.exists(p): os.remove(p)
    write("assets/languages.svg", card_langs(d))
    write("assets/gitlog.svg", card_gitlog(d))

    links = []
    if CFG.get("email"): links.append(("Email", f"mailto:{CFG['email']}", "#f4a6c6"))
    links.append(("GitHub", f"https://github.com/{USER}", GRN))
    for s in CFG.get("socials", []): links.append((s["label"], s["url"], ACC))
    btn = []
    for i, (lab, url, col) in enumerate(links):
        w, s = button(lab, col); write(f"assets/link-{i}.svg", s)
        btn.append(f'<a href="{esc(url)}"><img src="assets/link-{i}.svg" height="40" alt="{esc(lab)}" /></a>')

    rows = "<br>\n".join(f'<a href="{esc(r["url"])}"><img src="assets/project-{i}.svg" width="100%" alt="{esc(r["name"])}" /></a>'
                         for i, r in enumerate(d["projects"]))
    readme = f"""<div align="center">

<img src="assets/neofetch.svg" width="100%" alt="{USER} neofetch" />

<br>

<img src="assets/projects-head.svg" width="100%" alt="ls ~/projects" />
<br>
{rows}

<br>

<img src="assets/languages.svg" width="100%" alt="languages" />

<br>

<img src="assets/gitlog.svg" width="100%" alt="git log" />

<br>

{"&nbsp;&nbsp;".join(btn)}

</div>
"""
    write("README.md", readme)
    print("ok:", len(d["projects"]), "projects,", d["total"], "contributions, streak", d["cur"])

if __name__ == "__main__":
    main()
