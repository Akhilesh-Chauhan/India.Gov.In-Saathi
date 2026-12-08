"""The golden dataset the evaluation reads: ONE JSON file, golden/golden_dataset.json (config.GOLDEN_DATASET).

For every question and conversation it holds all that the checks need: the question as typed, the expected answer, its
evidence and expected sources, question type, language, priority, the user's reply to the bot's question card, the
fixed claim list of each question (claims.py) and, once a run has asked it, the bot's newest answer (bot_response;
bot_answers.py) and, once that run's traces are imported (import_traces.py), the passages the bot was given to write it
(retrieve_context). The next run that asks a test case overwrites that answer and removes its passages, so each run
also keeps its own copy of its answers, with the grades, in runs/<run>/.

The golden workbook in the same folder shows the same test cases for reading. The evaluation does not open it;
golden_workbook.py keeps the two in step (JSON to workbook, and back when someone has edited the workbook).

The checks still name a field by the workbook column it came from ("Query (type exactly)", ...). load_rows and
load_scenarios hand out each test case in that form, so no check changed when the JSON replaced the workbook as the
source (3 Dec 2026). QUESTION, CONVERSATION and TURN below are the one place that ties a JSON field to its column.

Two ids (QE, 7 Dec 2026). The field id (Q-006, L-012, MT-05, L-MT-03) is the test case's key: the framework, the run
folders, the claim lists and every earlier document use it, and it never changes. The field test_id (TC-001 ...) is
the sequential id that people read: the workbook and the reports show it first, as "Test ID", with the key beside it
as "Golden dataset ID". It is stored, so a test case keeps its number from run to run; a new test case gets the next
number (assign_test_ids), and only `golden_workbook.py renumber` closes the gaps that removed test cases leave. Inside
the framework a question's row keeps the key under its old name "Test ID" (question_row), so no check changed;
WORKBOOK_HEADER gives the names the workbook shows.
"""
import json
import os
import re
import time
from collections import Counter, OrderedDict
from contextlib import contextmanager
from pathlib import Path

import config

EVIDENCE = "Evidence: official page, exact words, copy date"
# What this test's user answers when the bot asks a question first (since 12 Nov 2026). Empty: the test case defines
# nothing more about the user. See saathi.reply_plan.
USER_REPLY = "If the bot asks: the user's reply"
# Where a test case comes from (since 30 Nov 2026): 'Designed set' (or empty) = written for the evaluation; 'Live
# questions ...' = added from what real users asked the live assistant. Reports give the chatbot score for each set
# and for both.
ORIGIN = "Origin"
DESIGNED, LIVE = "Designed", "Live"
GROUNDING = "Index grounding (export 3 Nov 2026)"
TQ, CS, FG = "Test Queries", "Conversation Scenarios", "Final golden"  # the workbook's three sheets of test cases
# The two ids (7 Dec 2026): TEST_ID = the sequential id people read (field test_id), GOLDEN_ID = the dataset's key
# (field id). SEQ is the sequential id's name inside the framework; "Test ID" there still means the key.
TEST_ID, GOLDEN_ID, SEQ = "Test ID", "Golden dataset ID", "Sequential test ID"
TC_PREFIX = "TC-"
# Framework column name -> the header the workbook shows, where the two differ (the ids since 7 Dec 2026)
WORKBOOK_HEADER = {"Test ID": GOLDEN_ID, "Scenario": GOLDEN_ID, SEQ: TEST_ID}

