import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Rectangle

HERE = Path(__file__).resolve().parent
DB = HERE / "shots.db"
OUTPUT = HERE / "maps"

GOAL_COLOR = "#FF0000"
MISS_COLOR = "#2a78d6"
LINE_COLOR = "#c3c2b7"
TEXT_COLOR = "#0b0b0b"
SIZE = 900


def load_shots(team):
  """One teams shots, without pens, biggest chances first"""
  connection = sqlite3.connect(DB)
  connection.row_factory = sqlite3.Row
  rows = connection.execute("""
      SELECT x, y, player, opponent, goal, statsbomb_xg, match_id, match_date, tournament, minute, body_part, situation,
             COALESCE(statsbomb_xg, my_xg) AS xg
      FROM shots
      LEFT JOIN predictions USING (shot_id)
      where team = ? AND shot_type <> 'Penalty'
      ORDER BY xg DESC
  """, (team,)).fetchall()
  connection.close()
  return rows

def draw_pitch(ax):
  """Attacking half with goal at top. All sizes in yards."""
  style = {"fill": False, "edgecolor": LINE_COLOR, "linewidth": 1.5, "zorder": 1}
  ax.add_patch(Rectangle((0, 60), 80, 60, **style)) # pitch
  ax.add_patch(Rectangle((18, 102), 44, 18, **style)) # penalty area
  ax.add_patch(Rectangle((30, 114), 20, 6, **style)) # 6-yrd area
  ax.add_patch(Rectangle((36, 120), 8, 2, **style)) # goal
  ax.add_patch(Arc((40, 108), 20, 20, theta1=216.9, theta2=323.1,
                    edgecolor=LINE_COLOR, linewidth=1.5, zorder=1))
  ax.scatter(40, 108, s=8, color=LINE_COLOR, zorder=1) #penalty

  ax.set_xlim(-1, 81)
  ax.set_ylim(74, 123)
  ax.set_aspect("equal")
  ax.axis("off")

def draw_shots(ax, shots, color, label):
    ax.scatter(
        [shot["y"] for shot in shots], #across the pitch
        [shot["x"] for shot in shots], #towards goal
        s=[shot["xg"] * SIZE + 15 for shot in shots],
        color=color, alpha=0.75, edgecolor="white", linewidth=1,
        label=f"{label} ({len(shots)})", zorder=3 if label == "Goal" else 2,
    )

def draw_match(shots):
  """Draw one match and save it as its own picture."""
  match = shots[0]  # every shot here has the same opponent and date
  source = "WhoScored, xG from my own model" if "2026" in match["tournament"] else "Statsbomb"
  goals = [shot for shot in shots if shot["goal"]]
  misses = [shot for shot in shots if not shot["goal"]]
  expected = sum(shot["xg"] for shot in shots)

  fig, ax = plt.subplots(figsize=(9, 6))
  draw_pitch(ax)
  draw_shots(ax, misses, MISS_COLOR, "No Goal")
  draw_shots(ax, goals, GOAL_COLOR, "Goal")

  for shot in misses[:1]:
    surname = shot["player"].split()[-1]
    ax.annotate(
      f"{surname}, {shot['minute']}'", (shot["y"], shot["x"]),
      xytext=(63, shot["x"]), va="center", fontsize=9, color=TEXT_COLOR,
      arrowprops={"arrowstyle": "-", "color": TEXT_COLOR, "linewidth": 0.8},
    )

  fig.suptitle(f"Canada v {match['opponent']}, {match['match_date']}",
               fontsize=17, fontweight="bold", color=TEXT_COLOR)
  ax.set_title(f"Shots: {len(shots)}   Goals: {len(goals)}   Expected goals: {expected:.1f}   "
               "(bigger dot = better chance)", fontsize=11, color=TEXT_COLOR)
  legend = ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.08), ncols=2, frameon=False)
  for dot in legend.legend_handles:
    dot.set_sizes([80])
  fig.text(0.5, 0.02, f"{match['tournament']}, without penalties or own goals. Data: {source}",
           ha="center", fontsize=9, color="#52514E")

  path = OUTPUT / f"{match['match_date']}_{match['opponent']}.png"
  fig.savefig(path, dpi=200, facecolor="white")
  plt.close(fig)  # free the memory before the next match
  print(f"Saved {path.name}")


def main():
  OUTPUT.mkdir(exist_ok=True)

  matches = {}
  for shot in load_shots("Canada"):
    matches.setdefault(shot["match_id"], []).append(shot)

  for shots in matches.values():
    draw_match(shots)

if __name__ == "__main__":
  main()
