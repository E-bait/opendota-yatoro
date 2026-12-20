-- серия побед и поражений
WITH ordered_matches AS (
    SELECT
        match_id,
        started_at,
        won,
        LAG(won) OVER (ORDER BY started_at, match_id) AS previous_won
    FROM main.player_321580662_matches
    WHERE game_mode = 22
      AND lobby_type = 7
),
numbered_matches AS (
    SELECT
        *,
        SUM(
            CASE WHEN won IS DISTINCT FROM previous_won THEN 1 ELSE 0 END
        ) OVER (
            ORDER BY started_at, match_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS streak_id
    FROM ordered_matches
)
SELECT
    CASE WHEN won THEN 'Победы' ELSE 'Поражения' END AS streak_type,
    COUNT(*) AS games,
    MIN(started_at) AS first_match_at,
    MAX(started_at) AS last_match_at
FROM numbered_matches
WHERE won IS NOT NULL
GROUP BY streak_id, won
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY won
    ORDER BY COUNT(*) DESC, MIN(started_at), streak_id
) <= 5
ORDER BY streak_type, games DESC, first_match_at;
-- винрейт по времени игры
WITH duration_groups AS (
    SELECT
        won,
        CASE
            WHEN duration_seconds < 20 * 60 THEN 'До 20 мин'
            WHEN duration_seconds < 30 * 60 THEN '20–29 мин'
            WHEN duration_seconds < 40 * 60 THEN '30–39 мин'
            WHEN duration_seconds < 50 * 60 THEN '40–49 мин'
            ELSE '50+ мин'
        END AS duration_group,
        LEAST(FLOOR(duration_seconds / 600.0), 5) AS duration_order
    FROM main.player_321580662_matches
    WHERE game_mode = 22
      AND lobby_type = 7
      AND duration_seconds > 0
)
SELECT
    duration_group,
    COUNT(*) AS games,
    COUNT(won) AS known_results,
    COUNT(*) FILTER (WHERE won) AS wins,
    ROUND(100.0 * AVG(CAST(won AS INTEGER)), 2) AS win_rate_pct
FROM duration_groups
GROUP BY duration_group
ORDER BY MIN(duration_order);