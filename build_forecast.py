"""Forecast the next five gameweeks: each match's game state, and what it means for players.

    python build_forecast.py [lineups.txt]

Run it once the gameweek's game states and scouting-app rows are in data/. lineups.txt is the
text of thedraftsociety.com/predicted-lineups (optional; it marks who is predicted to start).

How it works
  1. Team attack and defence ratings from xG in every match so far (recent ones count more,
     halving every 16 gameweeks, pulled towards average) give expected goals for each fixture.
  2. Those goal rates, minute by minute, give the time each side should lead, be level or trail.
  3. A player's form is his points per start (halving every 12 gameweeks, pulled towards the
     average for his position). Form and the two goal expectations give his projection.
  4. Where data/market_goals.csv has a match (goals and clean sheets from betting markets, typed in
     by hand), its goals replace step 1's. Ours are kept in the our_ columns, to compare later.
COEF was fitted on every start from 2024/25 GW13 to 2026/27 GW18. Refit it between seasons.

What is not in here: a player's own leading/level/trailing record. It was tested on 10,597
starts and didn't repeat from one half of a season to the other, and adding it made projections
slightly worse, so it stays on the minute-by-minute page as history.

Writes data/forecast_matches.csv and data/forecast_players.csv.
"""
import csv
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import expected_data

DATA = Path(__file__).parent / "data"
SEASONS = ["2024-25", "2025-26", "2026-27"]
CODES = expected_data.CODES
AHEAD = 5
# FPts per start = a + b * form + c * own expected goals + d * opponent's
COEF = {"D": (4.983, 0.707, 1.223, -3.032), "M": (-0.469, 0.993, 1.574, -1.247), "F": (-0.625, 0.634, 3.588, -1.095)}
# Our goal numbers run a little cautious: each extra goal we forecast has meant 1.08 real ones. COEF
# was fitted on ours, so market goals are brought to the same scale before the points are worked out.
CAUTION = 1.08
CLUBS = {"Arsenal": "ARS", "Aston Villa": "AVL", "Brighton": "BHA", "Bournemouth": "BOU", "Brentford": "BRE", "Chelsea": "CHE", "Coventry": "COV", "Crystal Palace": "CRY",
         "Everton": "EVE", "Fulham": "FUL", "Hull": "HUL", "Ipswich": "IPS", "Leeds": "LEE", "Liverpool": "LIV", "Man City": "MCI", "Manchester City": "MCI", "Man Utd": "MUN", "Man United": "MUN",
         "Manchester U": "MUN", "Newcastle": "NEW", "Nott": "NFO", "Sunderland": "SUN", "Spurs": "TOT", "Tottenham": "TOT"}


def shares(own, opp, steps=18, top=8):
    """Share of the match a side leads, is level and trails, from its and its opponent's expected goals."""
    weights = [0.8 + 0.4 * i / (steps - 1) for i in range(steps)]
    total = sum(weights)
    P = {(0, 0): 1.0}
    out = [0.0, 0.0, 0.0]
    for w in weights:
        a, b = own * w / total, opp * w / total
        Q = defaultdict(float)
        for (i, j), p in P.items():
            Q[i, j] += p * (1 - a - b); Q[min(i + 1, top), j] += p * a; Q[i, min(j + 1, top)] += p * b
        for S in (P, Q):
            for (i, j), p in S.items(): out[0 if i > j else 1 if i == j else 2] += p / 2
        P = Q
    n = sum(out)
    return [x / n for x in out]


def matches():
    """One row per team per match: (week, team, home, xG for, xG against). Weeks run across seasons."""
    xg = {}
    for i, y in enumerate(SEASONS):
        for r in expected_data.read(DATA / f"game_states_{y}.csv"):
            m = xg.setdefault((i * 38 + int(r["GW"]), r["Home"], r["Away"]), [0.0, 0.0])
            m[0] += float(r["HomexG"] or 0); m[1] += float(r["AwayxG"] or 0)
    return [row for (t, h, a), (x, z) in xg.items() for row in ((t, h, 1, x, z), (t, a, 0, z, x))]


