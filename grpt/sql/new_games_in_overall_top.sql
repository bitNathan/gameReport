-- Games in each genre or tag feed that are in itch's top 108 and weren't in
-- that top 108 the previous collected day; days_covered is above 1 when days
-- in between were missed.
-- DISTINCT: a game that changes page during a run is listed twice
WITH daily AS (
    SELECT substr(run_id, 1, 10) AS day, max(run_id) AS run_id
    FROM (
        -- all three pages, or the overall top 108 is incomplete
        SELECT run_id FROM game_records WHERE feed = 'games'
        GROUP BY run_id HAVING count(DISTINCT page) = 3
    )
    GROUP BY day
),
paired AS (
    SELECT *,
        lag(run_id) OVER by_day AS previous_run,
        CAST(julianday(day) - julianday(lag(day) OVER by_day) AS INTEGER)
            AS days_covered
    FROM daily
    WINDOW by_day AS (ORDER BY day)
),
genres AS (
    -- a gap in a feed's pages means a request failed, so its count would be
    -- too low; early runs only have page 1
    SELECT run_id, feed
    FROM game_records
    WHERE feed LIKE 'games/genre-%' OR feed LIKE 'games/tag-%'
    GROUP BY run_id, feed HAVING count(DISTINCT page) = max(page)
)
SELECT paired.day, g.feed,
    count(DISTINCT p.id) FILTER (WHERE b.id IS NULL) AS new_games,
    paired.days_covered
FROM paired
JOIN genres USING (run_id)
JOIN game_records AS g USING (run_id, feed)
LEFT JOIN game_records AS p
    ON p.run_id = g.run_id AND p.id = g.id AND p.feed = 'games'
LEFT JOIN game_records AS b
    ON b.run_id = paired.previous_run AND b.id = g.id AND b.feed = 'games'
WHERE paired.previous_run IS NOT NULL
GROUP BY paired.day, g.feed
ORDER BY paired.day, g.feed
