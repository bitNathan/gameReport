# Agents

Collects itch.io game feeds for market and niche reporting.

## Layout
- `grpt/__main__.py`: fetches each endpoint, appends JSONL, then imports it into SQLite
- `grpt/itch_endpoints.py`: URL lists; `ENDPOINTS` is what runs
- `grpt/parse_xml.py`: XML to a list of `GameRecord`
- `grpt/GameRecord.py`: `GameRecord` type, one per game in a feed
- `grpt/feed.py`: feed URL to `feed`, `page` and `overall_rank`; only compare ranks within one `feed`
- `grpt/write_to_sqlite.py`: JSONL to the `game_records` table, skipping rows already stored (only fills their empty feed columns)
- `grpt/create_dashboard.py`: read-only queries on `data.db` to a static Plotly page, `dashboard.html` in `OUTPUT_DIR`
- `grpt/sql/`: one `.sql` file per dashboard query
- `grpt/templates/`: Jinja2 page template for the dashboard
- `grpt/ntfy.py`: sends run status and errors to an ntfy.sh topic
- `config.toml`: output folder (`OUTPUT_DIR`) and ntfy notifications (`NTFY`, off by default)
- `.env` (gitignored): `NTFY_NAME`, the ntfy.sh topic; only needed with `NTFY=true`, keep it out of commits
- `scripts/schedule.py`: installs the local cron job, settings in `scripts/cron.toml`
- `scripts/read_db.py`: prints a SQLite file read-only, default `tests/fixtures/parsed_xml.db`
- `scripts/backfill_feeds.py`: fills feed columns for complete runs saved before they existed; `RUN_ENDPOINTS` is the list those runs used, don't update it
- `docs/DESIGN.md`: proposed design and open decisions, not current behavior
- `tests/` contains all tests
- `tests/fixtures` fixtures and sample data for tests

## Commands
- Run: `python -m grpt` (from the repo root; makes live requests and appends data)
- Dashboard: `python -m grpt.create_dashboard` (from the repo root; needs an existing `data/data.db`)
- Lint: `flake8`
- Test: `pytest` (skips `e2e` tests)
- E2E tests: `pytest -m e2e` (live requests, sends an ntfy notification; needs `NTFY_NAME` in `.env`)

## Rules
- Required for every change: `flake8` must pass with no errors
- Keep a delay between requests to itch.io and follow its robots.txt
- Don't hand-edit files in `data/` or `fixtures`
