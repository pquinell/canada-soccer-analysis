"""Four small steps. Step Functions runs them in order."""
import json
import math
import os
import urllib.request
from pathlib import Path

import boto3

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data/"
BUCKET = os.environ["BUCKET"]
MODEL = json.loads((Path(__file__).parent / "model.json").read_text())
s3 = boto3.client("s3")


def download(path):
  with urllib.request.urlopen(f"{BASE_URL}{path}", timeout=60) as response:
    return json.load(response)


def save(key, data):
  s3.put_object(Bucket=BUCKET, Key=key, Body=json.dumps(data).encode(), ContentType="application/json")


def load(key):
  return json.loads(s3.get_object(Bucket=BUCKET, Key=key)["Body"].read())


def my_xg(shot):
  """Logistic regression by hand: scale, weigh, add up, squash to 0-1."""
  total = MODEL["intercept"]
  for name, mean, scale, weight in zip(MODEL["features"], MODEL["mean"], MODEL["scale"], MODEL["weights"]):
    total += weight * (shot[name] - mean) / scale
  return 1 / (1 + math.exp(-total))


def list_matches(event, context):
  """Step 1: find the team's matches in the tournaments we asked for."""
  ids = {
    (c["competition_name"], c["season_name"]): (c["competition_id"], c["season_id"])
    for c in download("competitions.json")
  }
  matches = []
  for name, season in event["tournaments"]:
    competition_id, season_id = ids[(name, season)]
    for match in download(f"matches/{competition_id}/{season_id}.json"):
      home = match["home_team"]["home_team_name"]
      away = match["away_team"]["away_team_name"]
      if event["team"] in (home.removesuffix(" Women's"), away.removesuffix(" Women's")):
        matches.append({
          "match_id": match["match_id"], "tournament": f"{name} {season}",
          "match_date": match["match_date"], "home": home, "away": away,
          "score": {home: match["home_score"], away: match["away_score"]},
        })
  return {"matches": matches}


def process_match(match, context):
  """Step 2: keep the raw file, then save one clean row per shot."""
  events = download(f"events/{match['match_id']}.json")
  save(f"raw/{match['match_id']}.json", events)

  shots = []
  goals = {match["home"]: 0, match["away"]: 0}
  for event in events:
    if event["period"] == 5:  # penalty shootout
      continue
    team = event["team"]["name"]
    if event["type"]["name"] == "Own Goal For":
      goals[team] += 1
    if event["type"]["name"] != "Shot":
      continue
    detail = event["shot"]
    x, y = event["location"][:2]
    shot = {
      "shot_id": event["id"], "match_id": match["match_id"],
      "tournament": match["tournament"], "match_date": match["match_date"],
      "team": team, "opponent": match["away"] if team == match["home"] else match["home"],
      "player": event["player"]["name"], "minute": event["minute"], "x": x, "y": y,
      "distance": math.hypot(120 - x, 40 - y),
      "angle": math.degrees(abs(math.atan2(44 - y, 120 - x) - math.atan2(36 - y, 120 - x))),
      "header": int(detail["body_part"]["name"] == "Head"),
      "free_kick": int(detail["type"]["name"] == "Free Kick"),
      "situation": "Set piece" if event["play_pattern"]["name"] in ("From Corner", "From Free Kick") else "Open play",
      "penalty": int(detail["type"]["name"] == "Penalty"),
      "goal": int(detail["outcome"]["name"] == "Goal"),
      "statsbomb_xg": detail["statsbomb_xg"],
    }
    shot["my_xg"] = None if shot["penalty"] else my_xg(shot)
    goals[team] += shot["goal"]
    shots.append(shot)

  save(f"clean/{match['match_id']}.json", shots)
  return {"match_id": match["match_id"], "shots": len(shots), "goals": goals, "score": match["score"]}


def check_data(event, context):
  """Step 3: stop here if anything looks wrong, so bad data is never published."""
  problems = []
  if not event["results"]:
    problems.append("no matches found")
  for result in event["results"]:
    if result["goals"] != result["score"]:
      problems.append(f"{result['match_id']}: goals {result['goals']} but the score was {result['score']}")
    for shot in load(f"clean/{result['match_id']}.json"):
      # Allow one yard over the line: corners are sometimes recorded at 120.5.
      if not (-1 <= shot["x"] <= 121 and -1 <= shot["y"] <= 81):
        problems.append(f"{shot['shot_id']}: off the pitch")
      if shot["my_xg"] is not None and not 0 < shot["my_xg"] < 1:
        problems.append(f"{shot['shot_id']}: xG of {shot['my_xg']}")
  if problems:
    raise ValueError("Data checks failed: " + "; ".join(problems[:10]))
  return event


def publish(event, context):
  """Step 4: join the matches into the one file the shot map reads."""
  shots = [shot for result in event["results"] for shot in load(f"clean/{result['match_id']}.json")]
  save("published/shots.json", shots)
  return {"matches": len(event["results"]), "shots": len(shots)}