def ratings(rows, now):
    wt = lambda t: 0.5 ** ((now - t) / 16)
    mean = lambda rs, k: sum(wt(r[0]) * r[k] for r in rs) / sum(wt(r[0]) for r in rs)
    mu = mean(rows, 3); home = mean([r for r in rows if r[2]], 3) / mu
    att, dfn = {}, {}
    for team in {r[1] for r in rows}:
        rs = [r for r in rows if r[1] == team]; n = sum(wt(r[0]) for r in rs)
        att[team] = (sum(wt(r[0]) * r[3] / (home if r[2] else 2 - home) for r in rs) + 6 * mu * 0.9) / (n + 6) / mu
        dfn[team] = (sum(wt(r[0]) * r[4] / (2 - home if r[2] else home) for r in rs) + 6 * mu * 1.1) / (n + 6) / mu
    return lambda team, opp, at_home: mu * att.get(team, 0.8) * dfn.get(opp, 1.2) * (home if at_home else 2 - home)


def form(now):
    """{player: (form, weighted starts)}, and each player's current club and position."""
    starts, who = [], {}
    for i, y in enumerate(SEASONS[:-1]):
        for r in expected_data.read(DATA / f"season_{y}_appearances.csv"):
            if r["started"] == "yes" and r["position"] != "G": starts.append((i * 38 + int(r["gw"]), r["player"], r["position"], float(r["total"])))
    i = len(SEASONS) - 1
    for r in expected_data.read(DATA / f"fantrax_gw_{SEASONS[-1]}.csv"):
        if r["Pos"] == "G": continue
        gw = int(r["GW"]); old = who.get(r["Player"])
        if r["Team"] and (not old or gw >= old[0]): who[r["Player"]] = (gw, r["Team"], r["Pos"])
        if str(r["GS"]) in ("1", "1.0"): starts.append((i * 38 + gw, r["Player"], r["Pos"], float(r["FPts"] or 0)))
    wt = lambda t: 0.5 ** ((now - t) / 12)
    pos, own = defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0])
    for t, p, q, f in starts:
        for o in (pos[q], own[p]): o[0] += f * wt(t); o[1] += wt(t)
    out = {}
    for p, (gw, team, q) in who.items():
        s, n = own[p]
        if n >= 1.5: out[p] = (team, q, (s + 5 * pos[q][0] / pos[q][1]) / (n + 5))
    return out


def lineups(path, squads):
    """{(club, player)} predicted to start, and the gameweek the page is for."""
    text = Path(path).read_text(encoding="utf-8"); xi, gw = set(), None
    for m in re.finditer(r"([^\n]+?) predicted lineup, Gameweek (\d+)\n(.*?)(?=\n[^\n]+ predicted lineup, Gameweek|\Z)", text, re.S):
        club = next((v for k, v in CLUBS.items() if m[1].strip().startswith(k)), None); gw = int(m[2])
        if club is None:   # never guess: a club we can't place would take its players off the page
            sys.exit(f"Don't know the club name {m[1].strip()!r} on the lineups page. Add it to CLUBS. Nothing was saved.")
        for line in re.findall(r"^(?:Defence|Midfield|Attack): (.+)$", m[3], re.M):
            for name in line.split(","):
                hit = expected_data.match(name.strip(), squads.get(club, {})) or next(
                    (p for p in squads["*"] if expected_data.plain(p) == expected_data.plain(name)), None)   # new club: full name only
                xi.add((club, hit or name.strip()))
    return xi, gw


