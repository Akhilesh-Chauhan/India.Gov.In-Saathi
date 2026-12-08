#!/usr/bin/env bash
# One command for a complete evaluation run of the Saathi bot: ask it the golden questions and conversations, grade
# every answer (rule checks and the Bedrock judge), run the second grading pass and build every report file.
#
#   ./run_all.sh RUN [filters] [--no-scenarios] [--no-cost]
#   ./run_all.sh RUN --answers-from OLD_RUN [--no-scenarios] [--no-cost]
#   ./run_all.sh RUN --finish [--no-cost]
#   ./run_all.sh RUN --ask-only [filters] [--no-scenarios]
#     filters (passed to collect.py): --ids Q-001,MT-12   --priority P0 P1   --category Tax   --limit 20
#     --answers-from OLD_RUN: grade the answers already collected in runs/OLD_RUN under the new name RUN. The bot is
#       not asked anything, OLD_RUN is left untouched and so are the bot's answers held in the golden dataset. Rule checks and scores come out the same as before; the
#       judge's marks can differ a little from one grading pass to the next. Where OLD_RUN's answers were also taken
#       from the bot's traces (from_traces.jsonl), they are graded as the traces record them.
#     --ask-only: ask the bot and stop. Nothing is graded and nothing is written to the golden dataset: the answers
#       are saved in runs/RUN/ alone, and as one file runs/RUN/bot_answers.json with the request id of every call
#       (to find the calls in the bot's own traces). The same command again asks only what is still missing. Every
#       question is asked through to the bot's final answer: its question cards are answered, also where the test
#       case says "(no reply)", and a further card after the reply too, up to 3 (collect.py --final-answer).
#     --finish: complete a run that stopped or was left with checks whose judge call failed (ERROR in the reports).
#       Nothing is asked and no saved grade is judged again: only the failed checks are judged, then the second pass
#       and the report files are built.
#   e.g. ./run_all.sh day1                                   the whole golden dataset (questions and conversations)
#        ./run_all.sh day1-p0 --priority P0 --no-scenarios   priority questions only
#        ./run_all.sh check1 --ids Q-001,Q-258,MT-12 --no-cost
#        ./run_all.sh day1-again --answers-from day1         grade day1's saved answers again, as a new run
#        ./run_all.sh day1 --finish                          judge only day1's failed checks, then second pass and reports
#
# Steps: 1 ask the bot (answers already collected for RUN are kept, failed bot calls are asked once more). Each answer
#          is saved with its test case in the golden dataset, as the bot's newest answer, and in runs/RUN/; the later
#          steps take it from the golden dataset (bot_answers.py);
#        2 draft the fixed claim list of any test case that lacks a current one (claims.py; none on a normal run),
#          grade every answer (run_eval.py), then judge again ONLY the checks whose judge call failed (every other
#          grade stays as it is), up to three times while that still helps;
#        3 second pass on the answers that fell short (facts_split.py; run twice so a failed judge call is retried);
#        4 report files (build_reports.sh: report.xlsx, findings_by_test_case.xlsx, the two HTML pages).
# If the judge model itself does not answer (a service fault), grading waits for it, at most JUDGE_WAIT_MIN minutes
# (config.py, default 120). Still down then: the run stops before the second pass and the reports, with everything
# saved, and --finish completes it later.
# The judge's AWS access: a temporary session in eval/.env lasts a few hours (about four on 6 Dec 2026), which is less
# than a full run. Asking the bot needs no AWS access, so the judge is tested before the asking starts and a refusal is
# only reported there. If AWS refuses the access when grading starts or while it runs, the run stops with everything
# saved (exit status 4) and says which command goes on once a fresh session is in eval/.env.
# Needs eval/.env (AWS access for the Bedrock judge), the golden dataset (golden/golden_dataset.json, the one file the
# test cases are read from), the bot's index export (data/citizen-guide-indexed-data_04122026/, or INDEX_EXPORT_DIR), an API
# snapshot and LibreOffice.
set -euo pipefail
RUN=${1:?usage: ./run_all.sh RUN [--ids ...|--priority ...|--category ...|--limit N | --answers-from OLD_RUN | --finish] [--no-scenarios] [--no-cost]}
shift
cd "$(dirname "$0")"
PY=${PY:-../.venv/bin/python}
RUNS=../runs   # the results folder at the repository root, one folder per run
FILTERS=(); SCENARIOS=1; MODE=(); FROM=""; FINISH=0; ASK_ONLY=0; KEEP=()
while [ $# -gt 0 ]; do
  case "$1" in
    --no-scenarios)      SCENARIOS=0 ;;
    --no-cost)           MODE=("$1") ;;
    --finish)            FINISH=1 ;;
    --ask-only)          ASK_ONLY=1; KEEP=(--run-folder-only --final-answer) ;;
    --answers-from)      FROM=${2:?--answers-from needs the name of the run whose answers to grade}; shift ;;
    *)                   FILTERS+=("$1") ;;
  esac
  shift
