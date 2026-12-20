WITH hero_names (hero_id, hero_name) AS (
    VALUES
        (10, 'Morphling'),
        (1,  'Anti-Mage'),
        (41, 'Faceless Void')
),
ranked_draft AS (
    SELECT *
    FROM main.player_321580662_matches
    WHERE game_mode = 22
      AND lobby_type = 7
)
SELECT
    h.hero_name,
    COUNT(*) AS games,
    COUNT(m.won) AS known_results,
    COUNT(*) FILTER (WHERE m.won) AS wins,
    ROUND(100.0 * AVG(CAST(m.won AS INTEGER)), 2) AS win_rate_pct,
    ROUND(
        SUM(m.kills + m.assists) FILTER (
            WHERE m.deaths IS NOT NULL
        )
        / NULLIF(
            SUM(m.deaths) FILTER (
                WHERE m.kills IS NOT NULL AND m.assists IS NOT NULL
            ),
            0
        ),
        2
    ) AS kda
FROM ranked_draft AS m
JOIN hero_names AS h USING (hero_id)
GROUP BY h.hero_name
ORDER BY games DESC;