-- How many games in each genre or tag feed are also in itch's top 108.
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
genres AS (
    -- a gap in a feed's pages means a request failed, so its count would be
    -- too low; early runs only have page 1
    SELECT run_id, feed
    FROM game_records
    WHERE feed LIKE 'games/genre-%' OR feed LIKE 'games/tag-%'
    GROUP BY run_id, feed HAVING count(DISTINCT page) = max(page)
)
SELECT daily.day, g.feed, count(DISTINCT p.id) AS games
FROM daily
JOIN genres USING (run_id)
JOIN game_records AS g USING (run_id, feed)
LEFT JOIN game_records AS p
    ON p.run_id = g.run_id AND p.id = g.id AND p.feed = 'games'
GROUP BY daily.day, g.feed
ORDER BY daily.day, g.feed
