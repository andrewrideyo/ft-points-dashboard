"""Turn the season_YYYY_YY_by_5min.csv files into the compact files the dashboard reads.

    python build_seasons.py <folder with the season files>

For each season writes, next to this script in data/:
  season_<yy>_appearances.csv  one row per player per gameweek (outfield and keepers)
  season_<yy>_events.csv       one row per player, gameweek and 5-minute bucket, with that
                               bucket's points, stats, xG and xA (in thousandths)
Stoppage time at the end of a half counts in that half's last bucket (40 and 85), and
"Not timed" goes to 90, the full-time corrections bucket.
"""
import csv, glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
CELL = re.compile(r"^\s*(-?[\d.]+)\s*(?:\((.*)\))?\s*$")
TOKEN = re.compile(r"([A-Za-z]+)(-?\d+)")


def bucket(col):
    if col == "Not timed": return 90
    if col == "45+": return 40
    if col == "90+": return 85
    return int(re.match(r"(\d+)", col).group(1))


def season(path):
    apps, evs, rows = [], [], {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rd = csv.DictReader(fh)
        cols = rd.fieldnames[rd.fieldnames.index("Total") + 1:]
        for r in rd:
            rows.setdefault((int(r["GW"]), r["player"], r["team"], r["position"]), {})[r["Measure"]] = r
    for (gw, player, team, pos), m in sorted(rows.items(), key=lambda kv: kv[0][0]):
        f = m["FPts"]; B = {}
        minutes = float(f["Minutes"] or 0); on = off = None
        for c in cols:
            k = bucket(c); o = B.setdefault(k, [0.0, {}, 0.0, 0.0, 0.0])
            g = CELL.match(f[c] or "")
            if g:
                o[0] += float(g.group(1))
                for a, n in TOKEN.findall(g.group(2) or ""):
                    o[1][a] = o[1].get(a, 0) + int(n)
                if "SubOn" in (f[c] or ""): on = k
                if "SubOff" in (f[c] or ""): off = k
            for i, name in ((2, "xG"), (3, "xA"), (4, "xPts")):
                v = m.get(name, {}).get(c)
                if v: o[i] += float(v)
        if on is not None and off is not None: start = min(on + 2.5, 90)
        elif on is not None: start = max(0.0, 90 - minutes)
        else: start = 0.0
        apps.append([gw, player, team, pos, round(minutes, 1), round(start, 1), round(min(90.0, start + minutes), 1),
                     "no" if on is not None else "yes", "yes" if off is not None else "no", round(float(f["Total"] or 0), 2), round(float(m["xPts"]["Total"] or 0), 2)])
        for k in sorted(B):
            p, ev, xg, xa, xp = B[k]
            shown = " ".join(f"{a}{n}" for a, n in ev.items() if a not in ("SubOn", "SubOff") and n)
            if p or shown or xg or xa:
                evs.append([gw, player, team, pos, k, f"{round(p, 2):g}", shown, f"{xg:.3f}".rstrip("0").rstrip(".") if xg else "", f"{xa:.3f}".rstrip("0").rstrip(".") if xa else ""])
    return apps, evs


if __name__ == "__main__":
    folder = sys.argv[1]
    for path in sorted(glob.glob(os.path.join(folder, "*season_20??_??_by_5min.csv"))):
        y = re.search(r"season_(20\d\d)_(\d\d)_by", path); yy = f"{y.group(1)}-{y.group(2)}"
        apps, evs = season(path)
        for name, head, rows in (("appearances", "gw,player,team,position,minutes,start,end,started,subbed_off,total,xpts", apps), ("events", "gw,player,team,position,bucket,pts,events,xg,xa", evs)):
            with open(os.path.join(HERE, "data", f"season_{yy}_{name}.csv"), "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh, lineterminator="\n"); w.writerow(head.split(",")); w.writerows(rows)
        print(yy, len(apps), "player-matches,", len(evs), "bucket rows, points", round(sum(a[9] for a in apps), 1), round(sum(float(e[5]) for e in evs), 1))
