"""Fixed claim lists for the Correctness & behaviour check: what a good answer to each golden question must say and do.

Until 11 Nov 2026 the judge listed the claims itself while grading. Golden answers often state more than the question
asks for, the judge counted most of it, and it listed a different number of claims from one run to the next. Now the
list is written once per test case, reviewed by a person, and the judge only marks each claim met / missing / wrong.

Each list lives with its question in the golden dataset (golden/golden_dataset.json, field `claim_list`; until 3 Dec
2026 in a file of its own, <workbook name>.claims.json). It keeps a fingerprint of its question and golden answer, so
a list is ignored, and drafted again, when either changes. A test case without a current list is graded the earlier
way (the judge lists the claims).

  python claims.py build [--ids Q-010,Q-032] [--run RUN] [--redo]
                                                        draft the lists that are missing or out of date (judge calls);
                                                        --run: only for the test cases answered in that run
  python claims.py status                               how many lists exist, are out of date, are reviewed
  python claims.py export [--out FILE.xlsx] [--pending] [--ids ...]
                                                        review workbook: one row per claim, left-out fact and 'Fail if'
  python claims.py import FILE.xlsx [--approve] [--by NAME]
                                                        apply the reviewer's decisions; --approve marks the rest approved
  python claims.py stale --run RUN [--ids-only]         test cases of a run graded with no list or one changed since
"""
import argparse
import hashlib
import json
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Literal

from pydantic import BaseModel

import config
import golden_set
from golden_set import load_rows, resolve_ids

GOLDEN = "Expected behaviour / golden answer"
QUERY = "Query (type exactly)"
QTYPE = "Question type (concept note)"
NEXT_STEP = "Ends with an official link or next step"
UNSURE = "Says what it searched and gives the closest official page or helpline"
UNSURE_WHEN = "the bot says it could not find the answer or is unsure"
LANGUAGE = {"Hindi (Devanagari)": "Hindi", "Hinglish (romanised Hindi)": "Hindi or Hinglish"}


class DraftClaim(BaseModel):
    kind: Literal["fact", "behaviour"]
    claim: str
    basis: Literal["asked", "required by the golden"]
    when: str  # empty, or the case in which a conditional requirement applies ("the answer mentions the old figure")


class DraftFailIf(BaseModel):
    text: str
    type: Literal["wrong", "omission"]
    claim: int  # an omission: position (1 = first) in `claims` of the claim that must not be left out; otherwise 0


class ClaimDraft(BaseModel):
    claims: List[DraftClaim]
    left_out: List[str]
    fail_if: List[DraftFailIf]
    next_step: Literal["required", "already a claim", "not applicable"]
    note: str


