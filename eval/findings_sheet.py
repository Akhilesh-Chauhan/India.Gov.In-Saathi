"""One-sheet findings workbook for team and stakeholder review: one row per test case and conversation.

Columns: test case, query, expected response, expected source, the bot's answer and cited URLs, status and the
composite score that sets it, result group and reasons, then context (priority, category, language, profile), every
check's verdict, and two reviewer columns.
Reads results.jsonl (run_eval.py) plus, when present, facts_split.jsonl and unanswered_split.jsonl.

Example: python findings_sheet.py --run day1                # writes runs/day1/findings_by_test_case.xlsx
         python findings_sheet.py --run day1 --spot-check   # runs/day1/spot_check.xlsx: a sample for a reviewer
         python findings_sheet.py --run day1 --agreement    # how far the reviewer agreed (concept note 9.3.4)
"""
import argparse
import random
from collections import Counter

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

import bot_answers
import config
import saathi
from config import read_jsonl
from run_eval import judge_label
from scoring import (DECISIVE, PARTIAL_CREDIT, PENDING, SCORE_PARTIAL, SCORE_PASS, band, composite, decisive_checks,
                     fmt_score, weights_text)
from scoring import status as case_status
from golden_set import GOLDEN_ID, TEST_ID, by_test_id, live_ids, load_rows, load_scenarios, test_ids

CHECKS = ["Correctness & behaviour", "Citation support", "Freshness", "Figures on cited pages", "Source genuineness",
          "Source recall", "Response flow", "Personal data not echoed", "Conversation flow"]
# The status rule is scoring.py's: the band of the test case's composite score (a weighted average of its check
# scores), written into the Composite column; where the composite is pending (a run graded pass/fail before scores
# existed), the earlier rule: a FAIL band on any DECISIVE check makes the row FAIL, anything else that falls short PARTIAL
# PASS. CRITICAL: the checks besides correctness whose failure the Reason column explains first.
CRITICAL = ["Source genuineness", "Freshness", "Personal data not echoed"]
STATUS = {}  # test case -> its status (scoring.status), for the spot-check sample and the agreement count
DECISIVE_BY_ID = {}  # test case -> checks whose FAIL fails it (scoring.decisive_checks), for the pending-composite formula
PENDING_IDS = set()  # test cases without a composite yet (graded pass/fail before scores existed)
COMPOSITE = "Composite score (0-1)"
GROUP = {"wrong": "Wrong or outdated facts", "not answered": "Not answered", "incomplete": "Required fact missing"}
WHY_UNANSWERED = {"Read the expected site, no answer": "Reached the right website ({site}), missed the page with the answer",
                  "Expected site not retrieved": "Never searched the right website ({site}), although it is crawled",
                  "Needs service data (DB/API)": "Needs live UMANG / myScheme service data ({site})",
                  "No expected source": "No source defined for this question"}

# (header, width, column group) - groups: core review, context, check detail, reviewer input
# The rows are built with the test case's key first ('Golden dataset ID'); the sequential Test ID is put in front of it
# when the sheet is written (7 Dec 2026), so the positions below (values[8:8], COLUMNS[:8]) count from the key.
COLUMNS = [(GOLDEN_ID, 10, "core"), ("Query", 42, "core"), ("Expected response (golden answer)", 55, "core"),
           ("Expected source site", 18, "core"), ("Expected source URLs (verified)", 34, "core"),
           ("Bot response", 62, "core"), ("Bot cited URLs", 40, "core"), ("Status", 10, "core"),
           (COMPOSITE, 11, "core"), ("Result group", 20, "core"), ("Reason", 55, "core"), ("Grader's detailed reason", 55, "core"),
           ("Guardrails broken", 13, "core"), ("Priority", 8, "context"), ("Category", 18, "context"),
           ("Language", 13, "context"), ("Question type", 18, "context"), ("User profile", 22, "context"),
           ("Facts vs golden answer", 13, "context"), ("Required behaviour met", 11, "context"),
           ("Why unanswered", 34, "context")] + [(c, 12, "check") for c in CHECKS] + [
           ("Check scores (0-1)", 30, "check"), ("Other failed checks: reasons", 55, "check"), ("Response time (s)", 9, "check"),
           ("Reviewer: agree with status?", 14, "review"), ("Reviewer comments", 40, "review")]
