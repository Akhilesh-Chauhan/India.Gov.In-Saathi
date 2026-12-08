"""The bot's answers: where they are saved, and where the checks and the reports take them from.

When a run asks the bot (collect.py), every answer is saved twice:
- with its test case in the golden dataset (golden/golden_dataset.json, field bot_response): the NEWEST answer of
  each test case, marked with the name of its run. The next run that asks the test case overwrites it;
- in the run's own folder, runs/<run>/responses.jsonl and conversations.jsonl: every answer of that run, which no
  later run touches. The bot's raw stream is kept here only.

Every step that grades or reports on a run reads its answers through this module (questions, conversations): an answer
comes from the golden dataset while the dataset still holds that run's answer (same run, same collection time), and
from the run's own folder once a later run has overwritten it. So an earlier run can always be graded and reported
again on its own answers.

Once the run's calls have been found in the assistant's own traces (import_traces.py), the run folder also holds
from_traces.jsonl: each answer as the trace records the reply (the text with the general-guidance block, the final
citations, the trace ids) and the passages behind it (retrieve_context). The answers are then read from there, and the
answers as collected (responses.jsonl, conversations.jsonl) stay as they were.

  python bot_answers.py status          which runs' answers the golden dataset holds now
  python bot_answers.py take RUN        put RUN's saved answers into the golden dataset, where they are newer than the
                                        ones it holds (after the dataset was restored from an earlier copy, for example)
  python bot_answers.py export RUN [--out FILE]
                                        RUN's answers as ONE file (default runs/RUN/bot_answers.json): every question
                                        and conversation with the bot's answer, and a list of every call made to the
                                        bot with its request id, to find the call's trace in the bot's own logs

A run can also keep its answers out of the golden dataset (collect.py --run-folder-only, run_all.sh --ask-only): they
are then in the run folder alone, and the dataset's answers stay as they are.
"""
import argparse
import atexit
import json
import sys
from collections import Counter
from pathlib import Path

import config
import golden_set

QUESTIONS, CONVERSATIONS = "responses.jsonl", "conversations.jsonl"
FROM_TRACES = "from_traces.jsonl"  # written by import_traces.py: {"id", "bot_response", "retrieve_context"} per test case
ONLY_IN_RUN = ("id", "raw")  # not repeated in the dataset: the id is the test case's own, the raw stream is bulky
_noted = set()


def for_dataset(run, rec):
    """An answer as the golden dataset keeps it: the run's name, then the record without its id and raw stream."""
    return {"run": run, **{k: v for k, v in rec.items() if k not in ONLY_IN_RUN}}


_traced = {}  # file -> ((mtime, size), lines by test id): from_traces.jsonl is 11 MB and is asked for more than once


def traced(run_dir):
    """{test id: its line of runs/<run>/from_traces.jsonl}: the run's answers as the assistant's traces record them
    (read only; read once in a process, and again only when the file has changed)."""
    path = Path(run_dir) / FROM_TRACES
    stamp = (path.stat().st_mtime_ns, path.stat().st_size) if path.exists() else None
    seen = _traced.get(str(path))
    if not seen or seen[0] != stamp:
        seen = _traced[str(path)] = (stamp, {x["id"]: x for x in config.read_jsonl(path)})
    return seen[1]


def as_traced(rec, lines):
    """The answer as its trace records it, where the import holds this very answer (same collection time); else as
    collected. The raw stream stays with it."""
    line = lines.get(rec["id"])
    if line and line["bot_response"].get("collected_at") == rec.get("collected_at"):
        return {**{k: rec[k] for k in ONLY_IN_RUN if k in rec}, **line["bot_response"]}
    return rec


DATASET_EVERY = 25  # answers put into the golden dataset together: each write of it rewrites the whole 17 MB file
_waiting = {}        # test id -> answer: saved in the run folder already, on its way into the golden dataset


def save(run_dir, rec, dataset=True):
    """Saves one answer (a question's, or a whole conversation's) in the run folder, at once, and, unless dataset is
    False, in the golden dataset: together with the answers that follow it (flush: every DATASET_EVERY answers and
    when the process ends). Should the process be killed before that, the answer is still in the run folder, the
    steps that read the run take it from there, and the next collection of the run puts it into the dataset (settle)."""
    run_dir = Path(run_dir)
    config.append_jsonl(run_dir / (CONVERSATIONS if "turns" in rec else QUESTIONS), rec)
    if dataset:
        _waiting[rec["id"]] = for_dataset(run_dir.name, rec)
        if len(_waiting) >= DATASET_EVERY:
            flush()


