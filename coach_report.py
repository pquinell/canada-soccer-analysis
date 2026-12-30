"""
Build a one-page report for a coach: Canada's men, 2022 and 2024.

Run load_shots.py first, then:   python coach_report.py

It creates coach_report.html. Open it and print to PDF (Letter, one page).
"""
import base64
import json
import sqlite3

from load_shots import DATA, DB, HERE

OUTPUT = HERE / "coach_report.html"
LOGO = HERE / "statsbomb_logo.png"
BIG_CHANCE = 0.2  # a shot that usually goes in at least 1 time in 5
MISSED_TARGET = ("Off T", "Wayward", "Post", "Saved Off Target")

# Clips 2 and 3 were taken almost from the same spot, so move their numbers apart.
NUDGE = {2: -0.85, 3: 0.3}

GOAL, SAVED, MISSED, OTHER = "#257de0", "#00a888", "#e4572e", "#c9c8c0"

STYLE = """
  @page { size: letter; margin: 0; }
  * { box-sizing: border-box; }
  body { font: 10.5pt/1.4 system-ui, sans-serif; color: #191919; margin: 0 auto; width: 8.5in; padding: 0.5in 0.6in; }
  h1 { font-size: 21pt; line-height: 1.15; margin: 0 0 6px; }
  h2 { font-size: 11.5pt; margin: 0 0 4px; }
  p { margin: 0; }
  .lead { font-size: 11.5pt; }
  .small { color: #595959; font-size: 8.5pt; }
  .facts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin: 14px 0 12px; }
  .facts div { border-top: 2px solid #191919; padding-top: 6px; }
  .facts b { display: block; font-size: 17pt; line-height: 1.2; }
  .key { display: flex; justify-content: center; gap: 18px; font-size: 9pt; margin: 4px 0 12px; }
  .key i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; }
  .columns { display: grid; grid-template-columns: 1.15fr 1fr; gap: 26px; }
  table { border-collapse: collapse; width: 100%; font-size: 9.5pt; }
  td, th { text-align: left; padding: 2.5px 6px 2.5px 0; border-bottom: 1px solid #e3e2dc; }
  ul { margin: 0 0 8px; padding-left: 16px; }
  footer { display: flex; justify-content: space-between; align-items: end; gap: 24px; margin-top: 12px; border-top: 1px solid #c9c8c0; padding-top: 8px; }
  footer img { height: 22px; }
"""


def load_all_shots():
  """Every StatsBomb shot except penalties, with its result and match clock."""
  connection = sqlite3.connect(DB)
  connection.row_factory = sqlite3.Row
  shots = [dict(row) for row in connection.execute(
    "SELECT * FROM shots WHERE statsbomb_xg IS NOT NULL AND shot_type <> 'Penalty'")]
  connection.close()

  # The result and the seconds aren't in the database, so read the raw files.
  events = {}
  for match_id in {shot["match_id"] for shot in shots}:
    for event in json.loads((DATA / f"events/{match_id}.json").read_text(encoding="utf-8")):
      if event["type"]["name"] == "Shot":
        events[event["id"]] = event
  for shot in shots:
    event = events[shot["shot_id"]]
    shot["outcome"] = event["shot"]["outcome"]["name"]
    shot["clock"] = f"{event['minute']}:{event['second']:02}"
    shot["half"] = event["period"]
    shot["first_time"] = event["shot"].get("first_time", False)
    shot["in_box"] = shot["x"] >= 102 and 18 <= shot["y"] <= 62
  return shots


def share(shots, test):
  return sum(1 for shot in shots if test(shot)) / len(shots)


def dot(shot, color, number=""):
  """One shot on the pitch. The area of the dot shows how good the chance was."""
  radius = 0.35 + 1.7 * shot["statsbomb_xg"] ** 0.5
  x, y = shot["y"], 120 - shot["x"]
  text = f'<text x="{x + NUDGE.get(number, 0)}" y="{y + 0.42}" class="n">{number}</text>' if number else ""
  return f'<circle cx="{x}" cy="{y}" r="{radius:.2f}" fill="{color}" stroke="#fff" stroke-width=".18"/>{text}'


def pitch(dots):
  return f"""<svg viewBox="9 -2.5 62 31.5" style="width:100%;display:block" role="img"
    aria-label="Shot map with the seven best chances that missed the target numbered">
  <style>.n {{ font: bold 1.2px system-ui; fill: #fff; text-anchor: middle; }}</style>
  <g fill="none" stroke="#a9a89f" stroke-width=".18">
    <path d="M0 34V0H80V34M18 0V18H62V0M30 0V6H50V0M36 0V-2H44V0M32 18A10 10 0 0 0 48 18"/>
  </g>{dots}</svg>"""