done
step() { echo; echo "== $(date '+%H:%M:%S') $*"; }
failed_checks() { $PY run_eval.py --run "$RUN" --count-errors; }   # checks without a grade because the judge call failed
judge_down() {  # run_eval.py ends with status 3 when the judge model did not answer within JUDGE_WAIT_MIN
  echo
  echo "STOPPED before the second pass and the reports: the judge model does not answer, so $1."
  echo "Nothing is lost: the bot's answers and every grade given so far are saved in runs/$RUN."
  echo "When the judge answers again:   $2"
  exit 3
}
access_refused() {  # run_eval.py ends with status 4 when AWS refuses the judge's access: the session in eval/.env has expired
  echo
  echo "STOPPED before the second pass and the reports: AWS refused the judge's access (the session in eval/.env has"
  echo "expired or is not accepted), so $1."
  echo "Nothing is lost: the bot's answers and every grade given so far are saved in runs/$RUN."
  echo "Put a fresh session into eval/.env, then:   $2"
  exit 4
}
retry_failed() {  # judge again ONLY the checks whose judge call failed; no other grade is touched. Again while it helps.
  local before after round status
  for round in 1 2 3; do
    before=$(failed_checks)
    if [ "$before" -eq 0 ]; then return 0; fi
    status=0; $PY run_eval.py --run "$RUN" --retry-errors || status=$?
    if [ "$status" -eq 3 ]; then judge_down "$before check(s) have no grade yet" "./run_all.sh $RUN --finish"; fi
    if [ "$status" -eq 4 ]; then access_refused "$before check(s) have no grade yet" "./run_all.sh $RUN --finish"; fi
    if [ "$status" -ne 0 ]; then exit "$status"; fi
    after=$(failed_checks)
    if [ "$after" -ge "$before" ]; then return 0; fi
  done
}
# Before asking the bot anything: grading needs the bot's index export and the API snapshot on this machine.
$PY -c "import config; config.require_bot_content()"
# The golden dataset must be sound (status 2 stops the run). The workbook that shows it is only compared: when it
# differs a note is printed and the run goes on, because the evaluation reads the JSON alone.
status=0; $PY golden_workbook.py check --brief || status=$?
if [ "$status" -ge 2 ]; then exit "$status"; fi

if [ "$ASK_ONLY" = 1 ] && { [ "$FINISH" = 1 ] || [ -n "$FROM" ]; }; then echo "--ask-only asks the bot: leave out --finish and --answers-from"; exit 1; fi
if [ "$FINISH" = 1 ]; then
  # Complete a run: the answers and every saved grade stay; only checks whose judge call failed are judged.
  if [ "${#FILTERS[@]}" -ne 0 ] || [ -n "$FROM" ]; then echo "--finish completes the whole run: leave out ${FILTERS[*]} ${FROM:+--answers-from}"; exit 1; fi
  [ -f "$RUNS/$RUN/results.jsonl" ] || { echo "$RUNS/$RUN has no grades yet: run ./run_all.sh $RUN without --finish"; exit 1; }
  step "1/4 Answers and grades of $RUNS/$RUN are kept (the bot is not asked, no saved grade is judged again)"
  echo "$(failed_checks) check(s) have no grade because their judge call failed"
