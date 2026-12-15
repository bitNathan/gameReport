# Agents

Collects itch.io game feeds for market and niche reporting.

## Layout
- `gameReport/__main__.py`: fetches each endpoint and appends JSONL
- `gameReport/itch_endpoints.py`: URL lists; `ENDPOINTS` is what runs
- `gameReport/parse_xml.py`: XML to dict
- `config.toml`: defines config and output folder (`OUTPUT_DIR`)
- `scripts/schedule.py`: installs the local cron job, settings in `scripts/cron.toml`
- `scripts/read_db.py`: prints a SQLite file read-only, default `tests/fixtures/parsed_xml.db`
- `docs/DESIGN.md`: proposed design and open decisions, not current behavior
- `tests/` contains all tests
- `tests/fixtures` fixtures and sample data for tests

## Commands
- Run: `python -m gameReport` (from the repo root; makes live requests and appends data)
- Lint: `flake8`
- Test: `pytest`

## Rules
- Required for every change: `flake8` must pass with no errors
- Keep a delay between requests to itch.io and follow its robots.txt
- Don't hand-edit files in `data/` or `fixtures`
