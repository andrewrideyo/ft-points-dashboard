"""Turn minute_breakdown_GW*_5min.csv files (from the Fantrax Stats Bot's match
tracker) into the two tables the dashboard reads:

  appearances: one row per player per gameweek
  events:      one row per player, gameweek and 5-minute bucket that scored or
               recorded something

Time on the pitch is estimated: starters from minute 0, subs from the end of the
match backwards, and a player with both SubOn and SubOff from the middle of the
bucket he came on in.

The same file lives in the bot folder and in the Streamlit repo, so both build
the dashboard's numbers the same way.
"""
import csv
import glob
import io
import os
import re

TOKEN = re.compile(r"([A-Za-z]+)(-?\d+)")
CELL = re.compile(r"^\s*(-?[\d.]+)\s*(?:\((.*)\))?\s*$")
BUCKET = re.compile(r"^(\d+)'?-(\d+)'?$")   # 5-10 (older files) or 5'-10'
FILE_GW = re.compile(r"minute_breakdown_GW(\d+)_5min\.csv$")

APPEARANCE_FIELDS = ["gw", "player", "team", "position", "minutes", "start", "end",
                     "started", "subbed_off", "total"]
EVENT_FIELDS = ["gw", "player", "team", "position", "bucket", "pts", "events"]


def parse_cell(text):
    m = CELL.match(text or "")
    if not m:
        return None, {}
    events = {}
    for name, count in TOKEN.findall(m.group(2) or ""):
        events[name] = events.get(name, 0) + int(count)
    return float(m.group(1)), events


def bucket_start(col):
    """Minute a column starts at. FT is 90 (post-match corrections); stoppage time
    (90+) counts in the last 5-minute bucket, 85."""
    if col == "FT":
        return 90
    if col.startswith("90+"):
        return 85
    return int(BUCKET.match(col).group(1))


def breakdown_files(folder):
    """minute_breakdown_GWxx_5min.csv files in gameweek order (copies like '(2).csv' skipped)."""
    files = [f for f in glob.glob(os.path.join(folder, "minute_breakdown_GW*_5min.csv"))
             if FILE_GW.search(os.path.basename(f))]
    return sorted(files, key=lambda p: int(FILE_GW.search(os.path.basename(p)).group(1)))


def build(files):
    """(appearances, events) as lists of dicts, from breakdown files."""
    apps, evs = [], []
    for path in files:
        gw = int(FILE_GW.search(os.path.basename(path)).group(1))
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            buckets = [c for c in reader.fieldnames if BUCKET.match(c) or c in ("FT", "90+")]
            for row in reader:
                minutes = float(row["Minutes"] or 0)
                sub_on = sub_off = None
                for col in buckets:
                    pts, events = parse_cell(row.get(col))
                    if pts is None:
                        continue
                    if events.get("SubOn", 0) > 0:
                        sub_on = bucket_start(col)
                    if events.get("SubOff", 0) > 0:
                        sub_off = bucket_start(col)
                    shown = " ".join(f"{k}{v}" for k, v in events.items()
                                     if k not in ("SubOn", "SubOff") and v)
                    if pts or shown:
                        evs.append({"gw": gw, "player": row["player"], "team": row["team"],
                                    "position": row["position"], "bucket": bucket_start(col),
                                    "pts": round(pts, 2), "events": shown})
                if sub_on is not None and sub_off is not None:
                    start = min(sub_on + 2.5, 90)
                elif sub_on is not None:
                    start = max(0.0, 90 - minutes)
                else:
                    start = 0.0
                end = min(90.0, start + minutes)
                apps.append({"gw": gw, "player": row["player"], "team": row["team"],
                             "position": row["position"], "minutes": round(minutes, 1),
                             "start": round(start, 1), "end": round(end, 1),
                             "started": "yes" if sub_on is None else "no",
                             "subbed_off": "yes" if sub_off is not None else "no",
                             "total": round(float(row["Total FPts"] or 0), 2)})
    return apps, evs


def to_csv(rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()
