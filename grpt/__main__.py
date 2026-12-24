import os
import tomllib
import time
import json
import traceback
from datetime import datetime

import requests
from dotenv import load_dotenv

from .fetch import FetchError, fetch, log_line
from .itch_endpoints import ENDPOINTS
from .parse_xml import parse_xml_to_gameRecord
from .write_to_sqlite import write_to_sqlite
from .ntfy import ntfy

REQUEST_TIME_SLEEP = 1

# TODO check robots.txt
# TODO use robots.txt sitemap xml?


def main():
    load_dotenv()
    config_path = os.getenv("GAME_REPORT_CONFIG")

    # TODO handle config.toml and .env the same way? bad?
    if not config_path:
        config_path = os.path.join(os.getcwd(), "config.toml")
    with open(config_path, "rb") as fp:
        config = tomllib.load(fp)
    jsonl_path = os.path.join(config["OUTPUT_DIR"], "data.jsonl")
    db_path = os.path.join(config["OUTPUT_DIR"], "data.db")
    os.makedirs(config["OUTPUT_DIR"], exist_ok=True)

    ntfy_name = os.getenv("NTFY_NAME")
    if not ntfy_name:
        raise RuntimeError("NTFY_NAME is not set; add it to .env")

    ntfy(ntfy_name, f"grpt started at {datetime.now().isoformat()}")
    session = requests.Session()
    total = len(ENDPOINTS)
    retried, failed = [], []
    for i, e in enumerate(ENDPOINTS, start=1):
        label = f"{i}/{total}"
        try:
            r, attempts = fetch(e, session=session, label=label)
            if attempts > 1:
                retried.append(e)

            with open(jsonl_path, "a", encoding="utf-8") as file:
                # TODO dedup content? here or in parser?
                file.write(json.dumps(
                    parse_xml_to_gameRecord(
                        r.content, datetime.now().isoformat()
                    ),
                    ensure_ascii=False
                    ) + "\n"
                )

        except FetchError as err:
            failed.append(e)
            ntfy(
                ntfy_name,
                f"Request {label} failed: {err.reason}, "
                f"{err.attempts} attempt(s)\n  {e}",
                tags=["warning"],
                priority="default"
            )
        except Exception as err:
            # fetched fine but couldn't be parsed or saved; not retried
            failed.append(e)
            log_line("ERROR", f"[{label}] could not parse or save: {e}\n"
                     f"{traceback.format_exc()}")
            ntfy(
                ntfy_name,
                f"Error on request {label}\n  {e}: {err!r}",
                tags=["warning"],
                priority="default"
            )
        finally:
            time.sleep(REQUEST_TIME_SLEEP)

    summary = (
        f"grpt fetched {total - len(failed)} of {total} feeds, "
        f"{len(retried)} after retries, {len(failed)} failed"
    )
    if failed:
        log_line("WARNING", summary + ":\n  " + "\n  ".join(failed))
    else:
        log_line("INFO", summary)
    if failed or retried:
        ntfy(
            ntfy_name,
            summary,
            tags=["warning"] if failed else [""],
            priority="default" if failed else "low"
        )

    try:
        write_to_sqlite(jsonl_path, db_path)
    except Exception:
        ntfy(
            ntfy_name,
            f"""Error on writing to sql
            {traceback.format_exc()}""",
            tags=["warning"],
            priority="default"
        )


if __name__ == "__main__":
    main()
