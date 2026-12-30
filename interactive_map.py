import base64
import json

import plotly.graph_objects as go

from shot_map import GOAL_COLOR, HERE, LINE_COLOR, MISS_COLOR, load_shots

OUTPUT = HERE / "shot_map.html"
LOGO = HERE / "canada_logo.jpg"

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Canada shot map</title>
<style>
  body { font-family: system-ui, sans-serif; width: 900px; margin: 24px auto; color: #0b0b0b; }
  header { display: flex; align-items: center; gap: 20px; }
  header img { height: 90px; }
  h1 { margin: 0 0 4px; font-size: 26px; }
  p { margin: 0; }
  .filters { display: flex; flex-wrap: wrap; gap: 12px 20px; margin-top: 20px; }
  select { font: inherit; padding: 6px; margin-left: 6px; width: 190px; }
  footer { font-size: 13px; color: #52514e; text-align: center; }
</style>
</head>
<body>
<header>
  __LOGO__
  <div>
    <h1>Canada MNT Shot Map</h1>
    <h3>WC2022, Copa America 2024 & WC 2026</h3>
    <p id="summary"></p>
  </div>
</header>
<div class="filters">
  <label>Tournament <select id="tournament">__TOURNAMENTS__</select></label>
  <label>Match <select id="match">__MATCHES__</select></label>
  <label>Player <select id="player"></select></label>
  <label>Shot with <select id="body">
  <option value="">Head or foot</option>
  <option value="Header">Headers</option>
  <option value="Foot">Feet</option>
</select></label>
<label>From <select id="situation">
  <option value="">All situations</option>
  <option value="Open play">Open play</option>
  <option value="Set piece">Set pieces</option>
</select></label>
</div>
__CHART__
<footer>Bigger dot = better chance. Without penalties or own goals.<br>
Data: StatsBomb (2022, 2024), WhoScored with my own xG (2026)</footer>
<script>
const shots = __SHOTS__;
const tournamentMenu = document.getElementById("tournament");
const matchMenu = document.getElementById("match");
const playerMenu = document.getElementById("player");
const bodyMenu = document.getElementById("body");
const situationMenu = document.getElementById("situation");
const allMatches = [...matchMenu.options];  // the full list, so we can bring matches back

function update() {
  // An empty value means "All", so it lets every shot through.
  const picked = shots.filter(shot =>
    (!tournamentMenu.value || shot.tournament === tournamentMenu.value) &&
    (!matchMenu.value || shot.match === matchMenu.value) &&
    (!playerMenu.value || shot.player === playerMenu.value) &&
    (!bodyMenu.value || shot.body === bodyMenu.value) &&
    (!situationMenu.value || shot.situation === situationMenu.value));
  const misses = picked.filter(shot => !shot.goal);
  const goals = picked.filter(shot => shot.goal);
  const layers = [misses, goals];

  // Give the two layers on the chart their new dots.
  Plotly.restyle("chart", {
    x: layers.map(layer => layer.map(shot => shot.x)),
    y: layers.map(layer => layer.map(shot => shot.y)),
    text: layers.map(layer => layer.map(shot => shot.text)),
    "marker.size": layers.map(layer => layer.map(shot => shot.size)),
    name: [`No goal (${misses.length})`, `Goal (${goals.length})`],
  }, [0, 1]);

  const expected = picked.reduce((total, shot) => total + shot.xg, 0);
  document.getElementById("summary").textContent =
    `Shots: ${picked.length}, goals: ${goals.length}, expected goals: ${expected.toFixed(1)}`;
}

function changeTournament() {
  const inTournament = shots.filter(shot =>
    !tournamentMenu.value || shot.tournament === tournamentMenu.value);

  // Only list matches from the chosen tournament, and go back to "All matches".
  const names = new Set(inTournament.map(shot => shot.match));
  matchMenu.replaceChildren(...allMatches.filter(option => !option.value || names.has(option.value)));
  matchMenu.value = "";

  // Count each player's shots in this tournament, then list the busiest first.
  const counts = {};
  for (const shot of inTournament) {
    counts[shot.player] = (counts[shot.player] || 0) + 1;
  }
  const players = Object.entries(counts).sort((a, b) => b[1] - a[1]);

  // Rebuild the player menu, keeping the chosen player if they had a shot.
  const chosen = playerMenu.value;
  playerMenu.replaceChildren(
    new Option("All players", ""),
    ...players.map(([name, count]) => new Option(`${name} (${count})`, name)));
  playerMenu.value = chosen in counts ? chosen : "";

  update();
}

tournamentMenu.addEventListener("change", changeTournament);
matchMenu.addEventListener("change", update);
playerMenu.addEventListener("change", update);
bodyMenu.addEventListener("change", update);
situationMenu.addEventListener("change", update);
changeTournament();
</script>
</body>
</html>
"""

def draw_pitch(fig):
  """Same pitch as before, but plotly wants corners: x0, y0 to x1, y1."""
  line = {"color": LINE_COLOR, "width": 2}
  for x0, y0, x1, y1 in [
    (0, 60, 80, 120),    # half the pitch
    (18, 102, 62, 120),  # penalty area
    (30, 114, 50, 120),  # six-yard box
    (36, 120, 44, 122),  # goal
  ]:
    fig.add_shape(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, line=line, layer="below")
  # The D, as a curve from one side of the box to the other.
  fig.add_shape(type="path", path="M 32,102 Q 40,94 48,102", line=line, layer="below")


def match_name(shot):
  return f"{shot['opponent']}, {shot['match_date']}"


def shot_for_page(shot):
  """Everything the web page needs to know about one shot."""
  result = "Goal" if shot["goal"] else "No goal"
  return {
    "x": shot["y"],  # swapped, so the goal is at the top
    "y": shot["x"],
    "player": shot["player"],
    "tournament": shot["tournament"],
    "match": match_name(shot),
    "goal": bool(shot["goal"]),
    "body": "Header" if shot["body_part"] == "Head" else "Foot",
    "situation": shot["situation"],
    "xg": shot["xg"],
    "size": 8 + 45 * shot["xg"] ** 0.5,
    "text": f"<b>{shot['player']}</b><br>v {shot['opponent']}, {shot['minute']}'<br>"
            f"{shot['match_date']}<br>{result}<br>Chance of scoring: {shot['xg']:.0%}",
  }


def logo_html():
  """The logo is stored inside the page, so there's still only one file to send."""
  if not LOGO.exists():
    print(f"No {LOGO.name} found, so the page has no logo.")
    return ""
  data = base64.b64encode(LOGO.read_bytes()).decode()
  return f'<img src="data:image/jpeg;base64,{data}" alt="Canada Soccer logo">'


def build_chart():
  """The pitch and two empty layers. The page's JavaScript adds the dots."""
  fig = go.Figure()
  draw_pitch(fig)
  for name, color in [("No goal", MISS_COLOR), ("Goal", GOAL_COLOR)]:
    fig.add_trace(go.Scatter(
      x=[], y=[], mode="markers", name=name, hoverinfo="text",
      marker={"color": color, "opacity": 0.75, "line": {"color": "white", "width": 1}},
    ))
  fig.update_layout(
    legend={"orientation": "h", "x": 0.5, "xanchor": "center", "y": -0.02, "itemsizing": "constant"},
    showlegend=True, plot_bgcolor="white", width=900, height=600,
    margin={"t": 20, "b": 40, "l": 20, "r": 20, "autoexpand": False},
  )
  fig.update_xaxes(range=[-1, 81], visible=False)
  fig.update_yaxes(range=[74, 123], visible=False, scaleanchor="x")  # keep the pitch in proportion
  return fig.to_html(full_html=False, div_id="chart")

def build_page(shots, page, logo):
  """Fill in the page's placeholders and return the finished HTML."""
  tournament_options = '<option value="">All tournaments</option>'
  for name in sorted({shot["tournament"] for shot in shots}, key=lambda name: name[-4:]):  # by year
    tournament_options += f'<option value="{name}">{name}</option>'

  matches = sorted({match_name(shot) for shot in shots}, key=lambda name: name[-10:])  # by date
  match_options = '<option value="">All matches</option>'
  for name in matches:
    match_options += f'<option value="{name}">{name}</option>'

  for placeholder, value in [
    ("__LOGO__", logo),
    ("__TOURNAMENTS__", tournament_options),
    ("__MATCHES__", match_options),
    ("__CHART__", build_chart()),
    ("__SHOTS__", json.dumps([shot_for_page(shot) for shot in shots])),
  ]:
    page = page.replace(placeholder, value)

  return page


def main():
  page = build_page(load_shots("Canada"), PAGE, logo_html())
  OUTPUT.write_text(page, encoding="utf-8")
  print(f"Saved {OUTPUT.name}")


if __name__ == "__main__":
  main()
