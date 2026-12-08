#!/usr/bin/env bash
# Rebuild every report file of a judged run (after run_eval.py and facts_split.py):
#   report.xlsx (rebuilt from results.jsonl when the results are newer, e.g. after apply_overrides.py) and its analysis
#   sheets, findings_by_test_case.xlsx, saathi-detailed-report.html, saathi-findings.html
#
#   ./build_reports.sh RUN             the full view, grading tokens and cost included
#   ./build_reports.sh RUN --no-cost   the same files without grading tokens or cost on the two pages (cost stays in
#                                      report.xlsx)
#
# Workbook formulas are recalculated with LibreOffice by recalc.py (each file as a copy outside the run folder).
set -euo pipefail
RUN=${1:?usage: ./build_reports.sh RUN [--no-cost]}
MODE=${2:-}
cd "$(dirname "$0")"
PY=${PY:-../.venv/bin/python}
DIR="../runs/$RUN"   # the results folder at the repository root
[ -f "$DIR/results.jsonl" ] || { echo "No graded results in $DIR: run run_eval.py --run $RUN first"; exit 1; }

case "$MODE" in
  "")        FLAGS=() ;;
  --no-cost) FLAGS=(--no-cost) ;;
  *)         echo "unknown mode $MODE (use --no-cost)"; exit 1 ;;
esac

if [ ! -f "$DIR/report.xlsx" ] || [ "$DIR/results.jsonl" -nt "$DIR/report.xlsx" ]; then
  $PY run_eval.py --run "$RUN" --report-only
fi
$PY facts_split.py --run "$RUN" --report-only | tail -1
$PY unanswered_split.py --run "$RUN" | tail -1
$PY recalc.py "$DIR/report.xlsx"
$PY findings_sheet.py --run "$RUN" | sed -n 1p
$PY recalc.py "$DIR/findings_by_test_case.xlsx"
$PY report_html.py --run "$RUN" "${FLAGS[@]}"
$PY findings_page.py --run "$RUN" "${FLAGS[@]}"