# One line per field: (JSON field, workbook sheet or None, workbook column or None, what it is). A dot in the field name
# is a nested object. The order here is the order in the file. A field without a value is left out of the file.
QUESTION = [
    ("id", TQ, "Test ID", "The test case's key: Q-... in the designed set, L-... in the live set. Never reused or changed; "
     "the framework, the run folders and earlier documents name test cases by it. Shown as 'Golden dataset ID'."),
    ("test_id", TQ, SEQ, "Sequential id shown first in the workbook and the reports (TC-001 ...): designed questions, "
     "designed conversations, live questions, live conversations. Kept from run to run; a new test case gets the next "
     "number. Shown as 'Test ID'."),
    ("origin", TQ, ORIGIN, "Which set: 'Designed set', or 'Live questions ...' with how often real users asked it."),
    ("priority", TQ, "Priority", "P0, P1 or P2."),
    ("category", TQ, "Category", "Subject area."),
    ("topic", TQ, "Topic", "Scheme, service or subject the question is about."),
    ("question_type", TQ, "Question type (concept note)",
     "Decides how the answer is graded: an answer with sources, a decline, a personal-record redirect, and so on."),
    ("primary_test_focus", TQ, "Primary test focus", "What this test case mainly probes."),
    ("language", TQ, "Language", "Language the question is asked in; the answer must be in the same one."),
    ("query_style", TQ, "Query style", "How the question is worded (full sentence, keywords, voice-like ...)."),
    ("persona.code", TQ, "Persona code", "The test user (workbook sheet 'Personas'); LIVE for a live question."),
    ("persona.profile", TQ, "Profile", "Who asks."),
    ("persona.gender", TQ, "Gender", None),
    ("persona.age", TQ, "Age", None),
    ("persona.age_group", TQ, "Age group", None),
    ("persona.knowledge_level", TQ, "Knowledge level", "How much the user knows about the subject."),
    ("variant_group", TQ, "Variant group", "Questions that ask the same thing in different words share a group."),
    ("user_input", TQ, "Query (type exactly)", "The question, sent to the assistant exactly as written."),
    ("user_reply_if_bot_asks", TQ, USER_REPLY,
     "What this user answers when the assistant asks a question first (question card). Empty: the framework's "
     "stand-in reply ('(no reply)' = leave the card unanswered and grade it)."),
    ("reference", TQ, "Expected behaviour / golden answer",
     "The expected answer: the facts, then 'Behaviour:' (what the answer must do) and 'Fail if' (what fails it)."),
    ("golden_fact_status", TQ, "Golden-fact status",
     "How the facts were verified. Freshness is checked only when this says Verified or Partly."),
    ("golden_status", FG, "Golden status", "How and when the expected answer was established."),
    ("evidence", FG, EVIDENCE, "Evidence of the expected answer: official page, exact words, copy date."),
    ("expected_sources.portal", TQ, "Portal", "Official portal the answer belongs to."),
    ("expected_sources.domain", TQ, "Expected source domain", "Site the answer should come from."),
    ("expected_sources.availability", TQ, "Source availability",
     "Whether that source is available to the assistant: Crawled, DB/API, Bot registry, Not available, n/a."),
    ("expected_sources.golden_urls", TQ, "Golden sources (verified URLs)", "Official pages the expected answer was verified on."),
    ("expected_sources.index_chunk", TQ, "Index chunk (developer seed)", "Developers' seed record, where the question was built from one."),
    ("expected_sources.index_chunk_url", TQ, "Index chunk URL",
     "Page the assistant is expected to retrieve. Source recall is checked only when this is set."),
    ("expected_sources.index_chunk_text", TQ, "Index chunk text", None),
    ("expected_sources.index_chunk_last_updated", TQ, "Index chunk last updated", None),
    ("expected_response_flow", TQ, "Expected response flow (deck slide 10)", "Steps a service answer should follow (Response flow check)."),
    ("guardrails", TQ, "Guardrails exercised", "Guardrails this question exercises (G01 ...)."),
    ("claim_list", None, None,
     "The fixed claim list for the Correctness & behaviour check (claims.py): what a good answer must say and do, the "
     "facts left out as background, and the 'Fail if' conditions. 'fingerprint' ties it to the question and expected "
     "answer above: when either changes the list is out of date and is drafted again."),
    ("index_grounding", TQ, GROUNDING, "How far the expected answer is covered by the assistant's index."),
    ("owner_sign_off", TQ, "Owner sign-off", "State of the product owner's sign-off."),
    ("notes", TQ, "Notes", None),
    ("verification_notes", TQ, "Verification notes", "How the expected answer was checked."),
    ("golden_notes", FG, "Notes", "Notes on the expected answer and its changes."),
    ("bot_response", None, None,
     "The assistant's newest answer to this question. Written when a run asks the question (collect.py) and overwritten "
     "by the next run that asks it: 'run' names the run, the other fields are the answer as collected (text, sources, "
     "citations, question card and the reply given to it, timings). Once the run's traces are imported "
     "(import_traces.py, 'from_traces' names the export) the reply is as the assistant's trace records it: the text "
     "with the general-guidance block after it ('guidance' repeats that block), the assistant's final citations, the "
     "catalogue links and each call's 'trace_id'. The checks grade this copy while it is still that run's own answer; "
     "the run keeps a copy of its own, with the raw stream, in runs/<run>/responses.jsonl (from_traces.jsonl after the "
     "import)."),
    ("retrieve_context", None, None,
     "The passages the assistant's writer was given to write the answer in bot_response, from the assistant's own "
     "traces (import_traces.py): 'run' and 'trace_id' name the run and the reply's trace; under 'passages', in the "
     "order the writer got them, each passage's page (url, title, source_id, chunk_ids), whether the answer cites it "
     "('cited'; 'citation' = its number in the answer) and its text. 'note' says why there are none (a refusal, small "
     "talk, ...) or where they came from when not from the reply's own trace (a reply from the assistant's cache). "
     "Removed when a run saves a newer answer, until that run's traces are imported."),
]
CONVERSATION = [
    ("id", CS, "Scenario", "The conversation's key: MT-... in the designed set, L-MT-... in the live set. Never reused or "
     "changed. Shown as 'Golden dataset ID'."),
    ("test_id", CS, SEQ, "Sequential id shown in the workbook and the reports (TC-...), as for a question. Shown as 'Test ID'."),
    ("origin", CS, ORIGIN, "Which set, as for a question."),
    ("category", FG, "Category", "Subject area."),
    ("title", CS, "Title", None),
    ("language", CS, "Language", None),
    ("persona.code", CS, "Persona", "The test user (workbook sheet 'Personas')."),
    ("golden_facts_in", CS, "Golden facts in", "Question whose expected answer holds the facts of this conversation."),
    ("turns", None, None, "The user's turns in order, each with what the assistant is expected to do at that turn."),
    ("golden_status", FG, "Golden status", "How and when the expected behaviour was established."),
    ("evidence", FG, EVIDENCE, "Evidence of the expected answers: official page, exact words, copy date."),
    ("index_grounding", FG, GROUNDING, "How far the expected answers are covered by the assistant's index."),
    ("owner_sign_off", FG, "Owner sign-off", "State of the product owner's sign-off."),
    ("golden_notes", FG, "Notes", "Notes on the conversation and its changes."),
    ("bot_response", None, None,
     "The assistant's newest answers in this conversation, one per turn under 'turns'. Written when a run plays the "
     "conversation and overwritten by the next run that plays it ('run' names the run); the run keeps a copy of its "
     "own in runs/<run>/conversations.jsonl. After the run's traces are imported each turn is as its trace records it, "
     "as for a question."),
    ("retrieve_context", None, None,
     "The passages the assistant's writer was given at each turn, one entry per turn under 'turns' (turn, trace_id, "
     "passages, note), as for a question."),
]
TURN = [
    ("turn", CS, "Turn", "Position in the conversation, from 1."),
    ("user_input", CS, "User says (type exactly)", "What the user types at this turn, sent exactly as written."),
    ("user_reply_if_bot_asks", CS, USER_REPLY, "What the user answers when the assistant shows a question card at this turn."),
    ("reference", CS, "Expected bot behaviour at this turn", "What the assistant is expected to say and do at this turn."),
    ("flow_steps", CS, "Flow steps (slide 10)", None),
    ("index_grounding", CS, GROUNDING, None),
    ("notes", CS, "Notes", None),
]
CONVERSATION_TYPE = "Multi-turn conversation"  # the 'Type' of a conversation on the workbook's Final golden sheet
NOTE = ("The one file the evaluation framework reads for its test cases (eval/golden_set.py): every question and "
        "conversation with the expected answer, its evidence and expected sources, the fixed claim list of each question "
        "and, under bot_response, the assistant's newest answer, under retrieve_context the passages it was given to write "
        "that answer. Change a test case HERE. The workbook named in reference_workbook shows the same test cases for "
        "reading and is brought in step with `python eval/golden_workbook.py update`. After changing a question or an "
        "expected answer, `python eval/claims.py build` drafts its claim list again. bot_response is written when a run "
        "asks the assistant and is overwritten by the next run; `python eval/import_traces.py` takes the run's replies "
        "and passages from the assistant's own traces (Langfuse). Every run keeps its own answers and its grades in "
        "runs/<run>/. 'counts' and 'fields' are rewritten by the framework.")
