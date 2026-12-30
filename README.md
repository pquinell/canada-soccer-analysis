# Canada Shot Analysis

**Is Canada creating enough chances, or not finishing them?**

This project measures the quality of every shot Canada's men and women took at four recent tournaments. It includes an expected goals (xG) model, an interactive shot map made for coaches, and a small AWS pipeline that keeps the data up to date.

![Shot map of Canada's 200 shots, with 10 goals marked in red](docs/shot_map.png)

## What I found

Expected goals (xG) is the chance that a shot becomes a goal, based on similar shots. Penalties and own goals are left out.

| Tournament              | Shots   | Goals  | Expected goals |
| ----------------------- | ------- | ------ | -------------- |
| Women's World Cup 2019  | 60      | 4      | 5.7            |
| Men's World Cup 2022    | 34      | 1      | 3.1            |
| Women's World Cup 2023  | 43      | 1      | 3.1            |
| Copa America 2024 (men) | 63      | 4      | 6.9            |
| **Total**               | **200** | **10** | **19.0**       |

- **The chances were there, but the goals weren't.** Canada scored about half as many as expected, and both teams were below expectation.
- **Headers stand out.** 41 headers brought 2 goals, when about 5 would be expected.
- **The best chances missed the target.** Canada's men missed the target with 7 of their 13 best chances. For other teams at the same tournaments, it was 25%. See the [one-page coach report](docs/coach_report.pdf).

**What I'd ask a coach:** does this match what you saw? I'd start with video of those seven chances, then the headers.

These are small samples from 16 matches, and some of this could be bad luck. The numbers show where to look, not why it happened.

## How it works

```
StatsBomb open data
        |
        v
1. List matches     Canada's men's and women's matches
        |
        v
2. Process matches  up to 5 at once: save raw data, clean shots, add xG
        |
        v
3. Check data       stop here if anything looks wrong
        |
        v
4. Publish          one file for the shot map
```

The pipeline runs weekly on AWS using Step Functions, Lambda and S3. It's defined in [`pipeline/template.yaml`](pipeline/template.yaml), so it can be rebuilt from scratch.

**Bad data never gets published.** For every match, the goals in the data have to add up to the final score. The checks also look for shots off the pitch and impossible xG values.

## The model

The model is a logistic regression that uses four things: distance, angle to the goal, whether it was a header, and whether it was a direct free kick. I chose it because it's easy to explain, and there are only 215 goals to learn from.

It was trained on 2,171 shots from the 2022 World Cup and Copa America 2024. I tested it in two ways:

| Test                                                   | Baseline | This model | StatsBomb xG  |
| ------------------------------------------------------ | -------- | ---------- | ------------- |
| Shots from matches held out of training                | 0.323    | 0.285      | 0.258         |
| 2026 World Cup: 2,556 shots, a different data provider | 0.344    | 0.299      | not available |

These are log loss scores, where lower is better. The baseline gives every shot the same chance. In the 2026 test, the model predicted 257 goals and 278 were scored.

StatsBomb's model is better, as it also knows where the goalkeeper and defenders were. **The findings above use StatsBomb's xG, not mine.**

## Problems I had to solve

- **Two providers, two pitches.** WhoScored and StatsBomb use different pitch sizes and opposite left and right. I matched them using the pitch markings, so a shot from the edge of the box lands in the same place in both.
- **"Open play" didn't mean open play.** StatsBomb's shot type counts a header from a corner as open play. I used how the move started instead.
- **An own goal was listed as a shot.** Left in, it would have given Qatar a goal from 117 yards.
- **A check that was too strict.** The pipeline stopped on a shot that was "off the pitch". It was Katie McCabe's goal for Ireland against Canada in 2023, scored straight from a corner. The check now allows one yard.

## Limits

- The model learned only from men's matches. For Canada's women, it predicts more goals than StatsBomb's xG does (11.0 against 8.9), so it needs women's data before it's used for them.
- It doesn't know about defenders, goalkeepers or the type of pass before the shot.
- Player numbers are too small to rank finishing. They're better for showing who gets into good positions.

## What I'd build next

1. Train and test the model on women's matches.
2. Add goalkeeper and defender positions.
3. For use with a real team: access controls, player privacy rules and an alert when a run fails.

## Run it yourself

```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python load_shots.py      # downloads about 275 MB of StatsBomb data
python explore_shots.py   # first look at the data
python train_xg.py        # trains and tests the model
```

| File                                                 | What it does                                              |
| ---------------------------------------------------- | --------------------------------------------------------- |
| `load_shots.py`                                      | Downloads StatsBomb matches and saves the shots to SQLite |
| `train_xg.py`                                        | Trains the model and tests it on held-out matches         |
| `add_wc2026.py`                                      | Converts WhoScored's 2026 data to match StatsBomb's       |
| `check_model.py`                                     | Tests the model on all 104 matches from 2026              |
| `predict_2026.py`                                    | Adds xG to Canada's 2026 shots                            |
| `export_model.py`                                    | Saves the trained model for AWS                           |
| `shot_map.py`, `interactive_map.py`, `public_map.py` | Draw the shot maps                                        |
| `pipeline/`                                          | The AWS pipeline                                          |

The 2026 scripts need a copy of [wc2026-events](https://github.com/nlbair/wc2026-events) in this folder.

## How I used AI

I built this with Claude Code as a coding partner. I tested its output against real results, such as final scores and held-out matches. Several of the problems above were found that way.

## Data and credits

No match data is stored in this repo.

- **StatsBomb:** [open data](https://github.com/hudl/open-data), used under their user agreement.
- **WhoScored:** 2026 World Cup data, collected by [Noah Bair](https://github.com/nlbair/wc2026-events).

This is an independent project. It isn't connected to or endorsed by Canada Soccer, StatsBomb or WhoScored.

<img src="statsbomb_logo.png" alt="StatsBomb" height="40">
