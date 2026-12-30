"""
Test our model on every 2026 World Cup match. It has never seen any of them.

Run:   python check_model.py
"""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from add_wc2026 import RAW_DIR, shots_from_file
from predict_2026 import features
from train_xg import load_shots


def main():
  old = load_shots()
  model = make_pipeline(StandardScaler(), LogisticRegression())
  model.fit(features(old), [row["goal"] for row in old])

  # The columns come back in the same order as the shots table.
  X, y = [], []
  paths = sorted(RAW_DIR.glob("*_events.csv"))
  for path in paths:
    for row in shots_from_file(path):
      distance, angle, body_part, shot_type, goal = row[10], row[11], row[12], row[13], row[15]
      if shot_type != "Penalty":
        X.append([distance, angle, body_part == "Head", shot_type == "Free Kick"])
        y.append(goal)
  X, y = np.array(X, dtype=float), np.array(y)
  my_xg = model.predict_proba(X)[:, 1]

  print(f"{len(paths)} matches, {len(y)} shots")
  print(f"Goals: {y.sum()}, predicted: {my_xg.sum():.0f}")
  print(f"Log loss: {log_loss(y, my_xg):.3f}, baseline: {log_loss(y, np.full(len(y), y.mean())):.3f}")

  print("\nWhen the model says X%, how many go in?")
  for group in np.array_split(np.argsort(my_xg), 5):
    print(f" predicted {my_xg[group].mean():6.1%} scored {y[group].mean():6.1%}")


if __name__ == "__main__":
  main()