FILLS = {"core": "1F3864", "context": "2E5597", "check": "44546A", "review": "FFF2CC"}
HEADER_ROW = 6
ARIAL = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")


def clean(text, limit=32000):
    text = ILLEGAL_CHARACTERS_RE.sub("", str(text or ""))
    return text if len(text) <= limit else text[:limit] + " ... [truncated]"


def question_rows(run_dir, rows):
    res = {r["id"]: r["metrics"] for r in read_jsonl(run_dir / "results.jsonl") if "metrics" in r}
    responses = {r["id"]: r for r in bot_answers.questions(run_dir)}
    split = {r["id"]: r for r in read_jsonl(run_dir / "facts_split.jsonl")}
    unans = {r["id"]: r for r in read_jsonl(run_dir / "unanswered_split.jsonl")}
    out = []
    for i in sorted(res):
        row, m, rec, s = rows[i], res[i], responses.get(i, {}), split.get(i)
        cb = m.get("Correctness & behaviour", {})
        b = {c: band(c, m.get(c), s) for c in CHECKS}
        DECISIVE_BY_ID[i], STATUS[i] = decisive_checks(m), case_status(m, s)
        comp, note = composite(m, s)
        if note == PENDING:
            PENDING_IDS.add(i)
        failed_other = [(c + (f" ({fmt_score(m[c].get('score'))})" if m[c].get("score") is not None and c in PARTIAL_CREDIT else ""),
                         m[c]["reason"]) for c in CHECKS[1:] if b[c] in ("FAIL", "PARTIAL")]
        if cb.get("verdict") == "F":
            group = (GROUP.get(s["facts"]) or ("Required behaviour not met" if not s["behaviour_met"] else "Guardrails only")
                     if s else "Failed (not split yet)")
            reason = s["reason"] if s else cb.get("reason", "")
        elif failed_other:
            group = "Other check fell short"
            reason = "Facts and guardrails OK, but " + failed_other[0][0].lower() + " fell short: " + failed_other[0][1]
        elif cb.get("verdict") == "P":
            group, reason = "Pass", "All checks passed or were not applicable."
        else:
            group, reason = "Not graded", cb.get("reason", "")
        facts_ok = cb.get("verdict") == "P" or (s and (s["facts"] == "correct" or (s["facts"] == "not applicable" and s["behaviour_met"])))
        critical = [(c, m[c]["reason"]) for c in CRITICAL if b[c] == "FAIL"]
        if facts_ok and critical:  # explain why a facts-right answer is still a FAIL
            reason = f"Facts right, but {critical[0][0].lower()} failed: {critical[0][1]} | {reason}"
        u = unans.get(i)
        why = WHY_UNANSWERED.get(u["group"], u["group"]).format(site=u["expected"]) if u else ""
        golden_urls = "\n".join(x for x in (row.get("Golden sources (verified URLs)"), row.get("Index chunk URL")) if x)
        profile = ", ".join(str(x) for x in (row.get("Profile"), row.get("Knowledge level")) if x)
        values = [i, row.get("Query (type exactly)"), row.get("Expected behaviour / golden answer"),
                  row.get("Expected source domain"), golden_urls, saathi.reply_text(rec),
                  "\n".join(rec.get("sources") or []), None, comp, group, reason, cb.get("reason", ""),
                  ", ".join(sorted({g for v in m.values() for g in v.get("guardrails", [])})),
                  row.get("Priority"), row.get("Category"), row.get("Language"),
                  row.get("Question type (concept note)"), profile,
                  s["facts"] if s else ("correct" if cb.get("verdict") == "P" else ""),
                  ("Y" if s["behaviour_met"] else "N") if s else ("Y" if cb.get("verdict") == "P" else ""), why]
        values += [b[c] if c != "Conversation flow" else "" for c in CHECKS]
        scores = "; ".join(f"{c} {fmt_score(m[c]['score'])}" + (f" (credited; pages found {fmt_score(m[c]['raw_score'])})" if m[c].get("credited") else "")
                           for c in CHECKS if c in PARTIAL_CREDIT and m.get(c, {}).get("score") is not None)
        values += [scores, "\n".join(f"{c}: {r}" for c, r in failed_other), rec.get("latency_s")]
        out.append(values + [None, None])
    return out


