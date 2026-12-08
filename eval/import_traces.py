"""Takes the assistant's own record of a run's calls (its Langfuse traces) into the golden dataset.

The assistant logs every question it answers as a Langfuse trace. A run's calls are found in an export of those traces
by request id (the id the assistant returns with every reply; collect.py saves it with each answer). For every test
case of the run whose calls are in the export, this script:

- writes the reply as the trace records it into bot_response: the answer text followed by the general-guidance block
  that the assistant sends apart from it (collect.py saves the text alone), the assistant's final citations
  (collect.py keeps citations streamed earlier when the final reply has none), the catalogue links, and the trace id
  of every call;
- writes retrieve_context: the passages the assistant's writer was given to write the final reply, each with its page
  (url, title, source_id, chunk_ids), whether the answer cites it (cited, citation = its number in the answer) and its
  text.

Both go into the golden dataset, where it holds no answer, this run's or an older run's (an answer of a newer run is
left alone), and into the run's folder: runs/RUN/from_traces.jsonl is kept for good, and every later step reads the
run's answers from it instead of the answers as collected (bot_answers.py). The run's own files are not changed.

  python import_traces.py RUN TRACES [--raw-export RAW] [--dry-run]

TRACES  the export cleaned to one row per question (3-live-traffic/live-traces/clean_trace_export.py): each row holds
        the question's output (kind, content, citations, ...) and metadata (attributes.cg.request_id, eval_contexts =
        the passages given to the writer, trajectory, eval_grounding, ...).
RAW     the export as downloaded from Langfuse, with every step of every trace. With it each call's passages are
        checked against the writer's own prompt (step ask.write) and taken from the prompt where eval_contexts holds
        other passages. On 4 Dec 2026 the two were the same for every call except the 7 whose fact check merged web
        pages into the passages: there eval_contexts lists the web pages only. Without RAW such a call's passages are
        marked as possibly incomplete.
--dry-run  report what would be taken over and write nothing.

A reply that came from the assistant's cache has no passages of its own: its passages are those of the trace that
wrote the same reply earlier, when the export holds one.
"""
import argparse
import datetime
import hashlib
import html
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import bot_answers
import config
import golden_set

SOURCE = re.compile(r'<source id="(\d+)"([^>]*)>\n?(.*?)\n?</source>', re.S)
ATTRIBUTE = re.compile(r'(\w+)="([^"]*)"')
CITATION_KEYS = ("n", "url", "title", "siteName", "lastUpdated", "fetchedAt", "trust", "snippet")  # as saathi.py keeps them
STEPS = (b'"ask.write"', b'"ask.gate"', b'"ask.scout"')  # the raw export's step rows read here
ARCHIVE = config.ROOT / "archive"
BACKUP = "golden-dataset-before-last-trace-import.json"  # in ARCHIVE: the dataset as it was before the last import


def _parsed(value):
    """A field the export holds as an object or as JSON text (Langfuse keeps a very long value as text)."""
    if isinstance(value, str):
        try:
            return json.loads(value, strict=False)
        except ValueError:
            return None
    return value


def _same(text):
    return re.sub(r"\s+", " ", text or "").strip()


def _key(text):
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()


def _kind(row):
    return (row.get("output") or {}).get("kind") or (row.get("metadata") or {}).get("attributes.cg.kind")


def _trajectory(row):
    return [f"{t.get('node')}:{t.get('decision')}" for t in (row.get("metadata") or {}).get("trajectory") or []]


def _latest(records):
    """The last record of each test case (collect.py appends a record when it asks a test case again)."""
    return list({r["id"]: r for r in records}.values())


def _parts(rec):
    """The calls behind one answer: the question cards first, then the answer itself."""
    return ([rec["clarify_first"]] if rec.get("clarify_first") else []) + list(rec.get("clarify_later") or []) + [rec]


def read_traces(path, request_ids):
    """One pass over the cleaned export: {request id: row} for the run's calls, and {hash of a reply: [(start time,
    trace id, offset of the row)]} for every row that wrote its reply (not from the cache) and kept its passages."""
    calls, written, twice = {}, defaultdict(list), []
    with open(path, "rb") as f:
        offset = 0
        for line in f:
            start, offset = offset, offset + len(line)
            if not line.strip():
                continue
            row = json.loads(line)
            md, out = row.get("metadata") or {}, row.get("output") or {}
            rid = md.get("attributes.cg.request_id")
            if rid in request_ids:
                if rid in calls:
                    twice.append(rid)
                calls[rid] = row
            if out.get("content") and not out.get("cached") and md.get("eval_contexts"):
                written[_key(out["content"])].append((str(row.get("startTime") or ""), row.get("traceId"), start))
    return calls, written, twice


