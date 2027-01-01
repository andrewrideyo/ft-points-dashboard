"""Build the Corners page data from Sofascore matches.

    python build_corners.py <saved result of sofascore_corners.js>

Add the gameweek's rows to data/fantrax_gw_2026-27.csv first: player names, positions and
assists come from there. The file holds one item per finished match:
  {"id","gw","home","away","ck":[home corners, away corners],
   "c":[[is_home, player, player_id, x, y, end_x, end_y, keypass, assist, type, completed], ...],
   "sh":[[is_home, player, seconds, xg, shot_type, situation, x, y, minute, added, goal_type], ...],
   "g":[[is_home, scorer, assister, minute, added], ...]}   goals, with the official assister
Matches already in the data files are replaced, so sending a gameweek twice is safe.

Writes  data/corners_2026-27.csv          one row per corner
        data/corner_shots_2026-27.csv     shots and goals from corners, per club and match
        data/corner_second_2026-27.csv    Fantrax assists from second balls after a corner
"""
import csv, json, math, sys
from pathlib import Path

import expected_data

HERE = Path(__file__).parent / "data"
SEASON = "2026-27"
CLUBS = {"Arsenal": "ARS", "Aston Villa": "AVL", "Brighton": "BHA", "Bournemouth": "BOU", "Brentford": "BRE", "Burnley": "BUR", "Chelsea": "CHE",
         "Coventry": "COV", "Crystal Palace": "CRY", "Everton": "EVE", "Fulham": "FUL", "Hull": "HUL", "Ipswich": "IPS", "Leeds": "LEE", "Liverpool": "LIV",
         "Manchester City": "MCI", "Manchester United": "MUN", "Newcastle": "NEW", "Nottingham": "NFO", "Sunderland": "SUN", "Tottenham": "TOT"}
SHORT_M = 20   # first pass under 20 m = short corner
CORNERS = ["gw", "match", "club", "player", "pos", "side", "short", "kp", "assist", "xg"]
SHOTS = ["gw", "match", "club", "shots", "xg", "goals"]
SECOND = ["gw", "match", "club", "player", "pos"]


def code(name):
    return next(v for k, v in CLUBS.items() if name.startswith(k))


def is_corner(c):
    return c[3] >= 99 and (c[4] <= 1.2 or c[4] >= 98.8)


def old(name, ids):
    path = HERE / f"{name}_{SEASON}.csv"
    return [r for r in expected_data.read(path) if r["match"] not in ids] if path.exists() else []


