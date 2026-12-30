"""
STEP 2: Check the data makes sense, using SQL.

Run load_shots.py first, then:   python explore_shots.py

Try changing the queries, or adding your own to the list.
"""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent / "shots.db"

QUERIES = [
    ("Shots and goals in each tournament", """
        SELECT tournament,
               COUNT(DISTINCT match_id) AS matches,
               COUNT(*)                 AS shots,
               SUM(goal)                AS goals
        FROM shots
        GROUP BY tournament
    """),
    ("Does distance matter? (penalties left out)", """
        SELECT CASE WHEN distance < 6  THEN '1. under 6 yards'
                    WHEN distance < 12 THEN '2. 6 to 12'
                    WHEN distance < 18 THEN '3. 12 to 18'
                    WHEN distance < 25 THEN '4. 18 to 25'
                    ELSE                    '5. 25 or more' END AS range,
               COUNT(*)                   AS shots,
               ROUND(100.0 * AVG(goal), 1) AS percent_scored
        FROM shots
        WHERE shot_type <> 'Penalty'
        GROUP BY range
        ORDER BY range
    """),
    # Goals well above xG: finished better than expected. Below: worse.
    ("Canada, match by match", """
        SELECT match_date, team, opponent,
               COUNT(*)                    AS shots,
               SUM(goal)                   AS goals,
               ROUND(SUM(statsbomb_xg), 2) AS xg
        FROM shots
        WHERE team LIKE 'Canada%'
        GROUP BY match_id
        ORDER BY match_date
    """),
]


def main():
    if not DB.exists():
        raise SystemExit("No shots.db yet. Run load_shots.py first.")
    connection = sqlite3.connect(DB)
    for title, sql in QUERIES:
        cursor = connection.execute(sql)
        headers = [column[0] for column in cursor.description]
        table = [headers] + [[str(v) for v in row] for row in cursor]
        widths = [max(len(row[i]) for row in table) for i in range(len(headers))]
        print(f"\n{title}")
        for row in table:
            print("  " + "  ".join(v.ljust(w) for v, w in zip(row, widths)))
    connection.close()


if __name__ == "__main__":
    main()