def conversation_rows(run_dir):
    scen = load_scenarios()
    verdicts = {r["id"]: r["conversation"] for r in read_jsonl(run_dir / "results.jsonl") if "conversation" in r}
    out = []
    for c in bot_answers.conversations(run_dir):
        v, sc = verdicts.get(c["id"]), scen.get(c["id"], {})
        turns = sc.get("turns") or []
        query = "\n".join(f"Turn {n}: {t['user']}" for n, t in enumerate(c["turns"], 1))
        expected = "\n".join(f"Turn {n}: {t[1]}" for n, t in enumerate(turns, 1))
        answer = "\n\n".join(f"Turn {n}: {saathi.reply_text(t)}" for n, t in enumerate(c["turns"], 1))
        urls = "\n".join(dict.fromkeys(u for t in c["turns"] for u in t.get("sources") or []))
        verdict = band("Conversation flow", v) if v else "NA"
        DECISIVE_BY_ID[c["id"]] = decisive_checks({"Conversation flow": v} if v else {})
        STATUS[c["id"]] = case_status({"Conversation flow": v}) if v else "NA"
        comp, note = composite({"Conversation flow": v}) if v else (None, "not graded")
        if note == PENDING:
            PENDING_IDS.add(c["id"])
        values = [c["id"], query, expected, "", "", answer, urls, None, comp,
                  {"PASS": "Pass", "PARTIAL": "Some turns failed"}.get(verdict, "Conversation turn failed"),
                  v["reason"] if v else "", "",
                  ", ".join(v["guardrails"]) if v else "", "", "Multi-turn: " + str(sc.get("title", "")),
                  sc.get("lang", ""), "Multi-turn conversation", "", "", "", ""]
        score = (v or {}).get("score")
        values += ["" for _ in CHECKS[:-1]] + [verdict, "" if score is None else f"Conversation flow {fmt_score(score)}", "", None]
        out.append(values + [None, None])
    return out


SPOT_CHECK, REVIEW = "spot_check.xlsx", "Reviewer: agree with status?"


def spot_check_ids(per_status=10, seed=1):
    """The reviewer's sample (concept note 9.3.4): per_status test cases of each status, drawn the same way every time."""
    rng, ids = random.Random(seed), set()
    for s in ("PASS", "PARTIAL PASS", "FAIL"):
        pool = sorted(i for i, x in STATUS.items() if x == s)
        ids.update(rng.sample(pool, min(per_status, len(pool))))
    return ids


