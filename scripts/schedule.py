"""Add or remove the local cron job for grpt (Linux / WSL only).

Run with the Python that has the requirements installed, since the cron job
uses that same interpreter.
"""
import argparse
import importlib.util
import shlex
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CONFIG = REPO / "scripts" / "cron.toml"
# Ends our crontab line, so we only ever replace or remove our own job
MARKER = f"# grpt:{REPO}"
# Jobs installed before the package rename; replaced or removed like our own
LEGACY_MARKERS = (f"# gameReport:{REPO}",)


def build_line(schedule: str, log_file: Path) -> str:
    if len(schedule.split()) != 5:
        sys.exit(f"SCHEDULE needs five cron fields, got: {schedule!r}")
    command = (
        f"cd {shlex.quote(str(REPO))} && "
        f"{shlex.quote(sys.executable)} -m grpt "
        f">> {shlex.quote(str(log_file))} 2>&1"
    )
    # cron reads a bare % as a newline
    command = command.replace("%", r"\%")
    return f"{schedule} {command} {MARKER}"


def read_crontab() -> list[str]:
    result = subprocess.run(
        ["crontab", "-l"], capture_output=True, text=True
    )
    if result.returncode == 0:
        return result.stdout.splitlines()
    if "no crontab" in result.stderr:
        return []
    # Stop here: writing now could overwrite jobs we failed to read
    sys.exit(f"Could not read crontab: {result.stderr.strip()}")


def write_crontab(lines: list[str]):
    text = "".join(f"{line}\n" for line in lines)
    result = subprocess.run(["crontab", "-"], input=text, text=True)
    if result.returncode != 0:
        sys.exit("crontab rejected the update; check SCHEDULE")


def cron_is_running() -> bool:
    return any(
        subprocess.run(["pgrep", "-x", name], capture_output=True)
        .returncode == 0
        for name in ("cron", "crond")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--remove", action="store_true",
                       help="remove the job")
    group.add_argument("--dry-run", action="store_true",
                       help="print the crontab line without installing it")
    args = parser.parse_args()

    if not args.remove:
        with open(CONFIG, "rb") as fp:
            config = tomllib.load(fp)
        log_file = REPO / config["LOG_FILE"]
        line = build_line(config["SCHEDULE"], log_file)
        if args.dry_run:
            print(line)
            return
        missing = [
            name for name in ("requests", "dotenv")
            if importlib.util.find_spec(name) is None
        ]
        if missing:
            sys.exit(f"{sys.executable} is missing: {', '.join(missing)}. "
                     "Run this with .venv/bin/python")

    if shutil.which("crontab") is None:
        sys.exit("crontab not found; install cron first")

    current = read_crontab()
    others = [
        row for row in current
        if not row.endswith((MARKER, *LEGACY_MARKERS))
    ]

    if args.remove:
        if others == current:
            print("No job to remove")
        else:
            write_crontab(others)
            print("Removed the job")
        return

    log_file.parent.mkdir(parents=True, exist_ok=True)
    write_crontab([*others, line])
    print(f"Installed:\n{line}")
    if not cron_is_running():
        print("Warning: cron does not seem to be running. "
              "Try: sudo service cron start")


if __name__ == "__main__":
    main()