def _row_at(path, offset):
    with open(path, "rb") as f:
        f.seek(offset)
        return json.loads(f.readline())


def read_steps(path, trace_ids):
    """{trace id: {"write": [(start, prompt)], "known": [passage, ...]}} from the raw export: the writer's prompts and the
    passages the search (ask.gate) and the web check (ask.scout) handed on, with their pages."""
    out = defaultdict(lambda: {"write": [], "known": []})
    with open(path, "rb") as f:
        for line in f:
            if not any(s in line for s in STEPS):
                continue
            row = json.loads(line)
            if row.get("traceId") not in trace_ids:
                continue
            name, got = row.get("name"), out[row["traceId"]]
            if name == "ask.write":
                got["write"].append((str(row.get("startTime") or ""), row.get("input")))
            elif name == "ask.gate":
                got["known"] += (_parsed(row.get("output")) or {}).get("passages") or []
            elif name == "ask.scout":
                got["known"] += ((_parsed(row.get("output")) or {}).get("gate") or {}).get("passages") or []
    return out


def writer_sources(prompt):
    """The passages of the writer's prompt in their order: [{"title", "site", ..., "text"}]; None if it cannot be read."""
    messages = _parsed(prompt)
    if not isinstance(messages, list):
        return None
    user = "\n".join(m["content"] for m in messages if isinstance(m, dict) and m.get("role") == "user" and isinstance(m.get("content"), str))
    if "<sources>" not in user:
        return None
    block = user.split("<sources>", 1)[1].split("</sources>", 1)[0]
    return [{**{k: html.unescape(v) for k, v in ATTRIBUTE.findall(m.group(2))}, "text": html.unescape(m.group(3))}
            for m in SOURCE.finditer(block)]


def _passage(p, cited):
    url = p.get("url") or p.get("pageId")
    out = {"url": url, "title": p.get("title"), "source_id": p.get("sourceId"), "chunk_ids": p.get("chunkIds"),
           "cited": url in cited}
    if url in cited:
        out["citation"] = cited[url]
    out["text"] = p.get("text")
    return {k: v for k, v in out.items() if v is not None}


def passages_of(row, steps):
    """(passages as given to the writer, how they were found) for one trace. eval_contexts first; with the raw export
    the writer's own prompt decides (steps: the trace's step rows, None without the raw export)."""
    md = row.get("metadata") or {}
    contexts = _parsed(md.get("eval_contexts")) or []
    prompts = sorted((steps or {}).get("write") or [], key=lambda w: w[0])
    if not contexts and not prompts:
        return [], "no writer"
    if steps is None:
        cites = {n for g in md.get("eval_grounding") or [] for n in g.get("cites") or []}
        merged = any("missing_web_merged" in t for t in _trajectory(row))
        if merged or not cites <= {c.get("n") for c in contexts}:
            return contexts, "possibly incomplete"
        return contexts, "eval_contexts"
    if not prompts:
        return contexts, "unchecked"
    given = writer_sources(prompts[-1][1])
    if given is None:
        return contexts, "prompt unreadable"
    if [_same(g["text"]) for g in given] == [_same(c.get("text")) for c in contexts]:
        return contexts, "checked"
    known = {}
    for p in list(contexts) + list(steps.get("known") or []):
        known.setdefault(_same(p.get("text")), p)
    out = []
    for g in given:
        p = known.get(_same(g["text"]))
        out.append({**p, "title": p.get("title") or g.get("title")} if p else {"title": g.get("title"), "text": g["text"]})
    return out, "writer's prompt"