def save(name, fields, rows):
    rows.sort(key=lambda r: (int(r["gw"]), str(r["match"]), r["club"]))
    with open(HERE / f"{name}_{SEASON}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fields, lineterminator="\n"); w.writeheader(); w.writerows(rows)


def build(matches):
    """Corners, club shots and second-ball assists for these matches, plus anything that looks off."""
    squads, pos, at = {}, {}, {}
    for r in expected_data.read(HERE / f"fantrax_gw_{SEASON}.csv"):
        pos[r["Player"]] = r["Pos"]
        if r["Team"]: squads.setdefault((int(r["GW"]), r["Team"]), {})[r["Player"]] = 1
        at[int(r["GW"]), r["Player"]] = int(float(r["AT"] or 0))
    every = {p: 1 for p in pos}
    corners, shots, second, notes = [], [], [], []
    for m in matches:
        gw, mid = int(m["gw"]), str(m["id"]); teams = {1: code(m["home"]), 0: code(m["away"])}
        mine = [c for c in m["c"] if is_corner(c)]
        for side, club in teams.items():
            n = sum(int(c[0]) == side for c in mine)
            if m.get("ck") and n != m["ck"][1 - side]:
                notes.append(f"GW{gw} {club}: {n} corners found, {m['ck'][1 - side]} official")
            from_corner = [s for s in m["sh"] if int(s[0]) == side and s[5] == "corner"]
            goals = [s for s in from_corner if s[4] == "goal"]
            shots.append(dict(gw=gw, match=mid, club=club, shots=len(from_corner), xg=round(sum(float(s[3] or 0) for s in from_corner), 3), goals=len(goals)))
            squad = squads.get((gw, club), {}); first, takers, scored = {}, {}, []
            name = lambda n: expected_data.match(n, squad) or expected_data.match(n, every) or n
            official = [(name(g[2]) if g[2] else "", int(g[3]), int(g[4] or 0)) for g in m["g"] if int(g[0]) == side]
            assisted = lambda s: next((a for a, mi, ex in official if mi == int(s[8]) and ex == int(s[9] or 0)), "")
            # Pair each key pass with the shot nearest to where the corner landed, closest pairs
            # first, and never use a shot twice.
            far = lambda c, s: math.hypot((float(s[6]) - (100 - float(c[5]))) * 1.05, (float(s[7]) - (100 - float(c[6]))) * .68)
            timed = [s for s in from_corner if s[3] != "" and s[6] != ""]
            pairs = sorted(((far(c, s), i, j) for i, c in enumerate(mine) if int(c[0]) == side and c[7] and c[5] != "" for j, s in enumerate(timed)))
            led_to, taken = {}, set()
            for _, i, j in pairs:
                if id(mine[i]) not in led_to and j not in taken:
                    led_to[id(mine[i])] = timed[j]; taken.add(j)
            for c in (c for c in mine if int(c[0]) == side):
                who = name(c[1])
                takers[who] = 1; xg = ""
                kp, assist = int(c[7]), 0
                hit = led_to.get(id(c))
                if kp and hit:
                    xg = round(float(hit[3]), 3)
                    if hit[4] == "goal" and assisted(hit) == who:
                        assist = 1; scored.append(id(hit))
                if assist: first[who] = first.get(who, 0) + 1
                metres = math.hypot((float(c[5]) - c[3]) * 1.05, (float(c[6]) - c[4]) * .68) if c[5] != "" else 99
                corners.append(dict(gw=gw, match=mid, club=club, player=who, pos=pos.get(who, ""), side="L" if c[4] >= 50 else "R", short=int(metres < SHORT_M), kp=kp, assist=assist, xg=xg))
            # Second balls: corner goals that no first ball set up. The official assister counts if
            # he took corners in the match; with no official assist, a taker Fantrax gave one more
            # assist than official data does is taken to be the man.
            count = {}
            for who, *_ in official: count[who] = count.get(who, 0) + 1
            spare = {w: at.get((gw, w), 0) - count.get(w, 0) for w in takers}
            for g in goals:
                if id(g) in scored: continue
                who = assisted(g)
                if not who: who = next((w for w in takers if spare[w] > 0), ""); spare[who] = spare.get(who, 1) - 1
                if who in takers:
                    second.append(dict(gw=gw, match=mid, club=club, player=who, pos=pos.get(who, "")))
    return corners, shots, second, notes


if __name__ == "__main__":
    raw = open(sys.argv[1], encoding="utf-8").read()
    if "CORNERS:" in raw:   # a browser result, possibly wrapped in the tool's own JSON
        if raw.lstrip().startswith("["):
            raw = json.JSONDecoder().raw_decode(next(x["text"] for x in json.loads(raw) if "CORNERS:" in x["text"]).lstrip())[0]
        got = json.loads(raw[raw.index("CORNERS:") + 8:raw.rindex("#END")]); matches = got["matches"]
        if len(matches) < got["total"]: print(f"NOTE: only {len(matches)} of {got['total']} matches in this round are finished.")
    else:
        matches = json.loads(raw)
    ids = {str(m["id"]) for m in matches}
    c, s, b, notes = build(matches)
    save("corners", CORNERS, old("corners", ids) + c); save("corner_shots", SHOTS, old("corner_shots", ids) + s); save("corner_second", SECOND, old("corner_second", ids) + b)
    print(len(matches), "matches,", len(c), "corners,", sum(r["kp"] for r in c), "key passes,", sum(r["goals"] for r in s), "corner goals,", len(b), "second-ball assists")
    print("\n".join(notes) or "Every club's corner count matches the official one.")