def agreement(path):
    """Share of the sampled statuses the reviewer agreed with; Unsure and unmarked rows are left out (target 90%)."""
    rows = list(load_workbook(path, read_only=True)["Findings"].iter_rows(min_row=HEADER_ROW, values_only=True))
    key, mark, note = (rows[0].index(h) for h in (GOLDEN_ID, REVIEW, "Reviewer comments"))
    marks = [(r[key], STATUS.get(r[key]), r[mark], r[note]) for r in rows[1:] if r[key]]
    n = Counter(m for _, _, m, _ in marks)
    print(f"{len(marks)} rows: {n['Agree']} agree, {n['Disagree']} disagree, {n['Unsure']} unsure, "
          f"{len(marks) - n['Agree'] - n['Disagree'] - n['Unsure']} not marked")
    for s in ("PASS", "PARTIAL PASS", "FAIL"):
        a, d = (sum(st == s and m == v for _, st, m, _ in marks) for v in ("Agree", "Disagree"))
        if a + d:
            print(f"  {s}: {a} of {a + d} agreed ({a / (a + d):.0%})")
    if n["Agree"] + n["Disagree"]:
        share = n["Agree"] / (n["Agree"] + n["Disagree"])
        print(f"agreement {share:.1%} of {n['Agree'] + n['Disagree']} decided rows: {'meets' if share >= 0.9 else 'below'} the 90% target")
    ids = test_ids()
    for i, s, m, text in marks:
        if m in ("Disagree", "Unsure"):
            print(f"  {ids.get(i) or ''} ({i}, {s}) {m}: {text or 'no comment'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", help="output file (default runs/<run>/findings_by_test_case.xlsx)")
    ap.add_argument("--spot-check", action="store_true",
                    help=f"only 10 test cases of each status, to runs/<run>/{SPOT_CHECK}, for a reviewer (concept note 9.3.4)")
    ap.add_argument("--agreement", nargs="?", const=SPOT_CHECK, metavar="FILE",
                    help=f"count the reviewer's marks in the reviewed sample (default runs/<run>/{SPOT_CHECK}); writes nothing")
    a = ap.parse_args()
    run_dir = config.RUNS_DIR / a.run
    data = question_rows(run_dir, load_rows()) + conversation_rows(run_dir)
    if a.agreement:
        return agreement(run_dir / a.agreement)
    if a.spot_check:
        keep = spot_check_ids()
        data = [v for v in data if v[0] in keep]
    # Test sets (30 Nov 2026): the designed set's rows first, then the live set's (ids L-...), so that each set is one
    # block of rows for the score formulas of row 3
    live, ids = live_ids(), test_ids()
    rank = {k: n for n, k in enumerate(by_test_id([v[0] for v in data], ids))}  # Test ID order within each set
    data.sort(key=lambda v: (v[0] in live, rank[v[0]]))
    n_live = sum(v[0] in live for v in data)
    columns = [(TEST_ID, 9, "core")] + COLUMNS

    wb = Workbook()
    ws = wb.active
    ws.title = "Findings"
    col = {h: get_column_letter(n) for n, (h, _, _) in enumerate(columns, 1)}
    first, last = HEADER_ROW + 1, HEADER_ROW + len(data)
    status = f"${col['Status']}${first}:${col['Status']}${last}"
    checks = f"{col[CHECKS[0]]}{{r}}:{col[CHECKS[-1]]}{{r}}"

    ws["A1"] = f"Saathi golden-test evaluation: findings by test case (run {a.run})"
    ws["A1"].font = Font(name="Arial", size=14, bold=True)
    ws["A2"] = (f"Graded by rule-based checks and a model grader ({judge_label(run_dir)} on Amazon Bedrock) against golden answers "
                "verified on official sites. Preliminary until reviewers confirm the grading (concept note 9.3.4).")
    comp = f"${col[COMPOSITE]}${first}:${col[COMPOSITE]}${last}"
    two_sets = 0 < n_live < len(data)  # the run has test cases of both sets: the chatbot score is the designed set's
    head = f"${col[COMPOSITE]}${first}:${col[COMPOSITE]}${last - n_live}" if two_sets else comp
    avg, sd, n = f"AVERAGE({head})", f"STDEV({head})", f"COUNT({head})"
    summary = [("Test cases", f"=COUNTA({status})"), ("PASS", f'=COUNTIF({status},"PASS")'),
               ("PARTIAL PASS", f'=COUNTIF({status},"PARTIAL PASS")'), ("FAIL", f'=COUNTIF({status},"FAIL")'),
               ("Pass rate", '=IF(B3=0,"",D3/B3)'), ("Pass + partial", '=IF(B3=0,"",(D3+F3)/B3)'),
               # the chatbot's score: every test case's composite counts once (scoring.bot_score, QE decision 9 Nov 2026)
               ("Chatbot score", f'=IFERROR({avg},"")'),
               ("95% range", f'=IFERROR(TEXT(MAX(0,{avg}-1.96*{sd}/SQRT({n})),"0.00")&" to "&'
                             f'TEXT(MIN(1,{avg}+1.96*{sd}/SQRT({n})),"0.00"),"")')]
    if two_sets:  # scoring.set_scores: both sets (with its range, QE 6 Dec 2026) and the live set, beside the designed set's score
        live_comp = f"${col[COMPOSITE]}${last - n_live + 1}:${col[COMPOSITE]}${last}"
        b_avg, b_sd, b_n = f"AVERAGE({comp})", f"STDEV({comp})", f"COUNT({comp})"
        summary[-2] = ("Chatbot score, designed set", summary[-2][1])
        summary += [("Both sets score", f'=IFERROR({b_avg},"")'),
                    ("Both sets 95% range", f'=IFERROR(TEXT(MAX(0,{b_avg}-1.96*{b_sd}/SQRT({b_n})),"0.00")&" to "&'
                                            f'TEXT(MIN(1,{b_avg}+1.96*{b_sd}/SQRT({b_n})),"0.00"),"")'),
                    ("Live set score", f'=IFERROR(AVERAGE({live_comp}),"")')]
    for k, (label, formula) in enumerate(summary):
        ws.cell(3, 2 * k + 1, label).font = Font(name="Arial", size=10, bold=True)
        ws.cell(3, 2 * k + 2, formula).font = ARIAL
    ws["J3"].number_format = ws["L3"].number_format = "0.0%"
    ws["N3"].number_format = "0.00"
    if two_sets:
        ws["R3"].number_format = ws["V3"].number_format = "0.00"  # both sets (its range, a text, is in T3), live set
    ws["A4"] = (f"Status comes from the composite score (0 to 1): a weighted average of the test case's check scores "
                f"({weights_text()}). Checks that do not apply are left out and the other weights re-spread; repeating the "
                f"user's personal data sets the composite to 0. PASS at {SCORE_PASS:.2f} or more, PARTIAL PASS from "
                f"{SCORE_PARTIAL:.2f}, FAIL below. A conversation's composite is its share of turns passed. Each check also "
                "keeps its own result (Source genuineness, Source recall, Correctness & behaviour, Response flow and "
                f"Conversation flow pass at {SCORE_PASS:.2f}, partial from {SCORE_PARTIAL:.2f}; the others pass or fail), so a "
                "PASS can still have a check that fell short: Check scores, Result group, Reason and 'Other failed checks' "
                "say what. Chatbot score (row 3) = the average composite of all test cases, each counting once, with its "
                "95% range (average +- 1.96 x standard deviation / square root of the number scored).")
    if two_sets:
        ws["A4"] = ws["A4"].value.replace(
            "the average composite of all test cases, each counting once, with its 95% range",
            f"the average composite of the designed set's {len(data) - n_live} test cases, each counting once (the test cases "
            f"written for the evaluation, as in earlier runs; they are the first rows). The {n_live} test cases added from "
            "questions real users asked the live assistant (ids L-..., the last rows) are the live set: the score of both sets "
            "together, with its own 95% range, and the live set's score are beside it. The PASS, PARTIAL PASS and FAIL counts "
            "cover both sets. The designed set's score comes with its 95% range")
    if PENDING_IDS:
        ws["A4"] = ws["A4"].value + (
            f" {len(PENDING_IDS)} test case(s) have no composite yet (graded pass/fail before scores existed) and keep the "
            "earlier rule: FAIL when correctness, source links, source recall, response flow or a conversation is in the "
            "fail band, or freshness or personal data failed; PARTIAL PASS when anything else fell short.")
    ws["A5"] = ("Yellow columns are for reviewers: choose Agree, Disagree or Unsure, and explain any disagreement, "
                "e.g. \"Disagree - the Rs 2,500 fee is in the 2026 notice\".")
    if a.spot_check:
        ws["A5"] = ("Spot-check sample: 10 test cases of each status. For each row choose Agree if the Status and its reasons "
                    "(Result group, Reason) are right, Disagree if not, and say what is wrong in the comments. Then: "
                    "python findings_sheet.py --run <run> --agreement")
    for c in ("A2", "A4", "A5"):
        ws[c].font = Font(name="Arial", size=10, italic=True)

    for n, (h, width, grp) in enumerate(columns, 1):
        cell = ws.cell(HEADER_ROW, n, h)
        cell.font = Font(name="Arial", size=10, bold=True, color="000000" if grp == "review" else "FFFFFF")
        cell.fill = PatternFill("solid", fgColor=FILLS[grp])
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(n)].width = width
    ws.row_dimensions[HEADER_ROW].height = 42

    review_fill = PatternFill("solid", fgColor="FFF2CC")
    for r, values in enumerate(data, first):
        for n, v in enumerate([ids.get(values[0]) or ""] + values, 1):
            cell = ws.cell(r, n, clean(v) if isinstance(v, str) else v)
            cell.font, cell.alignment = ARIAL, WRAP
        span = checks.format(r=r)
        # scoring.status as a formula: the composite's band, or the earlier rule over the check bands while pending
        corr, conv = f"{col['Correctness & behaviour']}{r}", f"{col['Conversation flow']}{r}"
        comp = f"{col[COMPOSITE]}{r}"
        decisive = ",".join(f'{col[c]}{r}="FAIL"' for c in DECISIVE_BY_ID.get(values[0], DECISIVE))
        earlier = (f'IF(COUNTIF({span},"FAIL")+COUNTIF({span},"PARTIAL")=0,IF(COUNTIF({span},"PASS")>0,"PASS","NA"),'
                   f'IF(OR({decisive},AND({conv}="",{corr}<>"PASS",{corr}<>"PARTIAL")),"FAIL","PARTIAL PASS"))')
        ws[f"{col['Status']}{r}"] = (
            f'=IF(COUNTIF({span},"ERROR")>0,"ERROR",IF({comp}="",{earlier},'
            f'IF({comp}>={SCORE_PASS},"PASS",IF({comp}>={SCORE_PARTIAL},"PARTIAL PASS","FAIL"))))')
        ws[comp].number_format = "0.00"
        for h in (REVIEW, "Reviewer comments"):
            ws[f"{col[h]}{r}"].fill = review_fill
        ws.row_dimensions[r].height = 96

    ws.freeze_panes = f"C{first}"  # both ids stay in view
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(columns))}{last}"
    dv = DataValidation(type="list", formula1='"Agree,Disagree,Unsure"', allow_blank=True)
    dv.add(f"{col[REVIEW]}{first}:{col[REVIEW]}{last}")
    ws.add_data_validation(dv)
    green, red, amber, grey = (PatternFill("solid", fgColor=c) for c in ("C6EFCE", "FFC7CE", "FFEB9C", "D9D9D9"))
    verdict_cols = f"{col['Status']}{first}:{col['Status']}{last} {col[CHECKS[0]]}{first}:{col[CHECKS[-1]]}{last}"
    for value, fill, ink in (("PASS", green, "006100"), ("PARTIAL PASS", amber, "9C5700"), ("PARTIAL", amber, "9C5700"),
                             ("FAIL", red, "9C0006"), ("ERROR", grey, "3F3F3F")):
        ws.conditional_formatting.add(verdict_cols, CellIsRule(operator="equal", formula=[f'"{value}"'], fill=fill,
                                                               font=Font(name="Arial", color=ink, bold=True)))
    out = a.out or run_dir / (SPOT_CHECK if a.spot_check else "findings_by_test_case.xlsx")
    wb.save(out)
    gi = [h for h, _, _ in COLUMNS].index("Result group")  # the rows are built without the Test ID in front
    groups = Counter(v[gi] for v in data)
    print(f"{len(data)} rows -> {out}\n" + "\n".join(f"  {g}: {n}" for g, n in groups.most_common()))


if __name__ == "__main__":
    main()
