import os
import tomllib
import time
import json
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

from .itch_endpoints import ENDPOINTS
from .parse_xml import parse_xml_to_gameRecord
from .write_to_sqlite import write_to_sqlite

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

    print("sending requests...")  # TODO use log option instead of print
    for i, e in enumerate(ENDPOINTS):
        try:
            r = requests.get(e, timeout=10)
            r.raise_for_status()

            with open(jsonl_path, "a", encoding="utf-8") as file:
                # TODO dedup content? here or in parser?
                file.write(json.dumps(
                    parse_xml_to_gameRecord(
                        r.content, datetime.now(timezone.utc).isoformat()
                    ),
                    ensure_ascii=False
                    ) + "\n"
                )

            # TODO cron job collects and logs all raw output
            # reformat to logging and collecting actual information
            print(f"request {i} of {len(ENDPOINTS)}", end='\r')

        except Exception as err:
            print(f"{e}: {err!r}")  # TODO log raised error
        finally:
            time.sleep(REQUEST_TIME_SLEEP)
    print("Saving to db...")
    write_to_sqlite(jsonl_path, db_path)


if __name__ == "__main__":
    main()