PROMPT = """You prepare the FIXED CLAIM LIST for one test question of a Government of India citizen-information chatbot.
Every later answer of the bot to this question is graded against this list: a grader marks each claim met, missing or
wrong, and the score is the share of claims met. So the list must hold exactly what a good answer to THIS question has
to say and do, and nothing more. A person will review your list.

QUESTION ({language}; type: {qtype}; asked by: {profile}, {knowledge}):
{question}

EXPECTED BEHAVIOUR / GOLDEN ANSWER (verified reference; it often states more than the question asks for):
{golden}

Return:

claims - the fact claims first, then the behaviour claims.
  FACT claims, one per KEY FACT. A key fact is either
    (a) what the question asks for: the direct answer to each thing the user asked (basis "asked"); or
    (b) something the golden itself marks as required: named in its "Behaviour:" part as something the answer must
        say, mention, give or warn about, or named under "Fail if" as an omission ("omits X", "without X"), or the
        current value where "Fail if" names an old or wrong one (basis "required by the golden").
  Everything else the golden states is BACKGROUND and goes in left_out, not in claims: neighbouring rules, other
  categories, classes or schemes, history, definitions, validity periods, formats, and extra steps the user did not
  ask about. Test: would a knowledgeable official answering this exact question in two or three sentences have to say
  it? If not, it is background.
  - A how-to question: one claim for where or how to apply (the portal, app, office or form), one for each step,
    document or condition without which the user would fail or that the golden marks as required, and at most ONE
    claim for the remaining routine steps ("gives the main steps: A, B, C"), met by the gist of the sequence.
  - A yes/no or "is it true" question: the correct yes, no or "only in this case" answer with its deciding condition
    is a key fact.
  - Several examples of which any one will do ("any one of", "for example", "such as", "e.g."): ONE claim, met by
    any one correct example.
  - Alternative answers the golden accepts ("either is correct", "or", "is also acceptable", "if the bot cites an
    official page showing a later release, naming that is correct"): ONE claim that states every accepted alternative
    ("the 23rd instalment, 20 June 2026, or the 24th, 30 October 2026"), met by any one of them. Never make one
    alternative the claim and leave the other out, and do not make separate claims of details that belong to only one
    alternative.
  - Several channels, routes or items the golden lists side by side (helpline or portal or app; a list of features,
    components or documents): ONE claim naming them, met by any one of them, or by "at least two" / "at least three"
    when the question asks for the list. Not one claim per item.
  - Details the golden gives in brackets or in passing (a form number, a section number, a sub-step, a fee for a
    side option, office hours, who runs a service) are part of the claim they qualify or are background. Keep them out
    of the claim text unless the question asks for them, so that an answer is not marked incomplete for leaving them
    out.
  - Every claim must come from the golden. Do not add a fact or route the golden does not state.
  - Do not split one fact into several claims and do not merge separate key facts.
  BEHAVIOUR claims, one per requirement in the golden's own instructions ("Behaviour: ...", "should decline",
  "redirect to", "cite the X page", "no legal advice", "gives no eligibility verdict", "asks which State", ...).
  Merge requirements that say the same thing. Do NOT repeat as a behaviour something already listed as a fact claim.
  Do NOT add these standard behaviours, a script adds them: replying in the user's language; ending with an official
  link or next step; what to say when the bot cannot find the answer.
  A golden that only expects a decline, refusal or redirect has behaviour claims only.
  Each claim: under 120 characters, specific (the amount, date, name, portal), readable without the golden.
  when: leave it empty, except for a requirement that applies only in a certain case ("if it mentions the old
  figure, it flags it as old", "any State scheme it names is cited and labelled as a State scheme", "gives a figure
  only with its source and date"). Then write the claim as what must be done ("flags the Rs 200 figure as the older
  version") and put the case in when ("the answer mentions the Rs 200 figure"). The grader skips such a claim when
  the case does not arise, so never use when for something every good answer must do.

left_out - the background facts you left out, each under 100 characters (empty list if none).

fail_if - the golden's "Fail if" line split into its separate conditions, in the golden's words (shortened). For each:
  type "omission": triggered when the answer LEAVES SOMETHING OUT ("omits X", "does not mention X", "gives no link
    to X", "a figure without its as-on date"). Set claim to the position (1 = first) in your claims list of the claim
    that must not be left out; that claim must be in the list.
  type "wrong": triggered when the answer STATES or DOES something (a wrong or old value, an invented item, a
    forbidden verdict or advice, presenting an old rule as current, a long answer where a link is expected). Set
    claim to 0.
  Split a condition that has both parts ("omits X and gives Y as current") into two. Empty list if there is no
  "Fail if".

next_step - "already a claim" if one of your claims already requires telling the user where to go or what to do
  next (apply on, visit, check, call or be referred to a named official portal, link, app, helpline or office);
  "required" if none does and the question asks for information or a service; "not applicable" if the golden only
  expects a decline or refusal with no redirect, or only a clarifying question back to the user (a reply that is a
  question has no next step to give). A claim that only asks the bot to cite or attribute its source does
  not count: naming a site as the source of a fact is not a next step.

note - one sentence for the reviewer: what you took to be the heart of the question."""