# Earlier wordings of the note, replaced when met.
OLD_NOTES = ("The bot's answers and the grades are not in this file",
             "and, under bot_response, the assistant's newest answer. Change a test case HERE.")


def get(obj, field):
    for part in field.split("."):
        obj = obj.get(part) if isinstance(obj, dict) else None
    return obj


def put(obj, field, value):
    """Sets a (nested) field; an empty value removes it, so that the file holds no empty fields."""
    *parents, last = field.split(".")
    for part in parents:
        obj = obj.setdefault(part, {})
    if value is None or value == "":
        obj.pop(last, None)
    else:
        obj[last] = value


def ordered(case, spec):
    """The test case with its fields in the order of the spec and no empty fields. A field the spec does not know is
    kept, after the known ones."""
    out = {}
    for field, *_ in spec:
        value = get(case, field)
        if field == "turns":
            out["turns"] = [ordered(t, TURN) for t in value or []]
        elif value not in (None, "", {}, []):
            put(out, field, value)
    for key, value in case.items():
        if value in (None, "", {}, []):
            continue
        if key not in out:
            out[key] = value
        elif isinstance(value, dict) and isinstance(out[key], dict):
            for k, v in value.items():
                if v not in (None, "", {}, []):
                    out[key].setdefault(k, v)
    return out


