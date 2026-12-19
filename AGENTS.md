# Agents

Collects itch.io game feeds for market and niche reporting.

## Layout
- `grpt/__main__.py`: fetches each endpoint, appends JSONL, then imports it into SQLite
- `grpt/itch_endpoints.py`: URL lists; `ENDPOINTS` is what runs
- `grpt/parse_xml.py`: XML to a list of `GameRecord`
- `grpt/GameRecord.py`: `GameRecord` type, one per game in a feed
- `grpt/write_to_sqlite.py`: JSONL to the `game_records` table, skipping rows already stored
- `config.toml`: defines config and output folder (`OUTPUT_DIR`)
- `scripts/schedule.py`: installs the local cron job, settings in `scripts/cron.toml`
- `scripts/read_db.py`: prints a SQLite file read-only, default `tests/fixtures/parsed_xml.db`
- `docs/DESIGN.md`: proposed design and open decisions, not current behavior
- `tests/` contains all tests
- `tests/fixtures` fixtures and sample data for tests

## Commands
- Run: `python -m grpt` (from the repo root; makes live requests and appends data)
- Lint: `flake8`
- Test: `pytest`

## Rules
- Required for every change: `flake8` must pass with no errors
- Keep a delay between requests to itch.io and follow its robots.txt
- Don't hand-edit files in `data/` or `fixtures`
