import csv
import sqlite3

import numpy as np

from load_shots import DB, HERE, distance_to_goal, goal_angle

RAW_DIR = HERE / "wc2026-events" / "data" / "raw"
TOURNAMENT = "FIFA World Cup 2026"

# The same pitch markings in each system. WhoScored's pitch is 100 x 100 and
# its y runs the other way, so the y numbers go up in one and down in the other.
WHOSCORED_X = [0, 5.8, 11.5, 17, 50, 83, 88.5, 94.2, 100]
STATSBOMB_X = [0, 6, 12, 18, 60, 102, 108, 114, 120]
WHOSCORED_Y = [0, 21.1, 36.8, 45.2, 50, 54.8, 63.2, 78.9, 100]
STATSBOMB_Y = [80, 62, 50, 44, 40, 36, 30, 18, 0]

# Players the two sources spell differently: WhoScored -> StatsBomb.
NAMES = {
  "Ismaël Koné": "Ismael Koné",
  "Luc De Fougerolles": "Luc Rollet De Fougerolles",
  "Moïse Bombito": "Moise Bombito",
  "Stephen Eustaquio": "Stephen Antunes Eustáquio",
  "Tani Oluwaseyi": "Tanitoluwa Oluwaseyi",
}

def is_true(event, column):
  """CSV files hold text, so True is the word "True". Some columns are missing."""
  return event.get(column) == "True"


def body_part(event):
  if is_true(event, "qual_Head"):
    return "Head"
  if is_true(event, "qual_LeftFoot"):
    return "Left Foot"
  if is_true(event, "qual_RightFoot"):
    return "Right Foot"
  return "Other"


def shot_type(event):
  if is_true(event, "qual_Penalty"):
    return "Penalty"
  if is_true(event, "qual_DirectFreekick"):
    return "Free Kick"
  return "Open Play"

def situation(event):
  """Did the shot come from a corner or free kick, or from open play?"""
  for column in ("qual_FromCorner", "qual_SetPiece", "qual_DirectFreekick"):
    if is_true(event, column):
      return "Set piece"
  return "Open play"

def shots_from_file(path):
  rows = []
  with open(path, encoding="utf-8-sig", newline="") as file:
    for event in csv.DictReader(file):
      if not is_true(event, "isShot") or is_true(event, "qual_OwnGoal"):
        continue
      if event["period_name"] == "PenaltyShootout":
        continue
      x = float(np.interp(float(event["x"]), WHOSCORED_X, STATSBOMB_X))
      y = float(np.interp(float(event["y"]), WHOSCORED_Y, STATSBOMB_Y))
      team = event["team"]
      home, away = event["home_team"], event["away_team"]
      rows.append((
        f"whoscored-{int(float(event['id']))}",
        int(event["match_id"]),
        TOURNAMENT,
        event["match_date"],
        team,
        away if team == home else home,
        NAMES.get(event["player"], event["player"]),
        int(event["minute"]),
        x,
        y,
        distance_to_goal(x, y),
        goal_angle(x, y),
        body_part(event),
        shot_type(event),
        None,  # under_pressure: WhoScored doesn't record it
        int(event["event"] == "Goal"),
        None,
        situation(event),# statsbomb_xg: these aren't StatsBomb shots
      ))
  return rows

def main():
  rows = []
  for path in sorted(RAW_DIR.glob("*canada*_events.csv")):
    match_rows = shots_from_file(path)
    print(f"{path.name}: {len(match_rows)} shots")
    rows.extend(match_rows)
  if not rows:
    raise SystemExit(f"No Canada files found in {RAW_DIR}")

  connection = sqlite3.connect(DB)
  with connection:  # saves everything, or nothing if there's an error
    connection.execute("DELETE FROM shots WHERE tournament = ?", (TOURNAMENT,))
    placeholders = ", ".join("?" * 18)
    connection.executemany(f"INSERT INTO shots VALUES ({placeholders})", rows)
  connection.close()
  print(f"DONE. Added {len(rows)} shots to {DB.name}")


if __name__ == "__main__":
  main()
