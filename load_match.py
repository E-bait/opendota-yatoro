import json
from pathlib import Path

import duckdb

project_dir = Path(__file__).resolve().parent
json_path = project_dir / "data" / "raw" / "match.json"
db_path = project_dir / "opendota.duckdb"

match = json.loads(json_path.read_text(encoding="utf-8"))
match_id = match["match_id"]

player_rows = [
    (
        match_id,
        player["player_slot"],
        player["hero_id"],
        player.get("kills"),
        player.get("deaths"),
        player.get("assists"),
    )
    for player in match["players"]
]

with duckdb.connect(str(db_path)) as con:
    con.execute("""
        CREATE TABLE matches (
            match_id BIGINT PRIMARY KEY,
            duration_seconds INTEGER,
            radiant_win BOOLEAN
        )
    """)
    con.execute("""
        CREATE TABLE match_players (
            match_id BIGINT,
            player_slot INTEGER,
            hero_id INTEGER,
            kills INTEGER,
            deaths INTEGER,
            assists INTEGER,
            PRIMARY KEY (match_id, player_slot)
        )
    """)

    con.execute("BEGIN")
    try:
        con.execute(
            "INSERT OR REPLACE INTO matches VALUES (?, ?, ?)",
            [match_id, match["duration"], match["radiant_win"]],
        )
        con.execute("DELETE FROM match_players WHERE match_id = ?", [match_id])
        con.executemany(
            "INSERT INTO match_players VALUES (?, ?, ?, ?, ?, ?)",
            player_rows,
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise