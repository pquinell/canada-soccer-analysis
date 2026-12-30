"""
Use our own model to give every 2026 shot an xG.

Run add_wc2026.py first, then: python predict_2026.py

Safe to run again. It fills a "predictions" table in shots.db.
"""
import sqlite3

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from train_xg import DB, FEATURES, load_shots


def load_new_shots(connection):
  """Shots with no StatsBomb xG. These are the ones we need to predict."""
  return connection.execute("""
      SELECT *,
             body_part = 'Head'      AS header,
             shot_type = 'Free Kick' AS free_kick
      FROM shots
      WHERE shot_type <> 'Penalty' AND statsbomb_xg IS NULL
      ORDER BY match_date
  """).fetchall()


def features(rows):
  return np.array([[row[name] for name in FEATURES] for row in rows], dtype=float)


def main():
  # Learn from the StatsBomb shots only.
  old = load_shots()
  model = make_pipeline(StandardScaler(), LogisticRegression())
  model.fit(features(old), [row["goal"] for row in old])

  connection = sqlite3.connect(DB)
  connection.row_factory = sqlite3.Row
  new = load_new_shots(connection)
  if not new:
    raise SystemExit("No 2026 shots found. Run add_wc2026.py first.")
  my_xg = model.predict_proba(features(new))[:, 1]

  with connection:
    connection.execute("CREATE TABLE IF NOT EXISTS predictions (shot_id TEXT PRIMARY KEY, my_xg REAL)")
    connection.execute("DELETE FROM predictions")
    connection.executemany(
      "INSERT INTO predictions VALUES (?, ?)",
      [(row["shot_id"], float(xg)) for row, xg in zip(new, my_xg)],
    )
  connection.close()
  print(f"Trained on {len(old)} shots, predicted {len(new)}.")

  # Add up shots, goals and xG for each team in each match.
  totals = {}
  for row, xg in zip(new, my_xg):
    line = totals.setdefault((row["match_date"], row["team"], row["opponent"]), [0, 0, 0.0])
    line[0] += 1
    line[1] += row["goal"]
    line[2] += xg

  print(f"\n {'date':<11} {'team':<23} {'opponent':<23} {'shots':>5} {'goals':>5} {'my xG':>6}")
  for (date, team, opponent), (shots, goals, xg) in totals.items():
    print(f" {date:<11} {team:<23} {opponent:<23} {shots:>5} {goals:>5} {xg:>6.2f}")


if __name__ == "__main__":
  main()
