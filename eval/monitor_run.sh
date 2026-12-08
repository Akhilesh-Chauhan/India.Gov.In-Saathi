#!/usr/bin/env bash
# Live view of an evaluation run in the terminal (e.g. one started with run_all.sh, in a second terminal).
#   Collection: answers collected vs expected, answer kinds, unanswered State questions, speed, ETA, last log lines.
#   Grading:    once run_eval.py has started, the harness's own progress view (progress.py) with spend and ETA.
#   Afterwards: the second pass (facts_split.py) and the report files, until run_all.sh has finished.
# Usage:  eval/monitor_run.sh [run name] [refresh seconds] [--once]
#   e.g.  eval/monitor_run.sh                                # the run that was written to most recently, every 15 s
#         eval/monitor_run.sh indexed-v2-full-20261111 15
#         LOG=/path/to/run_all.log eval/monitor_run.sh RUN 15   # also shows the last lines of run_all.sh's output
# Stop with Ctrl+C. It only reads files; it never touches the run.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
# No run name: the run folder whose answers or grading progress were written most recently (not the self-test).
NEWEST=$(ls -t "$HERE"/../runs/*/progress.jsonl "$HERE"/../runs/*/responses.jsonl 2>/dev/null | grep -v '/selftest/' | head -n 1)
RUN=${1:-$( [ -n "$NEWEST" ] && basename "$(dirname "$NEWEST")" )}
[ -n "$RUN" ] || { echo "No run folder with answers in $HERE/runs: give a run name"; exit 1; }
EVERY=${2:-15}
ONCE=${3:-}
PY=${PY:-$HERE/../.venv/bin/python}
DIR=$HERE/../runs/$RUN
export GOLDEN_DATASET=${GOLDEN_DATASET:-$HERE/../golden/golden_dataset.json}
[ -d "$DIR" ] || { echo "No run folder: $DIR"; exit 1; }

# Expected totals, read once from the golden dataset the run uses.
read -r EXP_Q EXP_S < <(cd "$HERE" && "$PY" -c \
  "from golden_set import load_rows, load_scenarios; print(len(load_rows()), len(load_scenarios()))" 2>/dev/null || echo "? ?")

collection_stats() {
  "$PY" - "$DIR" "$EXP_Q" "$EXP_S" <<'PYEOF'
import json, sys, statistics
from collections import Counter
from datetime import datetime
d, exp_q, exp_s = sys.argv[1], sys.argv[2], sys.argv[3]
def rows(name):
    try:
        return [json.loads(l) for l in open(f"{d}/{name}", encoding="utf-8") if l.strip()]
    except FileNotFoundError:
        return []
rs, cs = rows("responses.jsonl"), rows("conversations.jsonl")
n = len(rs)
kinds = Counter(r.get("kind") or ("error" if r.get("error") else "none") for r in rs)
errors = sum(1 for r in rs if r.get("error"))
state_q = [r["id"] for r in rs if r.get("kind") == "clarify"
           and any("state" in str(f.get("type", "")) + str(f.get("key", "")) for f in (r.get("clarify") or {}).get("fields") or [])]
lat = [r["latency_s"] for r in rs if isinstance(r.get("latency_s"), (int, float))]
def bar(done, total, width=40):
    try:
        f = min(1.0, done / int(total))
    except (ValueError, ZeroDivisionError):
        return ""
    return "[" + "#" * int(f * width) + "-" * (width - int(f * width)) + f"] {100 * f:5.1f}%"
print(f"Queries        {n:4d} / {exp_q:<4} {bar(n, exp_q)}")
turns = sum(len(c.get('turns', [])) for c in cs)
print(f"Conversations  {len(cs):4d} / {exp_s:<4} {bar(len(cs), exp_s)}   ({turns} turns)")
if n:
    print("Answer kinds   " + ", ".join(f"{k} {v}" for k, v in kinds.most_common()) + (f"   | errors {errors}" if errors else ""))
    if lat:
        print(f"Latency        median {statistics.median(lat):.1f} s, p95 {sorted(lat)[int(0.95 * (len(lat) - 1))]:.1f} s, max {max(lat):.1f} s")
    ts = sorted(datetime.fromisoformat(r["collected_at"].replace("Z", "+00:00")) for r in rs if r.get("collected_at"))
    if len(ts) >= 2:
        span = (ts[-1] - ts[0]).total_seconds()
        rate = (len(ts) - 1) / span if span > 0 else 0
        left = int(exp_q) - n if exp_q.isdigit() else 0
        eta = f"{left / rate / 60:.0f} min left" if rate and left > 0 else ("done" if left <= 0 else "?")
        print(f"Speed          {rate * 60:.1f} answers/min   ETA {eta}   (last answer {ts[-1].astimezone():%H:%M:%S})")
    if state_q:
        print(f"State asked    {len(state_q)} unanswered 'which State?' replies: {', '.join(state_q[:12])}{' ...' if len(state_q) > 12 else ''}")
    print(f"Last IDs       {', '.join(r['id'] for r in rs[-6:])}")
PYEOF
}

