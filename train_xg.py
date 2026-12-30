import sqlite3
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

DB = Path(__file__).resolve().parent / "shots.db"
FEATURES = ["distance", "angle", "header", "free_kick"]

def load_shots():
    """Every shot except penalties, as a list of rows."""
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row
    rows = connection.execute("""
        SELECT *,
               body_part = 'Head'      AS header,
               shot_type = 'Free Kick' AS free_kick
        FROM shots
        WHERE shot_type <> 'Penalty' AND statsbomb_xg IS NOT NULL
    """).fetchall()
    connection.close()
    return rows

def main():
  rows = load_shots()
  X = np.array([[row[name] for name in FEATURES] for row in rows], dtype=float)
  y = np.array([row["goal"] for row in rows])
  match_ids = np.array([row["match_id"] for row in rows])
  statsbomb = np.array([row["statsbomb_xg"] for row in rows])

  model = make_pipeline(StandardScaler(), LogisticRegression())

  my_xg = cross_val_predict(
    model, X, y, groups=match_ids, cv=GroupKFold(n_splits=5),
    method="predict_proba",
  )[:, 1]

  baseline = np.full(len(y), y.mean())

  print("\nLog loss (lower is better)")
  for name, xg in [("Baseline", baseline), ("My model", my_xg), ("Statsbomb", statsbomb)]:
    print(f"  {name:<10} {log_loss(y, xg):.4f}")

  print("\nWhen the model says X%, how many go in?")
  order = np.argsort(my_xg)
  for group in np.array_split(order, 5):
    print(f" predicted {my_xg[group].mean():6.1%} scored {y[group].mean():6.1%} ({len(group)} shots)")

  model.fit(X, y)
  print("\nWhat pushes xG up (+) or down (-)?")
  for name, weight in zip(FEATURES, model[-1].coef_[0]):
    print(f" {name:<15} {weight:+.2f}")

  canada = np.array([row["team"] == "Canada" for row in rows])
  print("\nCanada, without Penalties")
  print(f" shots {canada.sum()}, goals {y[canada].sum()}, "
        f"my xG {my_xg[canada].sum():.1f}, Statsbomb xG {statsbomb[canada].sum():.1f}")

  players = np.array([row["player"] for row in rows])
  table = []
  for player in np.unique(players[canada]):
    mask = canada & (players == player)
    table.append((player, mask.sum(), y[mask].sum(), my_xg[mask].sum(), statsbomb[mask].sum()))
  table.sort(key=lambda line: line[3], reverse=True)

  print("\nCanada players, without Penalties")
  print(f" {'player':<28} {'shots':>5} {'goals':>5} {'my xG':>6} {'SB xG': >6} {'diff':>6} {'xG/shot':>8}")
  for player, shots, goals, mine, theirs in table:
     print(f" {player:<28} {shots:>5} {goals:>5} {mine:>6.2f} {theirs:>6.2f} {goals - mine:>+6.2f} {mine / shots:>8.2f}")

if __name__ == "__main__":
  main()