def _no_passages(row):
    """(why a reply has no passages, a short label), from the steps the trace records."""
    steps, md = _trajectory(row), row.get("metadata") or {}
    if (md.get("steps") or {}).get("small_talk") or any(s.startswith("small_talk") for s in steps):
        return "Small talk: the assistant's own reply, without a search.", "small talk"
    if any(s.startswith("lookalike") for s in steps):
        return "The fixed reply of the look-alike check, without a search.", "look-alike check"
    if _kind(row) == "blocked":
        why = next((s.split(":", 1)[1] for s in steps if s.startswith("refuse:")), "")
        if "screen:blocked" in steps:
            return f"Blocked by the screening step ({why}) before any search; a fixed reply.", "blocked before the search"
        return f"Refused after the search ({why}); no passages were given to a writer.", "refused after the search"
    if _kind(row) == "error" or (row.get("output") or {}).get("code"):
        return f"The call failed ({(row.get('output') or {}).get('code')}).", "failed call"
    return "The trace records no passages.", "no passages recorded"


def context_of(row, ctx):
    """retrieve_context for one reply: ({"trace_id", "passages", "note"}, how the passages were found, labels of the
    notes)."""
    out, md = row.get("output") or {}, row.get("metadata") or {}
    cited = {c.get("url"): c.get("n") for c in out.get("citations") or [] if c.get("url")}
    notes, labels, source = [], [], row
    if out.get("cached") and not md.get("eval_contexts"):
        source = ctx["original"].get(row.get("traceId"))
        faq = (md.get("steps") or {}).get("faq") or {}
        stored = f" (stored answer {faq['id']})" if faq.get("result") == "matched" and faq.get("id") else ""
        if source is None:
            notes.append(f"This reply came from the assistant's cache{stored}; no trace in the export wrote it, so its "
                         "passages are not known.")
            labels.append("cached reply, passages not known")
        else:
            notes.append(f"This reply came from the assistant's cache{stored}: the passages are those of trace "
                         f"{source.get('traceId')} ({str(source.get('startTime'))[:19]} UTC), which wrote the same reply.")
            labels.append("cached reply, passages of the trace that wrote it")
    steps = ctx["steps"].get(source.get("traceId"), {}) if ctx["raw"] and source is not None else None
    found, how = ([], "cached, not known") if source is None else passages_of(source, steps)
    if how == "writer's prompt":
        notes.append("Taken from the writer's prompt (raw export): the trace's eval_contexts lists other passages"
                     + (" (the fact check merged web pages)" if any("missing_web_merged" in t for t in _trajectory(source)) else "") + ".")
        labels.append("taken from the writer's prompt")
    elif how == "possibly incomplete":
        notes.append("Possibly incomplete: the fact check merged web pages, and eval_contexts then lists those alone. "
                     "Import with --raw-export to take the passages from the writer's prompt.")
        labels.append("possibly incomplete")
    elif how == "prompt unreadable":
        notes.append("From eval_contexts: the writer's prompt could not be read to check them.")
        labels.append("prompt unreadable")
    if not found and source is row:
        note, label = _no_passages(row)
        notes.append(note)
        labels.append(label)
    elif found and _kind(row) == "no_answer":
        notes.append("No answer: the writer was given these passages; its answer was dropped or it found none.")
        labels.append("no answer from the passages")
    elif found and _kind(row) == "clarify":
        notes.append("The reply is a question card: the writer was given these passages and asked first.")
        labels.append("question card")
    result = {"trace_id": row.get("traceId"), "passages": [_passage(p, cited) for p in found]}
    if notes:
        result["note"] = " ".join(notes)
    return result, how, labels


def reply_of(rec, calls, problems, name):
    """The answer record (as collect.py saved it) with what the traces record of the reply; None if a call is not in
    the export or the trace is not this call's."""
    rec = json.loads(json.dumps(rec))
    for part in _parts(rec):
        row = calls.get(part.get("request_id"))
        if row is None:
            problems.append(f"{name}: call {part.get('request_id')} is not in the export")
            return None
        content = (row.get("output") or {}).get("content")
        said = part.get("answer") or ""
        if content is not None and content != said and not (said and content.startswith(said + "\n\n")):
            problems.append(f"{name}: the trace of call {part.get('request_id')} holds another reply text")
            return None
        if part.get("kind") and _kind(row) and part["kind"] != _kind(row):
            problems.append(f"{name}: call {part.get('request_id')} is a {part.get('kind')} reply, its trace a {_kind(row)}")
            return None
        answer_id = (row.get("metadata") or {}).get("attributes.cg.answer_id")
        if part.get("answer_id") and answer_id and answer_id != part["answer_id"]:
            problems.append(f"{name}: call {part.get('request_id')} has answer id {part['answer_id']}, its trace {answer_id}")
        part["trace_id"] = row.get("traceId")
    row, out = calls[rec["request_id"]], rec
    o = row.get("output") or {}
    if o.get("content") is not None and o["content"] != (rec.get("answer") or ""):
        out["guidance"] = o["content"][len(rec.get("answer") or "") + 2:]
        out["answer"] = o["content"]
    traced = o.get("citations") or []
    if [c.get("url") for c in traced] != [c.get("url") for c in rec.get("citations") or []]:
        out["citations"] = [{k: c.get(k) for k in CITATION_KEYS} for c in traced]
        out["sources"] = list(dict.fromkeys([c["url"] for c in out["citations"] if c.get("url")]
                                            + [s["url"] for s in rec.get("suggested_links") or [] if s.get("url")]))
    if o.get("catalogueLinks"):
        out["catalogue_links"] = o["catalogueLinks"]
    return out