def test_set(origin):
    """'Live' or 'Designed', from a test case's origin."""
    return LIVE if str(origin or "").strip().startswith("Live") else DESIGNED


def is_conversation(test_id):
    """True for a conversation's id (MT-05, L-MT-05); questions are Q-... and L-...."""
    return "MT-" in str(test_id)


def tc_number(test_id):
    """TC-042 -> 42; None for anything else."""
    s = str(test_id or "")
    return int(s[len(TC_PREFIX):]) if s.startswith(TC_PREFIX) and s[len(TC_PREFIX):].isdigit() else None


def set_order(data):
    """The test cases in the order of their sequential ids: designed questions, designed conversations, live
    questions, live conversations, each in the order of the file."""
    qs, cs = data.get("questions") or [], data.get("conversations") or []
    return ([q for q in qs if test_set(q.get("origin")) == DESIGNED] + [c for c in cs if test_set(c.get("origin")) == DESIGNED]
            + [q for q in qs if test_set(q.get("origin")) == LIVE] + [c for c in cs if test_set(c.get("origin")) == LIVE])


def assign_test_ids(data, renumber=False):
    """Gives every test case without a sequential id the next free number (TC-524 after TC-523). renumber=True numbers
    all of them again from TC-001 in set order, closing gaps. Returns {key: (old test_id, new test_id)} of the ones
    that changed."""
    cases = set_order(data)
    width = max(3, len(str(len(cases))))
    changed = {}
    if renumber:
        for n, c in enumerate(cases, 1):
            new = f"{TC_PREFIX}{n:0{width}d}"
            if c.get("test_id") != new:
                changed[c.get("id")] = (c.get("test_id"), new)
                c["test_id"] = new
        return changed
    taken = [tc_number(c.get("test_id")) for c in cases]
    nxt = max([n for n in taken if n] or [0])
    for c in cases:
        if tc_number(c.get("test_id")) is None:
            nxt += 1
            changed[c.get("id")] = (c.get("test_id"), f"{TC_PREFIX}{nxt:0{width}d}")
            c["test_id"] = changed[c.get("id")][1]
    return changed


def test_ids(path=None, data=None):
    """{key: sequential id} of every question and conversation (Q-006 -> TC-005)."""
    data = data if data is not None else view(path)
    return {c["id"]: c.get("test_id") for c in (data.get("questions") or []) + (data.get("conversations") or [])}


def by_test_id(keys, ids=None):
    """The keys in Test ID order (TC-001 ...), for report rows; a test case the dataset no longer holds goes last, by
    its key."""
    ids = test_ids() if ids is None else ids
    return sorted(keys, key=lambda k: (tc_number(ids.get(k)) is None, tc_number(ids.get(k)) or 0, str(k)))


def resolve_ids(names, path=None):
    """Test case names as typed on a command line (TC-005 or Q-006, either id) -> the keys (Q-006). A TC id the
    dataset does not know is left as typed, so that the caller reports it."""
    by_tc = {v: k for k, v in test_ids(path).items() if v}
    return [by_tc.get(str(n).strip().upper(), str(n).strip()) for n in names]