def flush():
    """Puts the answers that are waiting into the golden dataset (also done when the process ends)."""
    if _waiting:
        waiting = dict(_waiting)
        _waiting.clear()
        golden_set.keep_bot_responses(waiting)


atexit.register(flush)


def _of_run(run_dir, name):
    run_dir = Path(run_dir)
    records = config.read_jsonl(run_dir / name)
    if not records:
        return records
    held, out, differ, lines = golden_set.bot_responses(), [], [], traced(run_dir)
    for rec in records:
        rec = as_traced(rec, lines)
        copy = held.get(rec["id"])
        if copy and copy.get("run") == run_dir.name and copy.get("collected_at") == rec.get("collected_at"):
            mine = for_dataset(run_dir.name, rec)
            if copy != mine:  # the same answer, changed by hand in one of the two places
                differ.append(rec["id"])
            rec = {**{k: rec[k] for k in ONLY_IN_RUN if k in rec}, **{k: v for k, v in copy.items() if k != "run"}}
        out.append(rec)
    if differ and (run_dir.name, name) not in _noted:
        _noted.add((run_dir.name, name))
        print(f"NOTE: {len(differ)} answer(s) of {run_dir.name} read differently in the golden dataset and in "
              f"runs/{run_dir.name}/{name} ({', '.join(differ[:20])}{' ...' if len(differ) > 20 else ''}): the golden "
              "dataset's text is used. One of the two was changed by hand after the bot answered.", file=sys.stderr)
    return out


def questions(run_dir):
    """The run's answers to the questions, one record each, as collect.py saved them."""
    return _of_run(run_dir, QUESTIONS)


def conversations(run_dir):
    """The run's conversations, one record each with the bot's answer at every turn."""
    return _of_run(run_dir, CONVERSATIONS)


def status():
    data = golden_set.read()
    for label, cases in (("questions", data["questions"]), ("conversations", data["conversations"])):
        held = [c["bot_response"] for c in cases if c.get("bot_response")]
        traces = sum(bool(c.get("retrieve_context")) for c in cases)
        print(f"{label}: the golden dataset holds an answer for {len(held)} of {len(cases)}"
              + (f", the passages behind it for {traces} (from the assistant's traces)" if held else ""))
        for run, n in Counter(str(h.get("run")) for h in held).most_common():
            times = sorted(str(h.get("collected_at") or "")[:10] for h in held if str(h.get("run")) == run)
            saved = "" if (config.RUNS_DIR / run).is_dir() else "  (no folder runs/" + run + " on this machine)"
            print(f"  {n:>4} from run {run}, collected {times[0]}" + (f" to {times[-1]}" if times[-1] != times[0] else "") + saved)


def settle(run_dir):
    """Puts into the golden dataset the answers of the run folder that are newer than the ones the dataset holds for
    their test cases. Returns (answers saved in the run, put into the dataset, ids no longer in the dataset)."""
    run_dir = Path(run_dir)
    lines = traced(run_dir)
    records = [as_traced(r, lines) for r in config.read_jsonl(run_dir / QUESTIONS) + config.read_jsonl(run_dir / CONVERSATIONS)]
    held = golden_set.bot_responses()
    newer = {r["id"]: for_dataset(run_dir.name, r) for r in records
             if str(r.get("collected_at") or "") > str((held.get(r["id"]) or {}).get("collected_at") or "")}
    contexts = {i: lines[i]["retrieve_context"] for i, r in newer.items()
                if i in lines and lines[i]["bot_response"].get("collected_at") == r.get("collected_at")}
    unknown = golden_set.keep_bot_responses(newer, contexts=contexts) if newer else []
    return len(records), len(newer), unknown


def take(run):
    records, newer, unknown = settle(config.RUNS_DIR / run)
    if not records:
        raise SystemExit(f"No saved answers in {config.RUNS_DIR / run}")
    print(f"{run}: {records} saved answers; {newer - len(unknown)} put into the golden dataset, "
          f"{records - newer} left alone (the dataset holds the same or a newer answer)"
          + (f", {len(unknown)} of test cases no longer in the dataset ({', '.join(unknown[:15])})" if unknown else ""))