elif [ -n "$FROM" ]; then
  # Grade answers that are already collected: copy them into the new run folder and skip step 1 altogether.
  [ "${#FILTERS[@]}" -eq 0 ] || { echo "--answers-from grades every saved answer of $RUNS/$FROM; leave out ${FILTERS[*]}"; exit 1; }
  [ -f "$RUNS/$FROM/responses.jsonl" ] || { echo "No collected answers in $RUNS/$FROM (responses.jsonl is missing)"; exit 1; }
  if [ -e "$RUNS/$RUN/results.jsonl" ]; then
    echo "$RUNS/$RUN already holds grades: ./run_all.sh $RUN --finish completes it. To grade the answers afresh, give --answers-from a new run name."; exit 1
  fi
  if [ -e "$RUNS/$RUN/responses.jsonl" ] || [ -e "$RUNS/$RUN/conversations.jsonl" ]; then
    # The same command a second time, after it stopped before any grade was given (the judge did not answer, or AWS
    # refused the access): the answers copied the first time are graded, when they are still those of OLD_RUN.
    if cmp -s "$RUNS/$FROM/responses.jsonl" "$RUNS/$RUN/responses.jsonl"; then
      step "1/4 Answers of $RUNS/$FROM are already in $RUNS/$RUN, copied earlier (the bot is not asked)"
    else
      echo "$RUNS/$RUN already holds other answers: give --answers-from a new run name"; exit 1
    fi
  else
    step "1/4 Answers taken from $RUNS/$FROM (the bot is not asked)"
    mkdir -p "$RUNS/$RUN"
    # from_traces.jsonl (import_traces.py) holds the same answers as the bot's own traces record them, with the passages
    # behind them: with it the new run grades that text, as the golden dataset holds it (bot_answers.py). Until 6 Dec 2026
    # it was not copied, and the answers were graded as first collected (63 of the 498 of 4 Dec read differently).
    for f in responses.jsonl errors_first_attempt.jsonl from_traces.jsonl; do
      if [ -f "$RUNS/$FROM/$f" ]; then cp -p "$RUNS/$FROM/$f" "$RUNS/$RUN/$f"; fi
    done
    if [ "$SCENARIOS" = 1 ] && [ -f "$RUNS/$FROM/conversations.jsonl" ]; then
      cp -p "$RUNS/$FROM/conversations.jsonl" "$RUNS/$RUN/conversations.jsonl"
    fi
  fi
  echo "$(grep -c . "$RUNS/$RUN/responses.jsonl") answers and $( [ -f "$RUNS/$RUN/conversations.jsonl" ] && grep -c . "$RUNS/$RUN/conversations.jsonl" || echo 0) conversations of $RUNS/$FROM are in $RUNS/$RUN"
  if [ -f "$RUNS/$RUN/from_traces.jsonl" ]; then echo "They are graded as the bot's traces record them (from_traces.jsonl is there too)."; fi
else
  if [ "$ASK_ONLY" = 0 ]; then
    # Grading will need the judge. Test it now, so that an expired AWS session is known before the asking and not after
    # it. Asking itself needs no AWS access, so the run goes on either way.
    status=0; $PY judge.py --check || status=$?
    if [ "$status" -ne 0 ]; then
      echo "NOTE: the judge cannot be reached right now (line above). The bot is asked all the same; its answers are saved."
      echo "      Put a fresh AWS session into eval/.env before the grading starts (the asking takes about two hours). If the"
      echo "      grading finds none, the run stops there with everything saved and the same command goes on from the grading."
    fi
  fi
  step "1/4 Asking the bot: questions"
  $PY -u collect.py --run "$RUN" "${KEEP[@]}" "${FILTERS[@]}"
  $PY -u collect.py --run "$RUN" --retry-errors "${KEEP[@]}" "${FILTERS[@]}"
  if [ "$SCENARIOS" = 1 ]; then
    step "1/4 Asking the bot: multi-turn conversations"
    $PY -u collect.py --run "$RUN" --scenarios "${KEEP[@]}" "${FILTERS[@]}"
    $PY -u collect.py --run "$RUN" --scenarios --retry-errors "${KEEP[@]}" "${FILTERS[@]}"
  fi
fi

if [ "$ASK_ONLY" = 1 ]; then
  step "Asked only: no grading; the golden dataset is not written to"
  $PY bot_answers.py export "$RUN"
  exit 0
fi

if [ "$FINISH" = 1 ]; then
  step "2/4 Judging only the checks whose judge call failed"
else
  step "2/4 Grading every answer (rule checks and the Bedrock judge)"
  $PY claims.py build --run "$RUN"   # drafts a claim list only for a test case that has none or whose golden changed
  status=0; $PY run_eval.py --run "$RUN" || status=$?
  if [ "$status" -eq 3 ]; then judge_down "no answer was graded" "the same command again (the answers are kept, the bot is not asked again)"; fi
  if [ "$status" -eq 4 ]; then access_refused "no answer was graded" "the same command again (the answers are kept, the bot is not asked again)"; fi
  if [ "$status" -ne 0 ]; then exit "$status"; fi
fi
retry_failed

step "3/4 Second grading pass on the answers that fell short"
$PY facts_split.py --run "$RUN"
$PY facts_split.py --run "$RUN" | sed -n 1p   # judges again only what a failed judge call left out

step "4/4 Report files"
./build_reports.sh "$RUN" "${MODE[@]}"
echo
echo "Done. Reports in runs/$RUN: report.xlsx, findings_by_test_case.xlsx, saathi-detailed-report.html, saathi-findings.html"
left=$(failed_checks)
if [ "$left" -ne 0 ]; then
  echo "NOTE: $left check(s) still have no grade (ERROR in the reports; the reason is in report.xlsx) although the judge"
  echo "      answers. ./run_all.sh $RUN --finish judges only those again and rebuilds the reports."
fi
