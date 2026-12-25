-- Games in each genre or tag feed that weren't there the previous collected
-- day; days_covered is above 1 when days in between were missed
WITH daily AS (
    -- the last run of each day
    SELECT feed, substr(run_id, 1, 10) AS day, max(run_id) AS run_id
    FROM game_records
    WHERE feed LIKE 'games/genre-%' OR feed LIKE 'games/tag-%'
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
WHERE paired.previous_run IS NOT NULL
GROUP BY paired.day, paired.feed
ORDER BY paired.day, paired.feed
