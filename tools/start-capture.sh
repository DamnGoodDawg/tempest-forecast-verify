#!/bin/bash
# tools/start-capture.sh - the Mac's 6:23 AM start of the daily capture.
#
# launchd (launchd/com.taylor.scoreboard-capture.plist) runs this every morning. It presses
# "Run workflow" on the capture job with only_if_missing=true, so the run captures today
# unless today is already captured. GitHub's own timer stays as the backup.
#
# Uses the Mac's stored GitHub login (`gh auth login`, needs the workflow permission); no
# secrets here. Tries 3 times, 60 s apart, in case the network is not up yet. One
# timestamped line per attempt goes to the log. Exit 0 on success, non-zero after the last
# failure.
#
#   tools/start-capture.sh            # the real thing
#   tools/start-capture.sh --dry-run  # print the command it would run, call nothing, exit 0
#
# Overridable for tests: SCOREBOARD_CAPTURE_LOG (log file), SCOREBOARD_CAPTURE_DELAY (seconds
# between attempts), SCOREBOARD_GH (path to a fake gh).

REPO="DamnGoodDawg/tempest-forecast-verify"
LOG="${SCOREBOARD_CAPTURE_LOG:-$HOME/Library/Logs/scoreboard-capture.log}"
DELAY="${SCOREBOARD_CAPTURE_DELAY:-60}"
ATTEMPTS=3

DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    *) echo "usage: $0 [--dry-run]" >&2; exit 2 ;;
  esac
done

log() {
  mkdir -p "$(dirname "$LOG")" 2>/dev/null
  echo "$(date '+%Y-%m-%d %H:%M:%S %Z') $*" >> "$LOG"
}

# launchd gives a bare PATH, so look in the usual place first.
if [ -n "$SCOREBOARD_GH" ]; then
  GH="$SCOREBOARD_GH"                    # tests only: a fake gh
elif [ -x /usr/local/bin/gh ]; then
  GH=/usr/local/bin/gh
else
  GH="$(command -v gh)"
fi

CMD=("${GH:-gh}" workflow run capture.yml --repo "$REPO" --ref main -f only_if_missing=true)

if [ "$DRY_RUN" = 1 ]; then
  echo "${CMD[*]}"
  log "dry run: would run: ${CMD[*]}"
  exit 0
fi

if [ -z "$GH" ]; then
  log "attempt 0/$ATTEMPTS: failed: gh not found (looked in /usr/local/bin and PATH)"
  exit 127
fi

for i in $(seq 1 "$ATTEMPTS"); do
  out="$("${CMD[@]}" 2>&1)"
  rc=$?
  if [ "$rc" = 0 ]; then
    log "attempt $i/$ATTEMPTS: ok: started the capture run ${out//$'\n'/ }"
    exit 0
  fi
  log "attempt $i/$ATTEMPTS: failed (exit $rc): ${out//$'\n'/ }"
  [ "$i" -lt "$ATTEMPTS" ] && sleep "$DELAY"
done
exit 1
