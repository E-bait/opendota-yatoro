from pathlib import Path

import duckdb
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
MATCHES_PATH = PROJECT_DIR / "data/player_321580662_matches.csv"
HEROES_PATH = PROJECT_DIR / "data/raw/heroes.json"
MODES = {1: "All Pick", 2: "Captains Mode", 3: "Random Draft", 4: "Single Draft",
         16: "Captains Draft", 18: "Ability Draft", 19: "Event",
         22: "All Draft", 23: "Turbo"}
LOBBIES = {0: "Normal", 1: "Practice", 2: "Tournament", 4: "Co-op Bots",
           5: "Ranked Team", 6: "Ranked Solo", 7: "Ranked",
           9: "Battle Cup", 12: "Event", 13: "Gauntlet"}


def load_matches() -> pd.DataFrame:
    with duckdb.connect() as con:
        matches = con.execute("""
            SELECT account_id, match_id, started_at,
                   duration_seconds, CAST(hero_id AS INTEGER) AS hero_id,
                   CAST(game_mode AS INTEGER) AS game_mode,
                   CAST(lobby_type AS INTEGER) AS lobby_type,
                   won, kills, deaths, assists
            FROM read_csv(?, types = {
                'match_id': 'BIGINT', 'started_at': 'TIMESTAMPTZ', 'won': 'BOOLEAN'
            })
            ORDER BY started_at, match_id
        """, [str(MATCHES_PATH)]).df()
    names = pd.read_json(HEROES_PATH).set_index("id")["localized_name"]
    matches["hero"] = matches["hero_id"].map(names).fillna(
        "Герой #" + matches["hero_id"].astype("string").fillna("?")
    )
    matches["started_at"] = pd.to_datetime(matches["started_at"], utc=True)
    matches["year"] = matches["started_at"].dt.year
    matches["mode"] = matches["game_mode"].map(MODES).fillna(
        "Режим #" + matches["game_mode"].astype("string").fillna("?")
    )
    matches["lobby"] = matches["lobby_type"].map(LOBBIES).fillna(
        "Лобби #" + matches["lobby_type"].astype("string").fillna("?")
    )
    matches["mode_label"] = matches["mode"] + " / " + matches["lobby"]
    return matches


def summarize(matches: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    groups = matches.groupby(keys, observed=True)
    result = groups.agg(games=("match_id", "size"), known=("won", "count"), wins=("won", "sum"))
    result["win_rate"] = result["wins"] / result["known"].where(result["known"] > 0) * 100
    combat = matches.dropna(subset=["kills", "deaths", "assists"])
    totals = combat.groupby(keys, observed=True)[["kills", "deaths", "assists"]].sum()
    result["kda"] = (totals["kills"] + totals["assists"]) / totals["deaths"].where(totals["deaths"] > 0)
    return result.reset_index()


def streaks(matches: pd.DataFrame) -> pd.DataFrame:
    with duckdb.connect() as con:
        con.register("filtered_matches", matches[["match_id", "started_at", "won"]])
        return con.sql("""
            WITH ordered AS (
                SELECT *, LAG(won) OVER (ORDER BY started_at, match_id) AS previous_won
                FROM filtered_matches
            ),
            numbered AS (
                SELECT *, SUM((won IS DISTINCT FROM previous_won)::INTEGER)
                    OVER (ORDER BY started_at, match_id ROWS UNBOUNDED PRECEDING) AS streak_id
                FROM ordered
            )
            SELECT CASE WHEN won THEN 'Победы' ELSE 'Поражения' END AS outcome,
                   COUNT(*) AS games,
                   CAST(MIN(started_at) AT TIME ZONE 'UTC' AS DATE) AS first_match,
                   CAST(MAX(started_at) AT TIME ZONE 'UTC' AS DATE) AS last_match
            FROM numbered
            WHERE won IS NOT NULL
            GROUP BY streak_id, won
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY won ORDER BY COUNT(*) DESC, MIN(started_at), streak_id
            ) <= 5
            ORDER BY won DESC, games DESC, first_match
        """).df()