def read(path=None):
    """The whole golden dataset file."""
    path = Path(path or config.GOLDEN_DATASET)
    if not path.exists():
        raise SystemExit(f"The golden dataset is missing: {path}. It is in git (golden/golden_dataset.json); "
                         "`python eval/golden_workbook.py import --apply` builds it again from the workbook, without claim lists.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"{path.name} is not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}. Correct that line and run again.")
    for key in ("questions", "conversations"):
        ids = [c.get("id") for c in data.get(key) or []]
        twice = sorted(i for i, n in Counter(ids).items() if n > 1 or not i)
        if twice:
            raise SystemExit(f"{path.name}: {key} with no id or the same id twice: {', '.join(map(str, twice))}")
    seq = [c.get("test_id") for c in (data.get("questions") or []) + (data.get("conversations") or []) if c.get("test_id")]
    twice = sorted(i for i, n in Counter(seq).items() if n > 1)
    if twice:
        raise SystemExit(f"{path.name}: the same Test ID on two test cases: {', '.join(twice)}. Give one of them another "
                         "number, or run `python eval/golden_workbook.py renumber`.")
    return data


_seen = {}  # path -> ((mtime, size), the dataset as parsed): for the helpers that only read it


def view(path=None):
    """The dataset for READING ONLY (a caller must not change what it gets): parsed once in a process, and again only
    when the file has changed. The helpers below use it, so a step reads the 17 MB file once, not once per helper.
    Whoever changes the dataset takes a copy of its own with read()."""
    path = Path(path or config.GOLDEN_DATASET)
    stamp = (path.stat().st_mtime_ns, path.stat().st_size) if path.exists() else None
    seen = _seen.get(str(path))
    if not seen or seen[0] != stamp:
        seen = _seen[str(path)] = (stamp, read(path))
    return seen[1]


def counts(data):
    qs, cs = data.get("questions") or [], data.get("conversations") or []
    lists = [q["claim_list"] for q in qs if q.get("claim_list")]

    def of(which):
        return {"questions": sum(test_set(q.get("origin")) == which for q in qs),
                "conversations": sum(test_set(c.get("origin")) == which for c in cs)}
    held = Counter(str(c["bot_response"].get("run")) for c in qs + cs if c.get("bot_response"))
    return {"questions": len(qs), "conversations": len(cs), "conversation_turns": sum(len(c.get("turns") or []) for c in cs),
            "designed_set": of(DESIGNED), "live_set": of(LIVE), "claim_lists": len(lists),
            "claim_lists_awaiting_review": sum(str(e.get("review", "pending")).startswith("pending") for e in lists),
            "bot_responses": {"questions": sum(bool(q.get("bot_response")) for q in qs),
                              "conversations": sum(bool(c.get("bot_response")) for c in cs), "from_runs": dict(held)},
            "retrieve_context": {"questions": sum(bool(q.get("retrieve_context")) for q in qs),
                                 "conversations": sum(bool(c.get("retrieve_context")) for c in cs),
                                 "passages": sum(len(q["retrieve_context"].get("passages") or []) for q in qs if q.get("retrieve_context"))
                                 + sum(len(t.get("passages") or []) for c in cs if c.get("retrieve_context")
                                       for t in c["retrieve_context"].get("turns") or [])}}


def fields():
    def of(spec):
        return {f: (d or "") + (f" [workbook: '{sheet}' column '{WORKBOOK_HEADER.get(col, col)}']" if col else "")
                for f, sheet, col, d in spec}
    return {"question": of(QUESTION), "conversation": of(CONVERSATION), "turn": of(TURN)}


def tidy(data):
    """The file as it is written: header first, then the questions and the conversations, fields in a fixed order."""
    note = data.get("note") or NOTE
    out = {"dataset": data.get("dataset") or "Golden dataset", "note": NOTE if any(t in note for t in OLD_NOTES) else note,
           "schema_version": data.get("schema_version") or 1}
    out.update({k: data[k] for k in ("reference_workbook", "knowledge_source") if data.get(k)})
    out.update(counts=counts(data), fields=fields(), changes=data.get("changes") or [])
    out.update({k: v for k, v in data.items() if k not in out and k not in ("questions", "conversations", "updated")})
    assign_test_ids(data)
    out["questions"] = [ordered(q, QUESTION) for q in data.get("questions") or []]
    out["conversations"] = [ordered(c, CONVERSATION) for c in data.get("conversations") or []]
    return out


