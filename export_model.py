"""
Save our trained model as a small JSON file the pipeline can use.

Run:   python export_model.py
"""
import json

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from train_xg import DB, FEATURES, load_shots

OUTPUT = DB.parent / "pipeline" / "src" / "model.json"


def main():
  rows = load_shots()
  X = np.array([[row[name] for name in FEATURES] for row in rows], dtype=float)
  model = make_pipeline(StandardScaler(), LogisticRegression())
  model.fit(X, [row["goal"] for row in rows])

  scaler, regression = model[0], model[1]
  OUTPUT.write_text(json.dumps({
    "features": FEATURES,
    "mean": scaler.mean_.tolist(),
    "scale": scaler.scale_.tolist(),
    "weights": regression.coef_[0].tolist(),
    "intercept": float(regression.intercept_[0]),
    "trained_on": len(rows),
  }, indent=2))
  print(f"Saved {OUTPUT.name}, trained on {len(rows)} shots")


if __name__ == "__main__":
  main()
