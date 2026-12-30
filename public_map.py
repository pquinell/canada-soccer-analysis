"""
Build the public shot map from the file our AWS pipeline published.

Download published_shots.json first, then:   python public_map.py
"""
import json
import base64

from interactive_map import HERE, PAGE, build_page

SHOTS = HERE / "published_shots.json"
OUTPUT = HERE / "public_shot_map.html"
LOGO = HERE / "statsbomb_logo.png"

def load_published_shots():
  """Canada's men and women, without penalties, biggest chances first."""
  shots = []
  for shot in json.loads(SHOTS.read_text(encoding="utf-8")):
    if not shot["team"].startswith("Canada") or shot["penalty"]:
      continue
    shot["xg"] = shot["statsbomb_xg"]
    shot["body_part"] = "Head" if shot["header"] else "Foot"
    shot["opponent"] = shot["opponent"].removesuffix(" Women's")
    shots.append(shot)
  return sorted(shots, key=lambda shot: shot["xg"], reverse=True)

def statsbomb_credit():
  """StatsBomb asks anyone sharing their data to name them and show their logo."""
  data = base64.b64encode(LOGO.read_bytes()).decode()
  return ('Data and xG: StatsBomb<br>'
          f'<img src="data:image/png;base64,{data}" alt="StatsBomb" style="height: 40px; margin-top: 10px;">')

def main():
  page = PAGE
  for old, new in [
    ("Canada MNT Shot Map", "Canada Shot Map"),
    ("WC2022, Copa America 2024 & WC 2026", "Men's and women's national teams, 2019 to 2024"),
    ("Data: StatsBomb (2022, 2024), WhoScored with my own xG (2026)", statsbomb_credit()),
  ]:
    if old not in page:
      raise SystemExit(f"Can't find this text in PAGE: {old}")
    page = page.replace(old, new)

  # No logo here: this version is public, and the crest belongs to Canada Soccer.
  OUTPUT.write_text(build_page(load_published_shots(), page, logo=""), encoding="utf-8")
  print(f"Saved {OUTPUT.name}")


if __name__ == "__main__":
  main()