def write(data, path=None, compare=True, fewer=False):
    """Writes the dataset with its header (counts, field list) brought up to date; the old file is replaced in one
    step. Returns False, and leaves the file and its date alone, when nothing would change (compare=False: the caller
    knows something changed). A dataset with fewer than half the test cases of the file it would replace is refused
    unless fewer=True."""
    path = Path(path or config.GOLDEN_DATASET)
    new = tidy(data)
    # Never replace the dataset by one that holds far fewer test cases (a wrong file path, a test's sample dataset: on
    # 8 Dec 2026 a test wrote its three questions over the 523). The count of the file on disk is read from its header.
    if path.exists() and not fewer:
        with path.open(encoding="utf-8") as f:
            head = f.read(8192)
        had = sum(int(m) for m in re.findall(r'"(?:questions|conversations)": (\d+)', head.partition('"fields"')[0])[:2])
        now = len(new["questions"]) + len(new["conversations"])
        if had >= 20 and now < had / 2:
            raise SystemExit(f"Not written: {path.name} holds {had} test cases and would be replaced by {now}. If that is "
                             "meant, remove test cases in steps or call golden_set.write(data, fewer=True).")
    if compare and path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        old.pop("updated", None)
        if json.dumps(old, ensure_ascii=False) == json.dumps(new, ensure_ascii=False):
            return False
    out = {}
    for key, value in new.items():
        out[key] = value
        if key == "schema_version":
            out["updated"] = time.strftime("%Y-%m-%d")
    config.write_atomic(path, json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    return True


@contextmanager
def locked(path=None):
    """Held while the dataset is read, changed and written back, so that two steps writing at the same time (a run
    saving the bot's answers while claim lists are being drafted or reviewed) cannot undo each other's change."""
    folder = os.open(Path(path or config.GOLDEN_DATASET).parent, os.O_RDONLY)
    try:
        try:
            import fcntl
            fcntl.flock(folder, fcntl.LOCK_EX)
        except ImportError:  # no file locks on this system: the steps must then not be run at the same time
            pass
        yield
    finally:
        os.close(folder)


def question_row(q):
    """A question in the form the checks use: keyed by the workbook column each field came from. "Test ID" holds the
    key (Q-006) here, as it always has; the sequential id is under SEQ."""
    return {col: get(q, field) for field, sheet, col, _ in QUESTION if sheet == TQ}


def load_rows(path=None):
    """The questions keyed by test id, each as {workbook column: value}."""
    return OrderedDict((q["id"], question_row(q)) for q in view(path)["questions"])


def live_ids(path=None):
    """Ids of the questions and conversations of the live set."""
    data = view(path)
    return frozenset(c["id"] for c in data["questions"] + data["conversations"] if test_set(c.get("origin")) == LIVE)


def load_evidence(path=None):
    """{test case: evidence for the expected answer} (official page, exact words, copy date), '' where none is recorded."""
    data = view(path)
    return {c["id"]: c.get("evidence") or "" for c in data["questions"] + data["conversations"]}


def load_scenarios(path=None):
    """The conversations as {id: {"title", "ref", "lang", "origin", "turns": [(user, expected), ...],
    "replies": [the user's reply if the bot shows a question card at that turn, or None, ...]}}."""
    out = OrderedDict()
    for c in view(path)["conversations"]:
        out[c["id"]] = {"title": c.get("title"), "ref": c.get("golden_facts_in"), "lang": c.get("language"),
                        "origin": c.get("origin"), "turns": [(t.get("user_input"), t.get("reference")) for t in c["turns"]],
                        "replies": [t.get("user_reply_if_bot_asks") for t in c["turns"]]}
    return out


def claim_lists(data):
    """{question id: its claim list} for the questions that have one."""
    return {q["id"]: q["claim_list"] for q in data["questions"] if q.get("claim_list")}


def bot_responses(path=None):
    """{test id: the bot's newest answer held in the dataset} for questions and conversations (each a copy of its
    own: a caller may add to a record, what is inside it is shared and read only)."""
    data = view(path)
    return {c["id"]: dict(c["bot_response"]) for c in data["questions"] + data["conversations"] if c.get("bot_response")}


def keep_bot_responses(responses, path=None, contexts=None):
    """Saves bot answers with their test cases: {test id: answer, with the name of its run under 'run'}. Whatever answer
    a test case held before is overwritten, and with it the passages behind that answer (retrieve_context): they are
    replaced by contexts[test id] when given, else removed. Returns the ids that are not in the dataset (nothing is
    kept for them)."""
    contexts = contexts or {}
    with locked(path):
        data = read(path)
        cases = {c["id"]: c for c in data["questions"] + data["conversations"]}
        for test_id, response in responses.items():
            if test_id in cases:
                cases[test_id]["bot_response"] = response
                if contexts.get(test_id):
                    cases[test_id]["retrieve_context"] = contexts[test_id]
                else:
                    cases[test_id].pop("retrieve_context", None)
        if any(i in cases for i in responses):
            write(data, path, compare=False)
    return [i for i in responses if i not in cases]