def main():
  shots = load_all_shots()
  canada = [shot for shot in shots if shot["team"] == "Canada"]
  others = [shot for shot in shots if shot["team"] != "Canada"]
  big = sorted((s for s in canada if s["statsbomb_xg"] >= BIG_CHANCE), key=lambda s: -s["statsbomb_xg"])
  others_big = [s for s in others if s["statsbomb_xg"] >= BIG_CHANCE]
  missed = [s for s in big if s["outcome"] in MISSED_TARGET]
  scored = [s for s in big if s["goal"]]
  saved = [s for s in big if s not in missed and s not in scored]
  rest = [s for s in canada if s not in big]

  goals = sum(s["goal"] for s in canada)
  expected = sum(s["statsbomb_xg"] for s in canada)
  matches = len({s["match_id"] for s in canada})
  others_missed = share(others_big, lambda s: s["outcome"] in MISSED_TARGET)
  too_far = sum(1 for s in canada if s["x"] < 86)

  dots = "".join(dot(s, OTHER) for s in rest if s["x"] >= 86)
  dots += "".join(dot(s, SAVED) for s in saved) + "".join(dot(s, GOAL) for s in scored)
  dots += "".join(dot(s, MISSED, n) for n, s in enumerate(missed, 1))

  clips = "".join(
    f"<tr><td><b>{n}</b></td><td>{s['opponent']} {s['match_date'][:4]}</td>"
    f"<td>{'1st' if s['half'] == 1 else '2nd'} half, {s['clock']}</td>"
    f"<td>{s['player'].split()[-1]}{' (header)' if s['body_part'] == 'Head' else ''}</td></tr>"
    for n, s in enumerate(missed, 1))
  logo = base64.b64encode(LOGO.read_bytes()).decode()

  OUTPUT.write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Canada men: finishing report</title><style>{STYLE}</style></head><body>
<h1>Canada's best chances are missing the target</h1>
<p class="lead">In {matches} matches at the 2022 World Cup and 2024 Copa America, Canada's men got into good positions.
They scored {goals} goals from chances that would usually bring about {expected:.0f}.</p>

<div class="facts">
  <div><b>{len(missed)} of {len(big)}</b>of Canada's best chances missed the target. For other teams, it was {others_missed:.0%}.</div>
  <div><b>{share(canada, lambda s: s["in_box"]):.0%}</b>of Canada's shots came from inside the box. For other teams, it was {share(others, lambda s: s["in_box"]):.0%}.</div>
  <div><b>{expected / matches:.1f} a match</b>is what Canada's chances were worth in goals. They scored {goals / matches:.1f}.</div>
</div>

{pitch(dots)}
<div class="key">
  <span><i style="background:{MISSED}"></i>Best chances: missed target ({len(missed)})</span>
  <span><i style="background:{SAVED}"></i>Saved ({len(saved)})</span>
  <span><i style="background:{GOAL}"></i>Goal ({len(scored)})</span>
  <span><i style="background:{OTHER}"></i>All other shots ({len(rest)}, {sum(s["goal"] for s in rest)} goals)</span>
</div>

<div class="columns">
  <div>
    <h2>Seven clips to watch</h2>
    <table><tr><th></th><th>Match</th><th>Clock</th><th>Player</th></tr>{clips}</table>
  </div>
  <div>
    <h2>What to look for</h2>
    <ul><li>Was there time for a touch? {sum(1 for s in missed if s["first_time"])} of the 7 were hit first time.</li>
    <li>Was the player balanced, and facing goal?</li>
    <li>Was a teammate better placed?</li></ul>
    <h2>Suggested next step</h2>
    <p><b>Keep creating the same chances.</b> In finishing work, use first-time shots and headers from inside 12 yards, and count shots on target before goals.</p>
  </div>
</div>

<footer><p class="small"><b>How sure is this?</b> It's a small sample. With average finishing, a team would score {goals} or fewer from these chances about 4 times in 100, so luck may be part of it.
A first look at the 2026 World Cup, using different data and a simpler model, was closer to normal: 8 goals from about 10 expected.<br>
A best chance is one that usually goes in at least 1 time in 5. Bigger dot = better chance. Penalties and own goals are left out, and so {'is' if too_far == 1 else 'are'} {too_far} long shot{'' if too_far == 1 else 's'} from the picture.
Prepared by Paul Quinnell. Data: StatsBomb.</p>
<img src="data:image/png;base64,{logo}" alt="StatsBomb"></footer>
</body></html>""", encoding="utf-8")
  print(f"Saved {OUTPUT.name}")


if __name__ == "__main__":
  main()