def _calls(test_id, question, rec, turn=None):
    """The calls made to the bot for one answer: the reply that was a question card, if the user's reply followed it,
    then the answer. Each with the ids the bot gave it."""
    out, first = [], rec.get("clarify_first") or {}
    cards = ([first] if first else []) + list(rec.get("clarify_later") or [])
    steps = [("question card" if n == 1 else f"question card {n}", card) for n, card in enumerate(cards, 1)]
    steps.append(("answer after the reply to the card" if len(cards) == 1 else
                  "answer after the replies to the cards" if cards else "answer", rec))
    for step, part in steps:
        out.append({"test_id": test_id, **({"turn": turn} if turn else {}), "step": step, "question": question,
                    "request_id": part.get("request_id"), "conversation_id": part.get("conversation_id"),
                    "answer_id": part.get("answer_id"), **({"trace_id": part["trace_id"]} if part.get("trace_id") else {}),
                    "error": rec.get("error") if part is rec else None})
    return out


def export(run, out=None):
    """One file with every answer of the run, for reading and for matching with the bot's own logs."""
    run_dir = config.RUNS_DIR / run
    asked, played = questions(run_dir), conversations(run_dir)
    if not asked and not played:
        raise SystemExit(f"No saved answers in {run_dir}")
    data = golden_set.view()
    order = {i: n for n, i in enumerate(c["id"] for c in data["questions"] + data["conversations"])}
    asked.sort(key=lambda r: order.get(r["id"], len(order)))
    played.sort(key=lambda r: order.get(r["id"], len(order)))
    calls = [c for r in asked for c in _calls(r["id"], r.get("query"), r)]
    calls += [c for r in played for n, t in enumerate(r["turns"], 1) for c in _calls(r["id"], t.get("user"), t, turn=n)]
    times = sorted(str(r.get("collected_at")) for r in asked + played)
    failed = [r["id"] for r in asked if r.get("error")] + [r["id"] for r in played
                                                           if any(t.get("error") or not (t.get("answer") or "").strip() for t in r["turns"])]
    data = {
        "note": (f"The assistant's answers of run {run}: every question and conversation of the golden dataset that the run "
                 "asked, with the answer as collected (as the assistant's trace records it, where the run's traces were "
                 "imported: from_traces.jsonl). 'bot_calls' lists every call made to the assistant with the ids it "
                 "returned (request_id, conversation_id, answer_id; trace_id once imported), to find each call's trace in "
                 "the assistant's logs. The raw streams are in responses.jsonl beside this file."),
        "run": run, "bot_api": saathi_api(), "collected_from": times[0], "collected_to": times[-1],
        "counts": {"questions": len(asked), "conversations": len(played), "conversation_turns": sum(len(r["turns"]) for r in played),
                   "bot_calls": len(calls), "answered_after_a_question_card": sum(c["step"] == "question card" for c in calls),
                   "further_question_cards": sum(c["step"].startswith("question card ") for c in calls),
                   "final_reply_still_a_card": sum(r.get("kind") == "clarify" for r in asked),
                   "without_an_answer": len(failed)},
        "without_an_answer": failed,
        "bot_calls": calls,
        "questions": [{"id": r["id"], **{k: v for k, v in r.items() if k not in ONLY_IN_RUN}} for r in asked],
        "conversations": [{"id": r["id"], **{k: v for k, v in r.items() if k not in ONLY_IN_RUN}} for r in played],
    }
    out = Path(out) if out else run_dir / "bot_answers.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{out}: {len(asked)} questions, {len(played)} conversations ({data['counts']['conversation_turns']} turns), "
          f"{len(calls)} calls to the bot; {len(failed)} without an answer" + (f" ({', '.join(failed[:20])})" if failed else ""))
    return out


def saathi_api():
    if config.BOT_ADAPTER != "saathi":
        return f"adapter {config.BOT_ADAPTER}"
    import saathi
    return saathi.SAATHI_API


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("take").add_argument("run")
    x = sub.add_parser("export")
    x.add_argument("run")
    x.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "status":
        status()
    elif a.cmd == "take":
        take(a.run)
    else:
        export(a.run, a.out)


if __name__ == "__main__":
    main()