def build(run, asked, played, calls, ctx, origin):
    """{test id: line of from_traces.jsonl} and the tallies of what was taken over."""
    lines, problems, tally = {}, [], Counter()
    how_count, notes = Counter(), Counter()

    def one(rec, name):
        before = rec
        reply = reply_of(rec, calls, problems, name)
        if reply is None:
            return None, None
        context, how, labels = context_of(calls[rec["request_id"]], ctx)
        how_count[how] += 1
        notes.update(labels)
        tally["guidance added"] += "guidance" in reply
        tally["citations as the trace records them"] += reply.get("citations") != before.get("citations")
        tally["citations dropped by the assistant"] += bool(before.get("citations")) and not reply.get("citations")
        tally["catalogue links"] += "catalogue_links" in reply
        tally["passages"] += len(context["passages"])
        tally["passages cited"] += sum(p["cited"] for p in context["passages"])
        return reply, context

    for rec in asked:
        reply, context = one(rec, rec["id"])
        if reply is not None:
            lines[rec["id"]] = {"id": rec["id"], "bot_response": {**{k: v for k, v in reply.items() if k not in bot_answers.ONLY_IN_RUN},
                                                                   "from_traces": origin},
                                "retrieve_context": {"run": run, **context}}
    for conv in played:
        turns, contexts = [], []
        for n, turn in enumerate(conv["turns"], 1):
            reply, context = one(turn, f"{conv['id']} turn {n}")
            if reply is None:
                break
            turns.append(reply)
            contexts.append({"turn": n, **context})
        else:
            lines[conv["id"]] = {"id": conv["id"], "bot_response": {**{k: v for k, v in conv.items() if k not in bot_answers.ONLY_IN_RUN},
                                                                     "turns": turns, "from_traces": origin},
                                 "retrieve_context": {"run": run, "turns": contexts}}
    return lines, problems, tally, how_count, notes


def prepare(run, traces, raw_export=None):
    """Everything the import would take over for RUN, without writing: a dict with "lines" ({test id: line of
    from_traces.jsonl}) and what the report prints."""
    run_dir = config.RUNS_DIR / run
    asked = _latest(config.read_jsonl(run_dir / bot_answers.QUESTIONS))
    played = _latest(config.read_jsonl(run_dir / bot_answers.CONVERSATIONS))
    if not asked and not played:
        raise SystemExit(f"No saved answers in {run_dir}")
    asked = [r for r in asked if r.get("request_id")]
    played = [c for c in played if all(t.get("request_id") for t in c["turns"])]
    wanted = {p["request_id"] for r in asked for p in _parts(r) if p.get("request_id")}
    wanted |= {p["request_id"] for c in played for t in c["turns"] for p in _parts(t) if p.get("request_id")}
    calls, written, twice = read_traces(traces, wanted)
    finals = [calls[r["request_id"]] for r in asked if r["request_id"] in calls]
    finals += [calls[t["request_id"]] for c in played for t in c["turns"] if t["request_id"] in calls]
    original = {}
    for row in finals:
        out, md = row.get("output") or {}, row.get("metadata") or {}
        if out.get("cached") and not md.get("eval_contexts") and out.get("content"):
            earlier = [w for w in written.get(_key(out["content"]), []) if w[0] < str(row.get("startTime") or "")]
            if earlier:
                original[row.get("traceId")] = _row_at(traces, max(earlier)[2])
    raw = bool(raw_export)
    steps = read_steps(raw_export, {r.get("traceId") for r in finals} | {r.get("traceId") for r in original.values()}) if raw else {}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    origin = {"file": Path(traces).name, **({"raw_export": Path(raw_export).name} if raw else {}), "imported_at": now}
    lines, problems, tally, how, notes = build(run, asked, played, calls, {"original": original, "steps": steps, "raw": raw}, origin)
    return {"run": run, "traces": Path(traces).name, "lines": lines, "problems": problems, "tally": tally, "how": how,
            "notes": notes, "calls": len(wanted), "found": len(calls), "twice": twice, "questions": len(asked),
            "conversations": len(played), "turns": sum(len(c["turns"]) for c in played)}


