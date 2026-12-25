-- How many games in each genre or tag feed are also in itch's top 108
WITH daily AS (
    SELECT substr(run_id, 1, 10) AS day, max(run_id) AS run_id
    FROM (
        -- all three pages, or the overall top 108 is incomplete
        SELECT run_id FROM game_records WHERE feed = 'games'
        GROUP BY run_id HAVING count(DISTINCT page) = 3
    )
    GROUP BY day
)
SELECT daily.day, g.feed, count(p.id) AS games
FROM daily
JOIN game_records AS g ON g.run_id = daily.run_id
LEFT JOIN game_records AS p
    ON p.run_id = g.run_id AND p.id = g.id AND p.feed = 'games'
WHERE g.feed LIKE 'games/genre-%' OR g.feed LIKE 'games/tag-%'
GROUP BY daily.day, g.feed
ORDER BY daily.day, g.feed
