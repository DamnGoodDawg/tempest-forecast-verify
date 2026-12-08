#!/usr/bin/env python3
"""
should_capture.py - the gate at the top of the daily capture workflow.

Who starts the capture: the Mac, at 6:23 AM local every day (tools/start-capture.sh via
launchd, which presses "Run workflow" with only_if_missing=true). GitHub's own timer is the
backup. GitHub has been starting the scheduled run 6-13 hours late, and capture.py overwrites
the day's folder, so without this gate a late backup run would replace the morning snapshot
with an afternoon one (or, past midnight, skip a day entirely).

Rules (decide()):
  - workflow_dispatch, only_if_missing false -> capture (a person pressed Run; unchanged).
  - workflow_dispatch, only_if_missing true  -> capture unless today is already captured,
    or it is before 6:00 AM Eastern (same floor as the backup timer).
  - schedule -> capture only if today is not yet captured AND it is 6:00 AM Eastern or later.
    A delayed run landing between midnight and 6:00 AM does nothing: that forecast is too
    early (the house forecast it also collects is published at 5:35 AM) and the Mac's own
    start follows at 6:23.
  - Anything unexpected (unknown event, unreadable folder, any exception) -> capture.
    The gate fails open: losing a day is worse than a late overwrite.

"Captured" means data/<today, Eastern>/tempest.json exists and is a readable JSON object with
a non-empty forecast inside (data.forecast.daily). That file is the irreplaceable Tempest snapshot (capture.py writes
it only after the better_forecast fetch succeeds); a folder holding only the other sources
from a failed run does not count.

CLI: prints one plain-English reason line, writes `capture=true|false` to $GITHUB_OUTPUT and
the reason to $GITHUB_STEP_SUMMARY when those are set, and always exits 0.
  python should_capture.py --event schedule [--only-if-missing true] [--data-dir data]
                           [--now 2026-12-08T06:23:00-05:00]
Tests: python -m unittest test_should_capture
"""
import argparse, datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
MARKER = "tempest.json"
EARLIEST_SCHEDULED = dt.time(6, 0)   # backup timer never captures before 6:00 AM Eastern
HERE = os.path.dirname(os.path.abspath(__file__))


def truthy(v):
    """Workflow inputs arrive as strings ('true'/'false'), or empty on a scheduled run."""
    if isinstance(v, bool):
        return v
    return str(v or "").strip().lower() in ("true", "1", "yes", "on")


def eastern(now=None):
    """Current time in Eastern. A naive `now` is taken as already Eastern."""
    if now is None:
        return dt.datetime.now(ET)
    if now.tzinfo is None:
        return now.replace(tzinfo=ET)
    return now.astimezone(ET)


def is_captured(data_dir, day):
    """True only if the day's Tempest snapshot exists and reads as a real capture.
    Missing, empty or unparseable -> False (which makes the gate capture: fail open)."""
    path = os.path.join(data_dir, day, MARKER)
    if not os.path.isfile(path):
        return False
    try:
        with open(path) as f:
            obj = json.load(f)
    except (OSError, ValueError):
        return False
    try:
        return bool(obj["data"]["forecast"]["daily"])   # a real forecast, not an error body
    except (KeyError, TypeError):
        return False


def decide(event, only_if_missing, now_et, captured):
    """Pure rule table. Returns (capture: bool, reason: str)."""
    day = now_et.date().isoformat()
    clock = now_et.strftime("%-I:%M %p ET")
    if event == "workflow_dispatch":
        if not truthy(only_if_missing):
            return True, f"Capturing: started by hand ({clock}), which always captures."
        if captured:
            return False, (f"Skipping: the morning start found {day} already captured; "
                           f"nothing to do ({clock}).")
        if now_et.time() < EARLIEST_SCHEDULED:   # a start that fires early (clock change, a test)
            return False, (f"Skipping: the morning start ran at {clock}, before 6:00 AM; "
                           f"too early for the day's forecast.")
        return True, f"Capturing: morning start, {day} not captured yet ({clock})."
    if event == "schedule":
        if captured:
            return False, (f"Skipping: GitHub's backup timer ran at {clock} but {day} is "
                           f"already captured.")
        if now_et.time() < EARLIEST_SCHEDULED:
            return False, (f"Skipping: GitHub's backup timer ran at {clock}, before 6:00 AM; "
                           f"too early for the day's forecast. The Mac's 6:23 AM start "
                           f"will capture {day}.")
        return True, (f"Capturing: GitHub's backup timer ran at {clock} and {day} is not "
                      f"captured yet.")
    return True, f"Capturing: unexpected event '{event}', so capturing to be safe ({clock})."


def gate(event, only_if_missing, data_dir, now=None):
    """decide() with the folder check, failing open on any error."""
    try:
        now_et = eastern(now)
        captured = is_captured(data_dir, now_et.date().isoformat())
        return decide(event, only_if_missing, now_et, captured)
    except Exception as e:   # fail open: losing a day is worse than a late overwrite
        return True, f"Capturing: the gate hit an error ({type(e).__name__}: {e}), so capturing to be safe."


def _append(path, text):
    if path:
        try:
            with open(path, "a") as f:
                f.write(text)
        except OSError:
            pass


def main(argv=None):
    capture, reason = True, "Capturing: the gate could not run, so capturing to be safe."
    try:
        p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
        p.add_argument("--event", default=os.environ.get("GITHUB_EVENT_NAME", ""))
        p.add_argument("--only-if-missing", default="")
        p.add_argument("--data-dir", default=os.path.join(HERE, "data"))
        p.add_argument("--now", default="", help="ISO time, for tests (default: now)")
        a = p.parse_args(argv)
        now = dt.datetime.fromisoformat(a.now) if a.now else None
        capture, reason = gate(a.event, a.only_if_missing, a.data_dir, now)
    except (Exception, SystemExit) as e:
        reason = f"Capturing: the gate hit an error ({type(e).__name__}: {e}), so capturing to be safe."
    print(reason)
    _append(os.environ.get("GITHUB_OUTPUT"), f"capture={'true' if capture else 'false'}\n")
    _append(os.environ.get("GITHUB_STEP_SUMMARY"), f"**Capture gate:** {reason}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
