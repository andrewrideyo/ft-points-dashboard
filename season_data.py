"""One season of minute-by-minute data for the dashboard.

Past seasons come from season_<year>_appearances/events.csv (built by build_seasons.py).
This season mixes two sources:
  - gameweeks with a minute_breakdown file (the Discord bot's, corrected 24 hours after the
    last match) keep the bot's points, and take timed xG, xA and xPts from the season file
  - earlier gameweeks come from the season file alone
  - a gameweek the season file doesn't cover yet gets xG from the time of each shot
    (MarkStats) and xA from when the key passes came, scaled to the match totals
Keepers are left out: the page is about outfield players.
"""
import csv
import io
from collections import defaultdict
from pathlib import Path

import expected_data
import minute_data

DATA = Path(__file__).parent / "data"
THIS = "2026-27"
APPS = minute_data.APPEARANCE_FIELDS + ["xpts"]
EVENTS = minute_data.EVENT_FIELDS + ["xg", "xa"]
MATCH = ["gw", "player", "team", "xg", "xa"]
SHOTS = ["gw", "player", "team", "second", "xg"]


def seasons():
    """Seasons with data, newest first."""
    return sorted({p.name[7:14] for p in DATA.glob("season_20*_events.csv")} | {THIS}, reverse=True)


def label(season):
    return season.replace("-", "/")


def num(v):
    return float(v) if v not in ("", None) else 0.0


def text(rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fields, lineterminator="\n", extrasaction="ignore")
    w.writeheader(); w.writerows(rows)
    return buf.getvalue()


def season_file(season):
    a, e = (DATA / f"season_{season}_{k}.csv" for k in ("appearances", "events"))
    if not a.exists() or not e.exists():
        return [], []
    out = []
    for path in (a, e):
        rows = [r for r in expected_data.read(path) if r["position"] != "G"]
        for r in rows:
            r["gw"] = int(r["gw"])
            if "bucket" in r: r["bucket"] = int(r["bucket"])
        out.append(rows)
    return out


def merge_bot(apps, evs, season):
    """Put the bot's points in for the gameweeks it covers, under the season file's names."""
    files = minute_data.breakdown_files(str(DATA))
    bot_apps, bot_evs = minute_data.build(files)
    gws = {a["gw"] for a in bot_apps}
    have = {a["gw"] for a in apps}
    squad = defaultdict(dict)
    for a in sorted(apps, key=lambda r: r["gw"]): squad[a["team"]][a["player"]] = 1
    names = {}
    for a in bot_apps:
        k = (a["player"], a["team"])
        if k not in names: names[k] = expected_data.match(a["player"], squad[a["team"]]) or a["player"]
    xp = {(a["gw"], a["player"], a["team"]): a.get("xpts", "") for a in apps if a["gw"] in gws}
    timed = {(e["gw"], e["player"], e["team"], e["bucket"]): e for e in evs if e["gw"] in gws and (e["xg"] or e["xa"])}
    apps = [a for a in apps if a["gw"] not in gws]
    evs = [e for e in evs if e["gw"] not in gws]
    for a in bot_apps:
        if a["position"] == "G": continue
        a = dict(a, player=names[a["player"], a["team"]]); a["xpts"] = xp.get((a["gw"], a["player"], a["team"]), "")
        apps.append(a)
    played = {(a["gw"], a["player"], a["team"]): a["position"] for a in apps if a["gw"] in gws}
    for e in bot_evs:
        if e["position"] == "G": continue
        e = dict(e, player=names[e["player"], e["team"]])
        t = timed.pop((e["gw"], e["player"], e["team"], e["bucket"]), {})
        e["xg"], e["xa"] = t.get("xg", ""), t.get("xa", "")
        evs.append(e)
    for (gw, player, team, bucket), t in timed.items():   # a chance in a bucket with no points
        if (gw, player, team) in played:
            evs.append(dict(t, pts="0", events=""))
    return apps, evs, gws - have


def fill_untimed(apps, evs, gws, shots, totals):
    """xG and xA by bucket for gameweeks the season file doesn't have yet."""
    row, kp = {}, defaultdict(dict)
    for e in evs:
        if e["gw"] in gws:
            k = (e["gw"], e["player"], e["team"]); row[(*k, e["bucket"])] = e
            n = minute_data.parse_cell(f"0 ({e['events']})")[1].get("KP", 0) if e["events"] else 0
            if n > 0: kp[k][e["bucket"]] = n
    xg = defaultdict(lambda: defaultdict(float))
    for s in shots:
        if s["gw"] in gws:   # seconds run through first-half stoppage, about 3 minutes
            m = float(s["second"]) / 60; b = int(min(85, max(0, (m if m < 46 else max(45, m - 3)) // 5 * 5)))
            xg[s["gw"], s["player"], s["team"]][b] += float(s["xg"])
    for a in apps:
        k = (a["gw"], a["player"], a["team"])
        if a["gw"] not in gws: continue
        tx, ta = totals.get(k, (None, None)); G = xg.get(k, {}); n = sum(G.values())
        K = kp.get(k, {}); q = sum(K.values()); mid = int(min(85, (a["start"] + a["end"]) / 2 // 5 * 5))
        add = defaultdict(lambda: [0.0, 0.0])
        for b, v in G.items(): add[b][0] += v * (tx / n if tx and n else 1)
        if ta: 
            for b, v in (K or {mid: 1}).items(): add[b][1] += ta * v / (q or 1)
        for b, (g, x) in add.items():
            e = row.get((*k, b))
            if e is None:
                e = dict(gw=a["gw"], player=a["player"], team=a["team"], position=a["position"], bucket=b, pts=0, events=""); evs.append(e)
            e["xg"], e["xa"] = round(g, 3) or "", round(x, 3) or ""


def build(season):
    """{data block id: csv text} for the page."""
    apps, evs = season_file(season)
    shot_file = DATA / f"shots_{season}.csv"; shot_file = shot_file if shot_file.exists() else None
    fresh = set()
    if season == THIS:
        apps, evs, fresh = merge_bot(apps, evs, season)
    gw_file = DATA / f"fantrax_gw_{season}.csv"
    shots, xa = expected_data.build(apps, shot_file, gw_file if fresh and gw_file.exists() else None)
    if fresh:
        _, both = {}, {}
        for r in xa: both[r["gw"], r["player"], r["team"]] = (num(r.get("xg")), num(r["xa"]))
        fill_untimed(apps, evs, fresh, shots, both)
    match = defaultdict(lambda: [0.0, 0.0])
    for e in evs:
        if e.get("xg") or e.get("xa"):
            m = match[e["gw"], e["player"], e["team"]]; m[0] += num(e.get("xg")); m[1] += num(e.get("xa"))
    states = DATA / f"game_states_{season}.csv"
    return {
        "data-appearances": text(apps, APPS),
        "data-events": text(evs, EVENTS),
        "data-states": states.read_text(encoding="utf-8") if states.exists() else "GW,Date,Home,Away\n",
        "data-shots": text(shots, SHOTS),
        "data-teamshots": text(expected_data.team_shots(shot_file), expected_data.TEAM_SHOT_FIELDS),
        "data-xa": text([dict(gw=k[0], player=k[1], team=k[2], xg=round(v[0], 3), xa=round(v[1], 3)) for k, v in match.items()], MATCH),
    }