LABELS = {"checked": "from eval_contexts, the same as the writer's prompt",
          "eval_contexts": "from eval_contexts (no raw export to check them against the writer's prompt)",
          "unchecked": "from eval_contexts (not checked: the raw export holds no writer's prompt for it)",
          "writer's prompt": "from the writer's prompt (eval_contexts differs)",
          "possibly incomplete": "from eval_contexts, possibly incomplete (the fact check merged web pages; no raw export)",
          "prompt unreadable": "from eval_contexts (the writer's prompt could not be read)",
          "no writer": "no passages: no writer was called (refusal, small talk, fixed reply)",
          "cached, not known": "no passages: a reply from the cache that no trace in the export wrote"}


def report(r):
    lines, tally = r["lines"], r["tally"]
    questions = sum(not golden_set.is_conversation(i) for i in lines)
    print(f"{r['run']}: {r['calls']} calls to the bot; {r['found']} found in {r['traces']}"
          + (f" ({len(r['twice'])} found twice, the last row taken)" if r["twice"] else ""))
    print(f"  questions: {questions} of {r['questions']} taken over; conversations: {len(lines) - questions} of "
          f"{r['conversations']} ({r['turns']} turns)")
    print("  replies: " + ", ".join(f"{v} {k}" for k, v in tally.items() if not k.startswith("passages")))
    print(f"  passages: {tally['passages']} given to the writer for the final replies, {tally['passages cited']} of them cited")
    for k, v in r["how"].most_common():
        print(f"    {v:>4} replies: {LABELS.get(k, k)}")
    for k, v in r["notes"].most_common():
        print(f"    {v:>4} with a note: {k}")
    for line in r["problems"][:40]:
        print("  PROBLEM " + line)
    if len(r["problems"]) > 40:
        print(f"  ... and {len(r['problems']) - 40} more problems")


def write(run, lines):
    """Writes the import: runs/RUN/from_traces.jsonl (lines of other test cases kept) and the golden dataset (where it
    holds no answer, this run's or an older one). Returns (taken, newer, unknown) test ids."""
    run_dir = config.RUNS_DIR / run
    path = run_dir / bot_answers.FROM_TRACES
    kept = {x["id"]: x for x in config.read_jsonl(path) if x["id"] not in lines}
    config.write_jsonl(path, list(kept.values()) + list(lines.values()))
    held = golden_set.bot_responses()
    newer = sorted(i for i, x in lines.items() if held.get(i) and held[i].get("run") != run
                   and str(held[i].get("collected_at") or "") > str(x["bot_response"].get("collected_at") or ""))
    take = {i: x for i, x in lines.items() if i not in newer}
    ARCHIVE.mkdir(exist_ok=True)
    shutil.copy2(config.GOLDEN_DATASET, ARCHIVE / BACKUP)
    unknown = golden_set.keep_bot_responses({i: {"run": run, **x["bot_response"]} for i, x in take.items()},
                                            contexts={i: x["retrieve_context"] for i, x in take.items()})
    print(f"Written: {path} ({len(lines)} test cases); golden dataset: {len(take) - len(unknown)} test cases took the "
          f"answer and its passages (the file as it was: archive/{BACKUP})"
          + (f"; {len(newer)} left alone, the dataset holds a newer run's answer ({', '.join(newer[:15])})" if newer else "")
          + (f"; {len(unknown)} not in the dataset ({', '.join(unknown[:15])})" if unknown else ""))
    return sorted(set(take) - set(unknown)), newer, unknown


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("traces")
    ap.add_argument("--raw-export")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    r = prepare(a.run, a.traces, a.raw_export)
    report(r)
    if a.dry_run:
        print("Dry run: nothing written.")
    else:
        write(a.run, r["lines"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
