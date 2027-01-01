"""xG and xA for the "Points by game state" table.

  shots: one row per shot (MarkStats, data/shots_*.csv), so xG can be placed in the
         game state it was taken in
  xa:    one row per player per gameweek (match xA, data/fantrax_gw_*.csv)

Both sources spell some names their own way ("Daniel Burn", "João Pedro"), so names
are matched to the ones in the minute-by-minute data, within the same club.
"""
import csv
import difflib
import re
import unicodedata

CODES = {"BRF": "BRE", "NOT": "NFO"}   # minute data -> everything else
SHOT_FIELDS = ["gw", "player", "team", "second", "xg"]
XA_FIELDS = ["gw", "player", "team", "xa"]
TEAM_SHOT_FIELDS = ["gw", "team", "second", "xg"]
LETTERS = str.maketrans({"ø": "o", "ß": "ss", "ı": "i", "đ": "d", "ł": "l", "æ": "ae", "œ": "oe"})


def plain(name):
    s = unicodedata.normalize("NFKD", name.lower().translate(LETTERS))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z ]", "", s.replace("-", " ")).strip()


def match(name, squad):
    """The squad member `name` refers to, or None when it is unclear."""
    if name in squad:
        return name
    n, words = plain(name), set(plain(name).split())
    for test in (lambda p: plain(p) == n,
                 lambda p: words <= set(plain(p).split()) or set(plain(p).split()) <= words,
                 lambda p: plain(p).split()[-1] == n.split()[-1] and plain(p)[0] == n[0],
                 lambda p: difflib.SequenceMatcher(None, plain(p), n).ratio() >= 0.8,
                 lambda p: plain(p).split()[-1] == n.split()[-1]):
        hits = [p for p in squad if plain(p) and test(p)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            return None
    return None


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def build(apps, shot_file, gw_file):
    """(shots, xa) for the gameweeks in `apps` (from minute_data.build)."""
    squads, team_of = {}, {}
    for a in apps:
        squads.setdefault((a["gw"], CODES.get(a["team"], a["team"])), {})[a["player"]] = a["team"]
        team_of.setdefault((a["gw"], a["player"]), []).append(a["team"])
    shots, xa = [], []
    for r in read(shot_file) if shot_file else []:
        squad = squads.get((int(r["GW"]), r["Team"]), {})
        who = match(r["Player"], squad) if squad and r["OwnGoal"] != "1" else None
        if who:
            shots.append({"gw": int(r["GW"]), "player": who, "team": squad[who], "second": r["Second"], "xg": r["xG"]})
    for r in read(gw_file) if gw_file else []:
        gw = int(r["GW"])
        if not r["xA"]:
            continue
        if r["Team"]:
            squad = squads.get((gw, r["Team"]), {})
            who = match(r["Player"], squad)
            team = squad.get(who)
        else:   # no club given: only an exact name that is unique that week
            teams = team_of.get((gw, r["Player"]), [])
            who, team = (r["Player"], teams[0]) if len(teams) == 1 else (None, None)
        if who:
            xa.append({"gw": gw, "player": who, "team": team, "xa": r["xA"], "xg": r.get("xG", "")})
    return shots, xa


def team_shots(shot_file):
    """Every shot of the season by team and time, own goals left out."""
    return [{"gw": r["GW"], "team": r["Team"], "second": r["Second"], "xg": r["xG"]}
            for r in (read(shot_file) if shot_file else []) if r["OwnGoal"] != "1"]
