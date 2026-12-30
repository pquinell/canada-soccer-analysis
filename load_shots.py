"""
 Download free statsbomb data and save every shot to a database.

 before first run -> pip install requests
 Then run: python load_shots.py

 it creates:
  data/ the raw match files, kept for reruns.
  shots.db a small SQL data base.

Safe to run again

Data Source is Statsbomb.

"""

import json
import math
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import local

import requests

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data/"
HERE = Path(__file__).parent
DATA = HERE / "data"
DB = HERE / "shots.db"

# 2 tournaments to feature CANMNT
# Add 2026 WC HERE

TOURNAMENTS = [
  ("FIFA World Cup", "2022"),
  ("Copa America", "2024")
]

#statsbomb draws every pitch 120 x 80, with the team shooting towards x=120.
# The POsts are at y=36 and y=44 so the goal is 8 units wide.
GOAL_X, GOAL_Y = 120, 40
LEFT_POST, RIGHT_POST = 36, 44

def get_json(path):
    """Download a json file from statsbomb and return it as a python object"""
    local = DATA / path
    if not local.exists():
      response = requests.get(f"{BASE_URL}{path}", timeout=60)
      response.raise_for_status() # stop with a clear error
      local.parent.mkdir(parents=True, exist_ok=True)
      #Save under temp name first, so that a dropped conntection cant leave a half-finished file
      temp = local.with_suffix(".part")
      temp.write_bytes(response.content)
      temp.rename(local)
    return json.loads(local.read_text(encoding="utf-8"))

def distance_to_goal(x, y):
    """Return the distance from a shot to the center of the goal"""
    return math.hypot(GOAL_X - x, GOAL_Y - y)

def goal_angle(x, y):
    """
    How much of the goal the shooter can see, in degrees.
    Picture lines from the ball to each post: this is the gap between them.
    Close and central is a big angle. Far out or wide is a small one.
    """
    to_left = math.atan2(LEFT_POST - y, GOAL_X - x)
    to_right = math.atan2(RIGHT_POST - y, GOAL_X - x)
    return math.degrees(abs(to_right - to_left))

def situation(event):
    """Did the shot come from a corner or free kick, or from open play?"""
    if event["play_pattern"]["name"] in ("From Corner", "From Free Kick"):
        return "Set piece"
    return "Open play"

def shots_from_match(match, tournament):
  home = match["home_team"]["home_team_name"]
  away = match["away_team"]["away_team_name"]
  rows = []
  for event in get_json(f"events/{match['match_id']}.json"):
    if event["type"]["name"] != "Shot":
      continue
    if event["period"] == 5:
      continue
    shot = event["shot"]
    x, y = event["location"][:2]
    team = event["team"]["name"]
    rows.append((
            event["id"],
            match["match_id"],
            tournament,
            match["match_date"],
            team,
            away if team == home else home,
            event["player"]["name"],
            event["minute"],
            x,
            y,
            distance_to_goal(x, y),
            goal_angle(x, y),
            shot["body_part"]["name"],         # e.g. Head, Left Foot
            shot["type"]["name"],              # e.g. Open Play, Penalty
            int(event.get("under_pressure", False)),
            int(shot["outcome"]["name"] == "Goal"),  # 1 = goal, 0 = no goal
            shot["statsbomb_xg"],
            situation(event),# their estimate, to compare with
        ))
  return rows

CREATE_TABLE = """
CREATE TABLE shots (
    shot_id        TEXT PRIMARY KEY,
    match_id       INTEGER,
    tournament     TEXT,
    match_date     TEXT,
    team           TEXT,
    opponent       TEXT,
    player         TEXT,
    minute         INTEGER,
    x              REAL,
    y              REAL,
    distance       REAL,
    angle          REAL,
    body_part      TEXT,
    shot_type      TEXT,
    under_pressure INTEGER,
    goal           INTEGER,
    statsbomb_xg   REAL,
    situation      TEXT
)
"""

def main():
    # Look up the ID numbers for the tournaments we want.
    ids = {
        (c["competition_name"], c["season_name"]): (c["competition_id"], c["season_id"])
        for c in get_json("competitions.json")
    }

    rows = []
    for name, season in TOURNAMENTS:
        if (name, season) not in ids:
            raise SystemExit(f"Can't find {name} {season} in competitions.json")
        competition_id, season_id = ids[(name, season)]
        matches = get_json(f"matches/{competition_id}/{season_id}.json")
        label = f"{name} {season}"
        print(f"{label}: reading {len(matches)} matches...", flush=True)

        #fetch 8 matches at a time
        with ThreadPoolExecutor(max_workers=8) as pool:
            for match_rows in pool.map(lambda m:shots_from_match(m, label), matches):
                rows.extend(match_rows)

    # Save to database
    connection = sqlite3.connect(DB, isolation_level=None)
    try:
        connection.execute("BEGIN")
        connection.execute("DROP TABLE IF EXISTS shots")
        connection.execute(CREATE_TABLE)
        placeholders = ", ".join("?" * 18)
        connection.executemany(f"INSERT INTO shots VALUES({placeholders})", rows)
        connection.execute("COMMIT")
    finally:
        connection.close()

    print(f"DONE. Saved {len(rows)} shots to {DB.name}")

if __name__ == "__main__":
    main()
