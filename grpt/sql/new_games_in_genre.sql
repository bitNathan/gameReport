-- Games in the top 36 of each genre or tag feed that weren't there the
-- previous collected day; days_covered is above 1 when days in between were
-- missed. Only page 1: early runs have no other, so every game on a deeper
-- page would look new
WITH daily AS (
    -- the last run of each day
    SELECT feed, substr(run_id, 1, 10) AS day, max(run_id) AS run_id
    FROM game_records
    WHERE page = 1 AND (feed LIKE 'games/genre-%' OR feed LIKE 'games/tag-%')
    GROUP BY feed, day
),
paired AS (
    SELECT *,
        lag(run_id) OVER by_feed AS previous_run,
        CAST(julianday(day) - julianday(lag(day) OVER by_feed) AS INTEGER)
            AS days_covered
    FROM daily
    WINDOW by_feed AS (PARTITION BY feed ORDER BY day)
)
SELECT paired.day, paired.feed, sum(b.id IS NULL) AS new_games,
    paired.days_covered
FROM paired
JOIN game_records AS g USING (feed, run_id)
LEFT JOIN game_records AS b
    ON b.run_id = paired.previous_run AND b.feed = g.feed AND b.id = g.id
    AND b.page = 1
WHERE paired.previous_run IS NOT NULL AND g.page = 1
GROUP BY paired.day, paired.feed
ORDER BY paired.day, paired.feed