def market():
    """{(gw, home, away): row} from data/market_goals.csv, checked for typing slips."""
    path = DATA / "market_goals.csv"; out = {}
    for r in expected_data.read(path) if path.exists() else []:
        for k in ("home_goals", "away_goals", "home_cs", "away_cs"): r[k] = float(r[k])
        for side, other in (("home", "away"), ("away", "home")):
            if abs(r[side + "_cs"] / 100 - math.exp(-r[other + "_goals"])) > 0.06:
                print(f"CHECK market_goals.csv GW{r['gw']} {r[side]}: {r[side + '_cs']:.0f}% clean sheet doesn't fit {r[other + '_goals']} goals against")
        out[int(r["gw"]), r["home"], r["away"]] = r
    return out


def save(name, fields, rows):
    with open(DATA / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fields, lineterminator="\n"); w.writeheader(); w.writerows(rows)


def main():
    rows = matches(); base = (len(SEASONS) - 1) * 38
    last = max(r[0] for r in rows) - base; now = base + last + 1
    rate, players = ratings(rows, now), form(now)
    squads = defaultdict(dict)
    for p, (team, *_) in players.items(): squads[team][p] = 1; squads["*"][p] = 1
    xi, xi_gw = lineups(sys.argv[1], squads) if len(sys.argv) > 1 else (set(), None)
    club = {p: c for c, p in xi if p in players}   # a January move shows in the lineups first
    games, out, fixtures, odds, used = [], [], defaultdict(list), market(), 0
    for f in expected_data.read(DATA / f"fixtures_{SEASONS[-1]}.csv"):
        gw = int(f["GW"])
        if not last < gw <= last + AHEAD: continue
        h, a = f["Home"], f["Away"]; ours = rate(h, a, 1), rate(a, h, 0); m = odds.get((gw, h, a)); used += bool(m)
        x, z = (m["home_goals"], m["away_goals"]) if m else ours; s = shares(x, z)
        cs = (m["home_cs"] / 100, m["away_cs"] / 100) if m else (math.exp(-z), math.exp(-x))
        games.append(dict(gw=gw, date=f["Date"], home=h, away=a, home_xg=round(x, 2), away_xg=round(z, 2), home_lead=round(s[0], 3), level=round(s[1], 3), away_lead=round(s[2], 3), home_cs=round(cs[0], 3), away_cs=round(cs[1], 3),
                          our_home_xg=round(ours[0], 2), our_away_xg=round(ours[1], 2), source=m["source"] if m else "", source_date=m["date"] if m else ""))
        fixtures[gw, h].append((a, "H", x, z)); fixtures[gw, a].append((h, "A", z, x))
    scaled = {(g["gw"], g["home"]) for g in games if g["source"]} | {(g["gw"], g["away"]) for g in games if g["source"]}
    avg = sum(g["our_home_xg"] + g["our_away_xg"] for g in games) / (2 * len(games))
    for p, (team, q, f) in players.items():
        team = club.get(p, team)
        for gw in range(last + 1, last + AHEAD + 1):
            for opp, ha, x, z in fixtures.get((gw, team), []):
                if (gw, team) in scaled: x, z = avg + (x - avg) / CAUTION, avg + (z - avg) / CAUTION
                a, b, c, d = COEF[q]; lift = c * (x - avg) + d * (z - avg)
                out.append(dict(gw=gw, player=p, team=team, pos=q, opp=opp, venue=ha, form=round(f, 1), match=round(lift, 2), proj=round(a + b * f + c * x + d * z, 1), xi=("yes" if (team, p) in xi else "no") if gw == xi_gw else ""))
    shown = {r["player"] for r in out}; gone = [p for p in players if p not in shown]
    if gone: sys.exit(f"{len(gone)} players would be missing, such as {gone[:5]}. Nothing was saved.")
    save("forecast_matches.csv", list(games[0]), games); save("forecast_players.csv", list(out[0]), out)
    print(f"GW{last + 1}-{last + AHEAD}: {len(games)} matches, {len(players)} players, {used} matches on market goals" + (f", {len(xi)} predicted starters for GW{xi_gw}, {sum(p in players for _, p in xi)} with enough history" if xi else ""))


if __name__ == "__main__":
    main()