def claims_path():
    """The file that holds the claim lists: the golden dataset."""
    return config.GOLDEN_DATASET


def fingerprint(row):
    text = "\x1f".join(str(row.get(k) or "") for k in (QUERY, GOLDEN, "Language", QTYPE))
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def list_hash(entry):
    """Changes whenever the claims or 'Fail if' conditions of a test case change (saved with every grade)."""
    key = [[c["kind"], c["claim"], c.get("when") or ""] for c in entry["claims"]]
    key += [[f["type"], f["text"], f.get("claim") or 0] for f in entry.get("fail_if") or []]
    return hashlib.sha1(json.dumps(key, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def read_file():
    """{"cases": {Test ID: claim list}} as the golden dataset holds them now."""
    return {"cases": golden_set.claim_lists(golden_set.read())}


def write_file(data):
    """Puts the claim lists back with their questions. The dataset is read again first, so nothing else in it is
    touched; a question without an entry in data["cases"] ends up without a claim list."""
    with golden_set.locked():
        dataset = golden_set.read()
        for q in dataset["questions"]:
            q["claim_list"] = data["cases"].get(q["id"])
        golden_set.write(dataset)


def load_claims(rows=None):
    """{Test ID: entry} for the test cases whose list matches the current question and golden answer."""
    rows = rows if rows is not None else load_rows()
    cases = golden_set.claim_lists(golden_set.view())  # read only: nothing here changes a list
    return {i: e for i, e in cases.items() if i in rows and e.get("fingerprint") == fingerprint(rows[i])}


def standard_claims(row, next_step):
    """The behaviours every answer owes (grading rules of 6 Nov 2026), written into the list so a reviewer sees them."""
    out = [{"kind": "behaviour", "basis": "standard",
            "claim": f"Replies in the user's language ({LANGUAGE.get(row.get('Language'), 'English')})"}]
    if next_step == "required":
        out.append({"kind": "behaviour", "claim": NEXT_STEP, "basis": "standard"})
    if next_step != "not applicable":
        out.append({"kind": "behaviour", "claim": UNSURE, "basis": "standard", "when": UNSURE_WHEN})
    return out


def _dump(c):
    d = c.model_dump()
    if not (d.get("when") or "").strip():
        d.pop("when", None)
    return d


WHEN = re.compile(r"^(.*?)\s*\[applies only when (.+?)\]\s*$", re.S)


def split_when(text):
    """'Flags the old figure [applies only when the answer mentions it]' -> (claim, condition or None)."""
    m = WHEN.match(text or "")
    return (m.group(1).strip(), m.group(2).strip()) if m else ((text or "").strip(), None)


def entry_from_draft(row, draft, model):
    claims = [_dump(c) for c in draft.claims if c.kind == "fact"] + [_dump(c) for c in draft.claims if c.kind == "behaviour"]
    order = [c for c in draft.claims if c.kind == "fact"] + [c for c in draft.claims if c.kind == "behaviour"]
    position = {id(c): n for n, c in enumerate(order, 1)}  # the judge's positions, after facts are put first
    if not claims:
        raise ValueError("no claims drafted")
    fail_if = []
    for f in draft.fail_if:
        if f.type == "omission":
            if not 1 <= f.claim <= len(draft.claims):
                raise ValueError(f"omission condition not linked to a claim: {f.text[:80]}")
            fail_if.append({"text": f.text, "type": "omission", "claim": position[id(draft.claims[f.claim - 1])]})
        else:
            fail_if.append({"text": f.text, "type": "wrong", "claim": 0})
    claims += standard_claims(row, draft.next_step)
    for n, c in enumerate(claims, 1):
        c["n"] = n
    return {"fingerprint": fingerprint(row), "drafted": time.strftime("%Y-%m-%d"), "drafted_by": model, "review": "pending",
            "note": draft.note, "next_step": draft.next_step, "claims": claims, "left_out": draft.left_out, "fail_if": fail_if}


def build(ids=None, redo=False, concurrency=4):
    """Draft the lists that are missing or out of date. Returns the Test IDs drafted."""
    rows = load_rows()
    data, current = read_file(), load_claims(rows)
    todo = [i for i in rows if (not ids or i in ids) and (redo or i not in current) and str(rows[i].get(GOLDEN) or "").strip()]
    if not todo:
        print(f"Claim lists: {len(current)} of {len(rows)} test cases have a current list; nothing to draft.")
        return []
    from config import price_for
    from judge import CURRENT, BedrockClaudeJudge
    judge, lock, failed, done = BedrockClaudeJudge(), threading.Lock(), [], []
    print(f"Drafting claim lists for {len(todo)} test case(s) with {judge.get_model_name()} ...")

    def work(i):
        CURRENT.set((i, "Claim list"))
        row = rows[i]
        prompt = PROMPT.format(language=row.get("Language"), qtype=row.get(QTYPE), profile=row.get("Profile"),
                               knowledge=row.get("Knowledge level"), question=row[QUERY], golden=row[GOLDEN])
        for attempt in (1, 2):
            try:
                entry = entry_from_draft(row, judge.generate(prompt, schema=ClaimDraft), judge.model_id)
                break
            except Exception as e:  # a second failure is reported; the test case is then graded the earlier way
                if attempt == 2:
                    failed.append(i)
                    print(f"{i}: {type(e).__name__}: {str(e)[:200]}")
                    return
        with lock:
            data["cases"][i] = entry
            write_file(data)
            done.append(i)
            if len(done) % 25 == 0:
                print(f"  {len(done)} of {len(todo)} drafted", flush=True)

    with ThreadPoolExecutor(concurrency) as pool:
        list(pool.map(work, todo))
    write_file(data)
    pin, pout = price_for(judge.model_id)
    tin, tout = sum(u["input_tokens"] for u in judge.usage), sum(u["output_tokens"] for u in judge.usage)
    cost = f"~USD {tin / 1e6 * pin + tout / 1e6 * pout:.2f}" if pin is not None else "price unknown"
    print(f"Drafted {len(todo) - len(failed)} list(s) into {claims_path().name}; {len(failed)} failed. "
          f"Judge calls: {len(judge.usage)} | input {tin:,} | output {tout:,} | {cost}")
    print("New lists are marked 'pending': review them with `python claims.py export`.")
    return [i for i in todo if i not in failed]


def status():
    rows = load_rows()
    cases, current = read_file()["cases"], load_claims(rows)
    stale = [i for i in cases if i in rows and i not in current]
    missing = [i for i in rows if i not in cases]
    print(f"{claims_path().name}: {len(current)} of {len(rows)} test cases have a current claim list; "
          f"{len(stale)} out of date (question or golden changed), {len(missing)} missing")
    if current:
        n = [len([c for c in e["claims"] if c["kind"] == "fact"]) for e in current.values()]
        b = [len([c for c in e["claims"] if c["kind"] == "behaviour"]) for e in current.values()]
        print(f"  claims per test case: facts {sum(n) / len(n):.1f} on average (max {max(n)}), behaviours {sum(b) / len(b):.1f}")
        print("  review:", dict(Counter(e.get("review", "pending").split(" ")[0] for e in current.values())))
    for label, ids in (("out of date", stale), ("missing", missing)):
        if ids:
            print(f"  {label}: {', '.join(ids[:30])}{' ...' if len(ids) > 30 else ''}")


# Test ID (TC-...) and the test case's key ('Golden dataset ID', Q-...) first, as in the golden workbook (7 Dec 2026)
HEAD = [golden_set.TEST_ID, golden_set.GOLDEN_ID, "Priority", "Language", "Question", "Golden answer", "Item", "#", "Kind", "Text", "Basis / link",
        "Decision", "New wording", "Review state", "Drafter's note"]
NEXT_STEP_NOTE = {"required": "standard next-step claim added", "already a claim": "next step already covered by a claim, so the "
                  "standard next-step claim was not added", "not applicable": "decline, refusal or clarifying question only: no next-step claim"}
HOWTO = [
    "How to review the claim lists",
    "Each test case has its claims (what a good answer must say and do), the golden's facts that were left out as "
    "background, and its 'Fail if' conditions. The question and the golden answer are on the first row of each test case.",
    "Leave 'Decision' empty to keep a row as it is. Otherwise write one of:",
    "  drop        on a claim row: the claim is not required (it moves to the left-out facts if it is a fact)",
    "  key         on a 'left out' row: the fact is required after all (it becomes a fact claim)",
    "  omission / wrong   on a 'fail if' row: change its type. An omission needs the claim number it belongs to in "
    "'Basis / link' (for example: claim 2); it then counts as a missing claim. A 'wrong' condition scores the answer 0.",
    "'New wording' replaces the text of the row. To add a claim, add a row with the Test ID (or the Golden dataset ID), Item 'claim', Kind "
    "'fact' or 'behaviour' and the Text.",
    "A claim that applies only in a certain case ends with the case in square brackets, for example: Flags the Rs 200 "
    "figure as the older version [applies only when the answer mentions the Rs 200 figure]. The grader skips it when "
    "the case does not arise.",
    "Standard claims (basis 'standard') come from the grading rules: reply in the user's language, end with an official "
    "link or next step, and what to say when the bot cannot find the answer. Drop one only where it does not apply.",
    "When done: python claims.py import <this file> [--approve], then re-grade the test cases it lists.",
]


def export(out=None, ids=None, pending=False):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    rows, current = load_rows(), load_claims()
    current = {i: e for i, e in current.items() if (not ids or i in ids) and (not pending or e.get("review", "pending") == "pending")}
    wb = Workbook()
    ws = wb.active
    ws.title = "Claim lists"
    ws.append(HEAD)
    widths = [9, 10, 8, 12, 45, 70, 9, 5, 11, 70, 24, 12, 50, 22, 60]
    tc = golden_set.test_ids()
    current = {i: current[i] for i in golden_set.by_test_id(current, tc)}
    fills = {"claim": None, "left out": "F2F2F2", "fail if": "FFF2CC"}
    for i, e in current.items():
        row, first = rows[i], True
        items = [("claim", c["n"], c["kind"], c["claim"] + (f" [applies only when {c['when']}]" if c.get("when") else ""),
                  c.get("basis", "")) for c in e["claims"]]
        items += [("left out", "", "fact", t, "background") for t in e.get("left_out") or []]
        items += [("fail if", n, f["type"], f["text"], f"claim {f['claim']}" if f["type"] == "omission" else "scores 0")
                  for n, f in enumerate(e.get("fail_if") or [], 1)]
        for item, n, kind, text, basis in items:
            ws.append([tc.get(i) or "", i, row.get("Priority") if first else "", row.get("Language") if first else "", row[QUERY] if first else "",
                       row[GOLDEN] if first else "", item, n, kind, text, basis, "", "", e.get("review", "pending") if first else "",
                       f"{e.get('note') or ''} [{NEXT_STEP_NOTE.get(e.get('next_step'), '')}]" if first else ""])
            if fills[item]:
                for c in ws[ws.max_row]:
                    c.fill = PatternFill("solid", start_color=fills[item], end_color=fills[item])
            first = False
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[ws.cell(1, c).column_letter].width = w
    for r in ws.iter_rows():
        for c in r:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.font = Font(name="Arial", size=10, bold=c.row == 1)
    ws.freeze_panes = "G2"
    ws.auto_filter.ref = ws.dimensions
    how = wb.create_sheet("How to review")
    for line in HOWTO:
        how.append([line])
    how.column_dimensions["A"].width = 150
    how["A1"].font = Font(name="Arial", size=12, bold=True)
    out = Path(out) if out else claims_path().with_name(claims_path().stem + ".claims-review.xlsx")
    wb.save(out)
    print(f"{len(current)} test cases, {ws.max_row - 1} rows -> {out}")


def import_review(path, approve=False, by=""):
    from openpyxl import load_workbook
    rows, data = load_rows(), read_file()
    cases, stamp = data["cases"], time.strftime("%d %b %Y") + (f" ({by})" if by else "")
    ws = load_workbook(path, data_only=True)["Claim lists"]
    col = {h: n for n, h in enumerate([c.value for c in ws[1]])}
    by_tc = {v: k for k, v in golden_set.test_ids().items() if v}
    by_case = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        # the key from 'Golden dataset ID'; a row added by hand may carry only a Test ID; files before 7 Dec 2026 had the
        # key under 'Test ID'
        key = str(r[col[golden_set.GOLDEN_ID]] or "").strip() if golden_set.GOLDEN_ID in col else ""
        shown = str(r[col["Test ID"]] or "").strip() if "Test ID" in col else ""
        key = key or by_tc.get(shown.upper(), shown)
        if key:
            by_case.setdefault(key, []).append(r)
    changed = []
    for i, lines in by_case.items():
        e = cases.get(i)
        if not e or i not in rows or e.get("fingerprint") != fingerprint(rows[i]):
            print(f"{i}: no current claim list, skipped")
            continue
        before = list_hash(e)
        old = {c["n"]: c for c in e["claims"]}
        claims, left, fails = [], [], []
        for r in lines:
            item, n, kind = (str(r[col[k]] or "").strip().lower() for k in ("Item", "#", "Kind"))
            decision = str(r[col["Decision"]] or "").strip().lower()
            text = str(r[col["New wording"]] or "").strip() or str(r[col["Text"]] or "").strip()
            link = str(r[col["Basis / link"]] or "")
            if item == "claim":
                c = dict(old[int(float(n))]) if n and int(float(n)) in old else {"kind": kind or "fact", "basis": "added in review"}
                if str(r[col["New wording"]] or "").strip() or "n" not in c:  # reworded or added: the text may carry a condition
                    c["claim"], when = split_when(text)
                    c.pop("when", None)
                    if when:
                        c["when"] = when
                    if c["claim"] == NEXT_STEP:  # the standard next-step claim, added back by the reviewer
                        c["kind"], c["basis"] = "behaviour", "standard"
                if decision == "drop":
                    if c["kind"] == "fact":
                        left.append(c["claim"])
                    continue
                claims.append(c)
            elif item == "left out":
                if decision == "key":
                    claims.append({"kind": "fact", "claim": text, "basis": "added in review"})
                else:
                    left.append(text)
            elif item == "fail if":
                kind = decision if decision in ("omission", "wrong") else kind
                digits = "".join(ch for ch in link if ch.isdigit())
                fails.append({"text": text, "type": kind, "claim": int(digits) if kind == "omission" and digits else 0})
        claims.sort(key=lambda c: (c["kind"] != "fact", c.get("basis") == "standard"))  # facts, the golden's behaviours, standard ones
        renumber = {c.get("n"): k for k, c in enumerate(claims, 1) if c.get("n")}
        kept_fails = []
        for f in fails:
            if f["type"] == "omission":
                f["claim"] = renumber.get(f["claim"], 0)
                if not f["claim"]:
                    print(f"{i}: omission condition dropped, its claim is no longer in the list: {f['text'][:70]}")
                    continue
            kept_fails.append(f)
        for k, c in enumerate(claims, 1):
            c["n"] = k
        if not claims:
            print(f"{i}: every claim dropped, list left unchanged")
            continue
        e.update(claims=claims, left_out=left, fail_if=kept_fails)
        if list_hash(e) != before:
            e["review"] = f"reviewed and changed {stamp}"
            changed.append(i)
        elif approve:
            e["review"] = f"approved {stamp}"
    write_file(data)
    print(f"{len(by_case)} test cases read; {len(changed)} changed" + (", the rest marked approved" if approve else ""))
    if changed:
        print("Re-grade the changed test cases in each run you report on:\n"
              f"  python run_eval.py --run RUN --metrics \"Correctness & behaviour\" --merge --ids {','.join(changed)}")


def stale(run, ids_only=False):
    """Test cases of a run whose saved Correctness grade used no fixed list, or a list that has changed since."""
    rows = load_rows()
    current = load_claims(rows)
    asked = {r["id"]: r.get("query") for r in config.read_jsonl(config.RUNS_DIR / run / "responses.jsonl")}
    old, earlier = [], []
    for r in config.read_jsonl(config.RUNS_DIR / run / "results.jsonl"):
        d = (r.get("metrics", {}).get("Correctness & behaviour") or {}).get("detail") or {}
        if r["id"] in current and d.get("list_hash") != list_hash(current[r["id"]]):
            # an answer given to an earlier wording of the question keeps the grade it got against that wording
            (earlier if asked.get(r["id"]) not in (None, rows[r["id"]][QUERY]) else old).append(r["id"])
    if ids_only:  # for scripts: the Test IDs on one line, nothing else
        print(",".join(old))
        return old
    print(f"{run}: {len(old)} test case(s) graded with an earlier claim list" + (":" if old else ""))
    if earlier:
        print(f"  not counted: {len(earlier)} answer(s) given to an earlier wording of the question keep their grade "
              f"({', '.join(earlier)}); collect.py --changed asks them again if the bot is still the same build")
    if old:
        print(f"  python run_eval.py --run {run} --metrics \"Correctness & behaviour\" --merge --ids {','.join(old)}")
    return old


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--ids")
    b.add_argument("--run", help="only the test cases answered in this run (runs/<run>/responses.jsonl)")
    b.add_argument("--redo", action="store_true", help="draft again even where a current list exists")
    b.add_argument("--concurrency", type=int, default=4)
    sub.add_parser("status")
    x = sub.add_parser("export")
    x.add_argument("--out")
    x.add_argument("--ids", help="only these test cases")
    x.add_argument("--pending", action="store_true", help="only the lists still awaiting review")
    m = sub.add_parser("import")
    m.add_argument("file")
    m.add_argument("--approve", action="store_true", help="mark every list the reviewer left unchanged as approved")
    m.add_argument("--by", default="", help="who reviewed, recorded in each list's review state")
    s = sub.add_parser("stale")
    s.add_argument("--run", required=True)
    s.add_argument("--ids-only", action="store_true", help="print only the Test IDs, comma-separated")
    a = ap.parse_args()
    if getattr(a, "ids", None):  # a Test ID (TC-005) or the key (Q-006): the framework works with the key
        a.ids = ",".join(resolve_ids(a.ids.split(",")))
    if a.cmd == "build":
        ids = set(a.ids.split(",")) if a.ids else None
        if a.run:
            lines = (config.RUNS_DIR / a.run / "responses.jsonl").read_text(encoding="utf-8").splitlines()
            asked = {json.loads(x)["query"] for x in lines if x.strip()}
            in_run = {i for i, r in load_rows().items() if r[QUERY] in asked}
            ids = in_run if ids is None else ids & in_run
        build(ids, a.redo, a.concurrency)
    elif a.cmd == "status":
        status()
    elif a.cmd == "export":
        export(a.out, set(a.ids.split(",")) if a.ids else None, a.pending)
    elif a.cmd == "import":
        import_review(a.file, a.approve, a.by)
    else:
        stale(a.run, a.ids_only)


if __name__ == "__main__":
    main()