while true; do
  [ -z "$ONCE" ] && clear
  echo "Run: $RUN   ($(date '+%d %b %Y %H:%M:%S'))   refresh every ${EVERY}s, Ctrl+C to stop"
  echo "Golden dataset: $(basename "$GOLDEN_DATASET")"
  echo
  # count only processes whose program is python (shell wrappers also carry the command line)
  count_py() { pgrep -af "$1 --run $RUN( |\$)" 2>/dev/null | awk '$2 ~ /python[0-9.]*$/' | wc -l; }
  collectors=$(count_py collect.py)
  graders=$(count_py run_eval.py)
  splitters=$(count_py facts_split.py)
  drafting=$(pgrep -af "claims.py build --run $RUN( |\$)" 2>/dev/null | awk '$2 ~ /python[0-9.]*$/' | wc -l)
  running() { pgrep -f "$1 $RUN( |\$)" >/dev/null 2>&1 && echo yes || echo no; }
  reporting=$(running build_reports.sh)
  pipeline=$(running run_all.sh)
  echo "Processes      collect.py: ${collectors:-0}   claims.py: ${drafting:-0}   run_eval.py: ${graders:-0}   facts_split.py: ${splitters:-0}   build_reports.sh: $reporting   (run_all.sh running: $pipeline)"
  echo
  echo "== Collection =="
  collection_stats
  for log in "$DIR"/collect_queries.log "$DIR"/collect_scenarios.log; do
    [ -f "$log" ] && { echo "-- $(basename "$log"):"; tail -n 3 "$log" | cut -c1-150; }
  done
  graded=no; stopped=no
  if [ -f "$DIR/progress.jsonl" ]; then
    echo
    echo "== Grading (progress.py) =="
    (cd "$HERE" && "$PY" progress.py --run "$RUN" 2>&1 | tail -n 40)
    tail -n 1 "$DIR/progress.jsonl" 2>/dev/null | grep -q '"stage": *"done"' && graded=yes
    tail -n 1 "$DIR/progress.jsonl" 2>/dev/null | grep -q '"stage": *"stopped' && stopped=yes
    if [ -f "$DIR/results.jsonl" ]; then
      nograde=$(grep -o '"verdict": "ERROR"' "$DIR/results.jsonl" | wc -l)
      [ "$nograde" -gt 0 ] && echo "Saved results: $nograde check(s) have no grade yet (failed judge calls; counted down as each retry round is saved)"
    fi
  fi
  if [ "$graded" = yes ]; then
    echo
    echo "== Second pass and report files =="
    echo "Second pass    $( [ -f "$DIR/facts_split.jsonl" ] && wc -l < "$DIR/facts_split.jsonl" || echo 0) answers split (facts vs guardrails)"
    for f in report.xlsx findings_by_test_case.xlsx saathi-detailed-report.html saathi-findings.html; do
      if [ -f "$DIR/$f" ]; then
        state=$( [ "$DIR/$f" -nt "$DIR/results.jsonl" ] && echo "up to date" || echo "older than the results" )
        printf '%-30s %s  (%s)\n' "$f" "$(date -r "$DIR/$f" '+%H:%M:%S')" "$state"
      else
        printf '%-30s not built yet\n' "$f"
      fi
    done
  fi
  if [ -n "${LOG:-}" ] && [ -f "$LOG" ]; then
    echo
    echo "== $(basename "$LOG") (last lines) =="
    tail -n 6 "$LOG" | cut -c1-160
  fi
  if [ "$graded" = yes ] && [ "$pipeline" = no ] && [ "$reporting" = no ] && [ "${splitters:-0}" = 0 ]; then
    echo
    echo "Finished. Reports in $DIR"
    break
  fi
  if [ "$stopped" = yes ] && [ "$pipeline" = no ] && [ "${graders:-0}" = 0 ]; then
    echo
    echo "The run stopped because the judge model did not answer. Everything is saved; complete it with:  eval/run_all.sh $RUN --finish"
    break
  fi
  [ -n "$ONCE" ] && break
  sleep "$EVERY"
done
