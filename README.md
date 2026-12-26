# Readme

Generate a report on indie game trends, market state, and niches.


## Status

- __Working:__ fetches itch.io XML feeds, appends to JSONL, and creates .db for aggregation on a cron schedule; builds a static genre dashboard from it
- __Planned:__ more aggregate stats and dashboard pages, Claude skills, Steam and news sources, and parsing of HTML / JSON endpoints

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m grpt
python -m grpt.create_dashboard
```

### Notifications (optional)

Runs always log to the console. They can also send notifications through [ntfy](https://ntfy.sh), which is off by default. To turn it on without changing the repo's defaults:

1. Create `config.local.toml` (gitignored) in the repo root. It replaces `config.toml`, so include every setting:
   ```toml
   OUTPUT_DIR="data"
   NTFY=true
   ```
2. Point to it and set your topic in `.env`, which cron runs read too:
   ```
   NTFY_NAME=your-private-topic
   GAME_REPORT_CONFIG=config.local.toml
   ```

Subscribe to the topic in the ntfy app. Anyone who knows the topic name can read it, so pick a password-like name.

### Output

Raw output is appended to `data/data.jsonl` and imported into `data/data.db` (configured in `config.toml`), one line per feed holding a list of `GameRecord` objects. Set `GAME_REPORT_CONFIG` in `.env` to use another config file.

## Dashboard

```bash
python -m grpt.create_dashboard
```

Reads `data/data.db` and writes `data/dashboard.html`, a single page that works offline. For each genre it shows, over the last 14 days, how many of its games are in itch.io's overall top 108, how many new games enter the overall top 108 per day, and how many enter the genre's own top 36. Runs fetch the top 108 of each genre; early ones only fetched the top 36.

## Schedule locally (Linux / WSL)

After the quick start, add a daily cron job using `scripts/schedule.py`

The job uses the Python you run this with. It runs daily at 04:50 AM local time and appends output to `logs/cron.log`.

- Change the time or log path in `scripts/cron.toml`, then run the command again
- Preview the crontab line: add `--dry-run`
- Remove the job: add `--remove`
- Run the command again if you move the repo or the virtual environment (remove the job first if moving the repo)

## Architecture

Target design; see [docs/DESIGN.md](docs/DESIGN.md) for details and open decisions.

- Use python scripts to grab rss / Atom feeds and API endpoints for stats
- run using github actions
- Each run generates or appends to JSONL files, then aggregates into basic stats, summary, and a hosted static html doc/dash 
- Create a `.db` release for querying historical data and archive some / all of the report above for the same
- Claude skills
    - Skim current report, compare with previous, compare JSONL diff, and query db for finding trends based on periodic changes
    - Ingest a game design / proposal doc and compare with historical data to report on the games potential market, niche, performance, and prior art

### Sources
- use game rss feeds here https://github.com/dante0747/gamebeeper.gg/blob/main/data%2Ffeeds.json
- Markan MCP graphQL called for Steam info
- Itch xml pages

## Prior art and sources

### Other rss / Atom scraper repos integrating AI
__Prior art__

- https://github.com/piqoni/matcha
- https://github.com/yinan-c/rss-gpt

https://hiimmuc.github.io/projects/ai-digest-daily/
- [ ] less relevant to goals here, check saving and deduping mechanism though

https://awesome.ecosyste.ms/projects/github.com%2Feyeseast%2Ffeed-to-sqlite
- very relevant, a portion of this repo's goals, fork?
- [ ] sec review

### Steam mcp and skill

https://github.com/TMHSDigital/steam-mcp
- [ ] TODO validate security before pointing others towards using this mcp
- sec validation low priority, we can use graphQL MCP above without this

### Basic Report and Manual Analysis on game performance looking at tags

https://jeffzzq.itch.io/work-life/devlog/788676/work-life-22-tags-on-itch

## Claude

__Claude Integration:__ _(proposed, if an agent is pointed at this repo, may integrate into the report / dashboard later)_
- Generate a blog style report based on the information in `data/`.
- OR report on how a proposed game ties into this status.

__Minimal Claude Version:__ _i.e. a minimal version of this project_
- Grabs itch xml pages and rss feeds manually and add rolling reports to a canvas daily

## [LICENSE](./LICENSE.md)

### itch.io data

Collected feed data comes from itch.io. This project is not affiliated with itch.io, and content remains the property of its publishers.

As read on 2026-12-07 (a summary, not legal advice):

- [Terms of Service](https://itch.io/docs/legal/terms) (updated 2023-04-15): Publishers keep ownership of their content; users' license to use and distribute it is limited to what is "permitted through the functionality of the Service".
- [Privacy Policy](https://itch.io/docs/legal/privacy-policy) (last modified 2026-03-26): covers itch.io's handling of personal information.
- [RSS announcement](https://itch.io/updates/rss-feeds-for-browsing-games) (2014-01-07)