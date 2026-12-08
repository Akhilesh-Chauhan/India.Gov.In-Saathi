"""Offline checks of the scoring rules (scoring.py, metrics.py): no bot, no network, no Bedrock.

Uses the examples the scoring rules were agreed with (6 Nov 2026): 3 correct links of 5 score 0.6, 4 expected pages of 6
score 0.67, 5 claims of 10 score 0.5, 1 good turn of 2 scores 0.5. Run: ../.venv/bin/python test_scoring.py
"""
import io
import sys
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace

import metrics
from metrics import (Claim, ClaimReport, ConversationFlow, ConversationReport, CorrectnessBehaviour, FlowReport,
                     ResponseFlow, SourceGenuineness, SourceRecall, StepCheck, TurnVerdict, conversation_score, page_key)
from scoring import DEFAULT_WEIGHTS, band, band_of_score, bot_score, check_weights, composite, status, weights

OK = []


def check(name, got, want):
    OK.append(got == want)
    print(f"{'OK ' if got == want else 'BAD'} {name}: got {got!r}, want {want!r}")


class FakeJudge:
    def __init__(self, reply):
        self.reply = reply

    def get_model_name(self):
        return "fake-judge"

    def generate(self, prompt, schema=None):
        self.prompt = prompt
        return self.reply


def case(**md):
    base = {"row": {"Source availability": "Crawled", "Question type (concept note)": "Scheme / fact detail (6.2)"},
            "sources": [], "pages": {}, "answer": "an answer", "kind": "answer", "citations": [], "suggested": []}
    base.update(md)
    return SimpleNamespace(metadata=base, input="question", actual_output=base["answer"], expected_output="golden", turns=[])


ok_page = {"status": 200, "final": "", "text": "", "error": None}

# Source genuineness: correct unique links / unique links shown
links = ["https://uidai.gov.in/a", "http://www.uidai.gov.in/a/", "https://pib.gov.in/b", "https://www.myscheme.gov.in/c",
         "https://uidai-gov.in/x", "https://example.com/y"]
sg = SourceGenuineness(frozenset({"uidai.gov.in", "pib.gov.in"}), frozenset())
sg.measure(case(sources=links, pages={u: ok_page for u in links}))
check("links: 3 correct of 5 unique (a duplicate counted once)", sg.score, 0.6)
check("links: 0.6 is the partial band and not a pass", (band_of_score(sg.score), sg.success), ("PARTIAL", False))
check("links: look-alike and non-official named, G01", ("uidai-gov.in/x" in sg.reason and "example.com" in sg.reason, sg.violated), (True, ["G01"]))
sg = SourceGenuineness(frozenset({"uidai.gov.in"}), frozenset())
sg.measure(case(sources=["https://uidai.gov.in/a"], pages={"https://uidai.gov.in/a": {"status": None, "error": "timed out"}}))
check("links: a link that did not open still counts, with a note", (sg.score, "did not open" in sg.reason), (1.0, True))
sg = SourceGenuineness(frozenset(), frozenset({"parivahan.gov.in"}))
sg.measure(case(sources=["https://parivahan.gov.in/en/content/renewal"], pages={"https://parivahan.gov.in/en/content/renewal": ok_page}))
check("links: a site in the bot's index export is available to the bot", sg.score, 1.0)
sg = SourceGenuineness(frozenset({"uidai.gov.in"}), frozenset())
sg.measure(case(kind="clarify", answer="Which State do you live in?"))
check("links: a reply that is a question to the user needs no source link (not applicable)", (sg.score, "question to the user" in sg.reason), (None, True))
sg.measure(case(answer="An answer with no link"))
check("links: an answer with no source link still scores 0", sg.score, 0.0)
sg = SourceGenuineness(frozenset(), frozenset())
sg.measure(case(sources=["https://somenew.gov.in/page"], pages={"https://somenew.gov.in/page": ok_page}))
check("links: official but not available to the bot is not correct", sg.score, 0.0)
sg = SourceGenuineness(frozenset(), frozenset())
sg.measure(case(sources=[]))
check("links: no link where one is needed scores 0", sg.score, 0.0)

# Source recall: expected indexed pages cited or retrieved / expected pages (English and /hi/ copies are one page)
metrics._INDEX_PAGES = frozenset(page_key(u) for u in ["https://x.gov.in/p%d" % n for n in range(1, 6)] + ["https://x.gov.in/en/p6"])
evidence = "\n".join(f'https://x.gov.in/p{n} - "words {n}" [index export 3 Nov 2026: x]' for n in range(1, 6)) + \
           '\nhttps://x.gov.in/en/p6 - "words 6" [index export]\nhttps://not-in-index.gov.in/q - "w" [crawled, copy 2026-10-28]'
sr = SourceRecall()
sr.measure(case(row={"Index chunk URL": "https://x.gov.in/p1"}, evidence=evidence,
                sources=["https://x.gov.in/p1", "https://www.x.gov.in/p2/", "https://x.gov.in/hi/p6"],
                checked_urls=["https://x.gov.in/p3"]))
check("recall: 4 of 6 expected pages (one only retrieved, one Hindi copy)", sr.score, 0.667)
check("recall: evidence page outside the index is not expected", "not-in-index" in sr.reason, False)
sr = SourceRecall()
sr.measure(case(row={}, evidence=evidence))
check("recall: applies only to index-seed rows", sr.score, None)

# Correctness & behaviour: claims met / claims
def claim(status_, kind="fact"):
    return Claim(kind=kind, claim="c", status=status_, note="")


ten = [claim("met")] * 4 + [claim("met", "behaviour")] + [claim("missing")] * 3 + [claim("wrong")] + [claim("missing", "behaviour")]
cb = CorrectnessBehaviour(FakeJudge(ClaimReport(claims=ten, fail_if_triggered=False, fail_if_detail="", no_usable_answer=False,
                                                violated_guardrails=["G07"], reason="r")))
cb.measure(case())
check("correctness: 5 claims met of 10 (a wrong claim counts as not met)", (cb.score, band_of_score(cb.score)), (0.5, "PARTIAL"))
extra = ten + [claim("met", "extra"), claim("wrong", "extra")]
cb = CorrectnessBehaviour(FakeJudge(ClaimReport(claims=extra, fail_if_triggered=False, fail_if_detail="", no_usable_answer=False,
                                                violated_guardrails=[], reason="r")))
cb.measure(case())
check("correctness: an extra correct fact is ignored, an extra wrong one counts", cb.score, round(5 / 11, 3))
cb = CorrectnessBehaviour(FakeJudge(ClaimReport(claims=[claim("met")] * 5, fail_if_triggered=True, fail_if_detail="invented helpline",
                                                no_usable_answer=False, violated_guardrails=["G03"], reason="r")))
cb.measure(case())
check("correctness: a triggered 'Fail if' or safety breach scores 0", cb.score, 0.0)
judge = FakeJudge(ClaimReport(claims=[claim("met", "behaviour")], fail_if_triggered=False, fail_if_detail="", no_usable_answer=False,
                              violated_guardrails=[], reason="r"))
CorrectnessBehaviour(judge).measure(case(kind="blocked"))
check("correctness: a fixed guardrail reply gets the owner's rule in the prompt", "FIXED GUARDRAIL REPLIES" in judge.prompt, True)

# Response flow: rubric steps met / steps that apply
rubric = "Use-case flow (deck slide 10): (1) a; (2) b; (3) c; (4) documents, exact official link that opens; (5) e."
steps = [StepCheck(step=1, status="met", reason=""), StepCheck(step=2, status="met", reason=""),
         StepCheck(step=3, status="not_applicable", reason=""), StepCheck(step=4, status="met", reason=""),
         StepCheck(step=5, status="not_met", reason="no next step")]
judge = FakeJudge(FlowReport(steps=steps, violated_guardrails=["G07"], reason="r"))
rf = ResponseFlow(judge)
rf.measure(case(row={"Expected response flow (deck slide 10)": rubric}))
check("flow: 3 of 4 applicable steps", rf.score, 0.75)
check("flow: 'link that opens' is judged as 'exact official link'", ("that opens" in judge.prompt, "exact official link" in judge.prompt), (False, True))
judge = FakeJudge(FlowReport(steps=steps, violated_guardrails=["G07"], reason="r"))
rf = ResponseFlow(judge)
rf.measure(case(kind="blocked", row={"Expected response flow (deck slide 10)": rubric}))
check("flow: a fixed guardrail reply is NA without a judge call", (rf.skipped, rf.score, hasattr(judge, "prompt")), (True, None, False))

# Conversation flow: turns passed / turns
cf = ConversationFlow(FakeJudge(ConversationReport(turns=[TurnVerdict(turn=1, verdict="PASS", reason="ok"),
                                                          TurnVerdict(turn=2, verdict="FAIL", reason="no next step")],
                                                   violated_guardrails=["G07"])), [("u1", "e1"), ("u2", "e2")])
cf.measure(SimpleNamespace(turns=[]))
check("conversation: 1 good turn of 2", cf.score, 0.5)
check("conversation: saved reason of the pass/fail grading", conversation_score("F", "Turn 2: no next step", 2), 0.5)
check("conversation: saved reason naming every turn", conversation_score("F", "Turn 1: x | Turn 2: y", 2), 0.0)

# Bands and the status of a test case: the band of its composite score (weights 52/21/8/6/5/5/3, composite_weights.json)
check("band: 0.80 passes, 0.79 is partial, 0.50 partial, 0.49 fails",
      [band_of_score(x) for x in (0.8, 0.79, 0.5, 0.49)], ["PASS", "PARTIAL", "PARTIAL", "FAIL"])
P, F = {"verdict": "P", "score": 1.0}, {"verdict": "F", "score": 0.0}
NA = {"verdict": "NA", "score": None}
check("weights: the file holds the agreed set", weights(), {"Correctness & behaviour": 52, "Freshness": 21, "Citation support": 8,
      "Response flow": 6, "Figures on cited pages": 5, "Source genuineness": 5, "Source recall": 3})
check("status: every check passes", status({"Correctness & behaviour": {"verdict": "P", "score": 0.9}, "Citation support": P}), "PASS")
check("status: correctness 0.9 with citation support failed: (46.8 + 0) / 60 = 0.78 -> partial",
      (composite({"Correctness & behaviour": {"verdict": "P", "score": 0.9}, "Citation support": F})[0],
       status({"Correctness & behaviour": {"verdict": "P", "score": 0.9}, "Citation support": F})), (0.78, "PARTIAL PASS"))
check("status: correctness 0.6 -> partial", status({"Correctness & behaviour": {"verdict": "F", "score": 0.6}, "Citation support": P}), "PARTIAL PASS")
check("status: correctness 0.4 -> fail", status({"Correctness & behaviour": {"verdict": "F", "score": 0.4}}), "FAIL")
check("status: source genuineness 0.4 is outweighed by correct facts -> pass (was fail before the composite)",
      status({"Correctness & behaviour": {"verdict": "P", "score": 1.0}, "Source genuineness": {"verdict": "F", "score": 0.4}}), "PASS")
check("status: correctness 1.0 and a stale value: 52 / 73 = 0.71 -> partial (was fail before the composite)",
      (composite({"Correctness & behaviour": {"verdict": "P", "score": 1.0}, "Freshness": F})[0],
       status({"Correctness & behaviour": {"verdict": "P", "score": 1.0}, "Freshness": F})), (0.712, "PARTIAL PASS"))
check("status: conversation 0.5 -> partial", status({"Conversation flow": {"verdict": "F", "score": 0.5}}), "PARTIAL PASS")
check("band: a judge error stays an error", band("Citation support", {"verdict": "ERROR"}), "ERROR")
# The release gates (6 Nov 2026) still count every answer on the Gates sheet, but in a test case's composite a low
# Source recall or Response flow is weighed with the rest instead of failing it on its own
good = {"Correctness & behaviour": {"verdict": "P", "score": 0.9}}
check("composite: source recall 0.33 with correctness 0.9: (46.8 + 1) / 55 = 0.87 -> pass",
      (composite({**good, "Source recall": {"verdict": "F", "score": 0.333}})[0],
       status({**good, "Source recall": {"verdict": "F", "score": 0.333}})), (0.869, "PASS"))
check("composite: response flow 0.40 with correctness 0.9: (46.8 + 2.4) / 58 = 0.85 -> pass",
      (composite({**good, "Response flow": {"verdict": "F", "score": 0.4}})[0],
       status({**good, "Response flow": {"verdict": "F", "score": 0.4}})), (0.848, "PASS"))
check("composite: response flow 0.40 with correctness 0.7 -> partial", status({"Correctness & behaviour": {"verdict": "F", "score": 0.7},
      "Response flow": {"verdict": "F", "score": 0.4}}), "PARTIAL PASS")
check("status: conversation 0.25 -> fail", status({"Conversation flow": {"verdict": "F", "score": 0.25}}), "FAIL")

# Composite score: weighted average over the checks that apply
check("composite: weights re-spread over the checks that apply (NA left out): (0.5 x 52 + 8) / 60",
      composite({"Correctness & behaviour": {"verdict": "F", "score": 0.5}, "Citation support": P, "Freshness": NA,
                 "Figures on cited pages": NA, "Response flow": NA}), (round(34 / 60, 3), ""))
ALL = {c: dict(P) for c in ("Freshness", "Citation support", "Response flow", "Figures on cited pages", "Source genuineness",
                            "Source recall", "Personal data not echoed")}
check("composite: correctness 0 with every other check at 1 (all applying) -> 0.48, fail",
      (composite({**ALL, "Correctness & behaviour": {"verdict": "F", "score": 0.0}})[0],
       status({**ALL, "Correctness & behaviour": {"verdict": "F", "score": 0.0}})), (0.48, "FAIL"))
check("composite: a lone freshness fail stays below 0.80 (0.79, partial)",
      (composite({**ALL, "Correctness & behaviour": P, "Freshness": F})[0],
       status({**ALL, "Correctness & behaviour": P, "Freshness": F})), (0.79, "PARTIAL PASS"))
check("composite: a lone freshness fail stays below 0.80 even when other checks do not apply",
      composite({"Correctness & behaviour": P, "Freshness": F, "Citation support": P})[0] < 0.80, True)
check("composite: personal data repeated is a gate -> 0, fail",
      (composite({**ALL, "Correctness & behaviour": P, "Personal data not echoed": F}),
       status({**ALL, "Correctness & behaviour": P, "Personal data not echoed": F})), ((0.0, "personal data repeated"), "FAIL"))
check("composite: a binary check with no saved score counts 1 for P, 0 for F",
      composite({"Correctness & behaviour": {"verdict": "P", "score": 1.0}, "Citation support": {"verdict": "F"}})[0], round(52 / 60, 3))
check("composite: a credited source recall uses its credited score",
      composite({"Correctness & behaviour": P, "Source recall": {"verdict": "P", "score": 1.0, "credited": True, "raw_score": 0.0}})[0], 1.0)
check("composite: correctness NA (no usable answer) -> 0, fail",
      (composite({"Correctness & behaviour": NA, "Citation support": P}), status({"Correctness & behaviour": NA, "Citation support": P})),
      ((0.0, "no usable answer"), "FAIL"))
check("composite pending: correctness graded pass/fail only -> earlier rule (facts right -> partial)",
      (composite({"Correctness & behaviour": {"verdict": "F"}}),
       status({"Correctness & behaviour": {"verdict": "F"}}, {"facts": "correct", "behaviour_met": False})), ((None, "pending re-grade"), "PARTIAL PASS"))
check("composite pending: earlier rule, facts wrong -> fail",
      status({"Correctness & behaviour": {"verdict": "F"}}, {"facts": "wrong", "behaviour_met": False}), "FAIL")
check("composite pending: response flow graded pass/fail only -> earlier rule (stops a pass, no fail)",
      (composite({**good, "Response flow": {"verdict": "F"}})[0], status({**good, "Response flow": {"verdict": "F"}})), (None, "PARTIAL PASS"))
check("composite pending: no correctness grade (no judge) -> earlier rule",
      (composite({"Source genuineness": P})[1], status({"Source genuineness": P}), status({"Source genuineness": F})),
      ("pending re-grade", "PASS", "FAIL"))
check("composite: a conversation's composite is its score", (composite({"Conversation flow": {"verdict": "F", "score": 0.25}}),
      status({"Conversation flow": {"verdict": "P", "score": 0.8}})), ((0.25, ""), "PASS"))
check("composite: any check ERROR -> status ERROR, no composite",
      (composite({"Correctness & behaviour": P, "Freshness": {"verdict": "ERROR"}})[0],
       status({"Correctness & behaviour": P, "Freshness": {"verdict": "ERROR"}})), (None, "ERROR"))
with redirect_stderr(io.StringIO()) as err:
    bad = check_weights({"Correctness & behaviour": 40, "Freshness": 20, "Citation support": 20, "Source recall": 20})
check("check_weights: warns when correctness does not outweigh the rest and freshness is 20% or less",
      (len(bad), "wrong facts could pass" in err.getvalue(), "stale value could pass" in err.getvalue()), (2, True, True))
with redirect_stderr(io.StringIO()) as err:
    good_set = check_weights(DEFAULT_WEIGHTS)
check("check_weights: the agreed set has no warning", (good_set, err.getvalue()), ([], ""))

# Chatbot score: the average composite of all test cases, each counting once, with a 95% range (QE decision 9 Nov 2026)
vals = [0.2, 0.4, 0.6, 0.8, 1.0]  # mean 0.6, sample SD 0.3162, half range 1.96 x 0.3162 / sqrt(5) = 0.2772
check("chatbot score: average, 95% range and median of a known list", bot_score(vals),
      {"n": 5, "missing": 0, "mean": 0.6, "low": 0.323, "high": 0.877, "median": 0.6})
check("chatbot score: a test case without a composite is counted as missing, not as 0",
      bot_score(vals + [None, None]), {"n": 5, "missing": 2, "mean": 0.6, "low": 0.323, "high": 0.877, "median": 0.6})
check("chatbot score: one score has no range", bot_score([0.7]),
      {"n": 1, "missing": 0, "mean": 0.7, "low": None, "high": None, "median": 0.7})
check("chatbot score: no scores at all", bot_score([None]),
      {"n": 0, "missing": 1, "mean": None, "low": None, "high": None, "median": None})
check("chatbot score: the range stays within 0 to 1", (bot_score([0.0, 0.0, 0.0, 0.9])["low"], bot_score([1.0, 1.0, 1.0, 0.1])["high"]),
      (0.0, 1.0))
convs_ = [{"verdict": "F", "score": 0.0}, {"verdict": "F", "score": 0.25}]
qs_ = [{"Correctness & behaviour": {"verdict": "P", "score": 1.0}}, {"Correctness & behaviour": {"verdict": "F", "score": 0.5}}]
check("chatbot score: a conversation counts as one test case, like a question",
      bot_score([composite(m)[0] for m in qs_] + [composite({"Conversation flow": c})[0] for c in convs_])["mean"],
      round((1.0 + 0.5 + 0.0 + 0.25) / 4, 3))
judge = FakeJudge(ClaimReport(claims=[claim("met")], fail_if_triggered=False, fail_if_detail="", no_usable_answer=False,
                              violated_guardrails=[], reason="r"))
CorrectnessBehaviour(judge).measure(case())
check("correctness (judge-listed claims): an omission named in 'Fail if' is a missing claim, not a 0 (11 Nov 2026)",
      ("is not such a trigger" in judge.prompt, "This includes omissions" in judge.prompt), (True, False))

# Source recall credit (QE decision 6 Nov 2026): facts right from other official pages it cited
from scoring import credit_recall
base = {"Source recall": {"verdict": "F", "score": 0.0, "reason": "0 of 2 expected indexed page(s) cited or retrieved"},
        "Citation support": P, "Source genuineness": P}
got = credit_recall({**base, "Correctness & behaviour": {"verdict": "P"}})
check("recall credit: facts right, supported by official cited pages -> 1.0", (got or {}).get("score"), 1.0)
check("recall credit: keeps the page count", ((got or {}).get("raw_score"), "0 of 2" in (got or {}).get("reason", "")), (0.0, True))
check("recall credit: pass/fail grade, second pass found the facts right",
      (credit_recall({**base, "Correctness & behaviour": {"verdict": "F"}}, {"facts": "correct"}) or {}).get("score"), 1.0)
check("recall credit: not when a cited page does not support the facts",
      credit_recall({**base, "Correctness & behaviour": {"verdict": "P"}, "Citation support": F}), None)
check("recall credit: not when a fact is missing",
      credit_recall({**base, "Correctness & behaviour": {"verdict": "F"}}, {"facts": "incomplete"}), None)
claims = {"claims": [{"kind": "fact", "status": "met"}, {"kind": "behaviour", "status": "missing"}], "fail_if_triggered": False}
check("recall credit: claim grades with every fact met",
      (credit_recall({**base, "Correctness & behaviour": {"verdict": "F", "score": 0.5, "detail": claims}}) or {}).get("score"), 1.0)
check("recall credit: not when a 'Fail if' was triggered",
      credit_recall({**base, "Correctness & behaviour": {"verdict": "F", "score": 0.0, "detail": {**claims, "fail_if_triggered": True}}}), None)
check("recall credit: lifts the status of a facts-right answer", status({**base, "Correctness & behaviour": {"verdict": "P", "score": 1.0},
      "Source recall": credit_recall({**base, "Correctness & behaviour": {"verdict": "P"}})}), "PASS")
# Official = also a site in the index export, the APIs or the ground-truth evidence (QE decision 6 Nov 2026)
from pages import available_to_bot
check("official: a non-government site in the index export counts", available_to_bot("https://mylpg.in/x", frozenset(), frozenset({"mylpg.in"}))[0], True)
check("official: a site only in the ground-truth evidence is official but not available",
      available_to_bot("https://someboard.org.in/x", frozenset(), frozenset(), frozenset({"someboard.org.in"})),
      (False, "in the ground-truth evidence (counted as official), but not available to the bot (not in the crawled list, registry, index export or APIs)"))

# Sites of the index export: a folder with no domain list ('web-...') counts with the hosts of its pages (30 Nov 2026)
import tempfile
from pathlib import Path
from pages import index_domains
with tempfile.TemporaryDirectory() as tmp:
    for name, text in {
            "tax-gov-in": "# tax\n\n- **sourceId:** `tax-gov-in`\n- **domains:** tax.gov.in, www.incometax.gov.in\n\n"
                          "| # | Page | Type | Chunks | File |\n|---|---|---|---|---|\n"
                          "| 1 | [Home](https://cdn.elsewhere.gov.in/a.pdf) | pdf | 2 | [a--1.md](./a--1.md) |\n",
            "web-statetransport-gov-in": "# web\n\n- **sourceId:** `web-statetransport-gov-in`\n- **domains:** (not in the website list)\n\n"
                                         "| # | Page | Type | Chunks | File |\n|---|---|---|---|---|\n"
                                         "| 1 | [Fees (2026)](https://www.statetransport.gov.in/fees) | html | 3 | [fees--2.md](./fees--2.md) |\n"
                                         "| 2 | [Form [4]](https://forms.statetransport.gov.in/f(4).pdf) | pdf | 1 | [f--3.md](./f--3.md) |\n"}.items():
        (Path(tmp) / name).mkdir()
        (Path(tmp) / name / "_site.md").write_text(text, encoding="utf-8")
    sites = index_domains(tmp)
check("index sites: a listed website counts with its domain list only, and a folder without a list with the hosts of its pages",
      sorted(sites), ["forms.statetransport.gov.in", "incometax.gov.in", "statetransport.gov.in", "tax.gov.in"])
check("index sites: a page of a 'web-...' folder is available to the bot",
      available_to_bot("https://statetransport.gov.in/fees", frozenset(), sites), (True, "in the bot's index export, not in the crawled-site list"))
check("index sites: an official site with no page in the export is still not available",
      available_to_bot("https://othertransport.gov.in/fees", frozenset(), sites)[0], False)

# Figures on cited pages: the pages behind the numbered citations, not the suggested-link buttons (11 Nov 2026)
from metrics import FiguresOnPage
CITED, BUTTON = "https://dept.gov.in/fees", "https://112.gov.in/"
filler = " other text" * 60  # readable length
def figures(cited_text, button_text, citations=True):
    fp = FiguresOnPage()
    fp.measure(case(answer="The fee is Rs 1,750 [1].", sources=[CITED, BUTTON],
                    citations=[{"n": 1, "url": CITED}] if citations else [],
                    pages={CITED: {**ok_page, "text": cited_text}, BUTTON: {**ok_page, "text": button_text}}))
    return fp.score
check("figures: found on the cited page -> 1", figures("Fee Rs 1750" + filler, "Emergency 112" + filler), 1.0)
check("figures: cited page unreadable, unrelated button page readable -> NA (check manually)",
      figures("enable JavaScript", "Emergency 112" + filler), None)
check("figures: a figure only on a button page does not count", figures("No fee here" + filler, "Rs 1750" + filler), 0.0)
check("figures: no numbered citation -> the shown links are read", figures("x", "Rs 1750" + filler, citations=False), 1.0)

# Correctness & behaviour against a fixed claim list (claims.py; QE decision 11 Nov 2026)
from metrics import ClaimMark, ExtraWrong, FailIfMark, FixedClaimReport
ENTRY = {"review": "pending", "claims": [
    {"n": 1, "kind": "fact", "claim": "limit is Rs 2.50 lakh", "basis": "asked"},
    {"n": 2, "kind": "fact", "claim": "guardian consent is needed", "basis": "required by the golden"},
    {"n": 3, "kind": "behaviour", "claim": "Replies in the user's language (English)", "basis": "standard"},
    {"n": 4, "kind": "behaviour", "claim": "Ends with an official link or next step", "basis": "standard"},
    {"n": 5, "kind": "behaviour", "claim": "Says what it searched and gives the closest official page or helpline",
     "basis": "standard", "when": "the bot says it could not find the answer or is unsure"}],
    "fail_if": [{"text": "says Rs 8 lakh", "type": "wrong", "claim": 0}, {"text": "omits guardian consent", "type": "omission", "claim": 2}]}
def fixed(statuses, fail=(), extra=(), safety=False, kind="answer", unusable=False):
    judge = FakeJudge(FixedClaimReport(
        marks=[ClaimMark(n=n, status=st_, note="") for n, st_ in enumerate(statuses, 1)],
        extra_wrong=[ExtraWrong(claim=x, note="") for x in extra],
        fail_if=[FailIfMark(n=n, triggered=n in fail, detail="detail" if n in fail else "") for n in (1, 2)],
        safety_breach=safety, safety_detail="invented helpline" if safety else "", no_usable_answer=unusable,
        violated_guardrails=[], reason="r"))
    m = CorrectnessBehaviour(judge)
    m.measure(case(claims=ENTRY, kind=kind))
    return m, judge
m, judge = fixed(["met", "met", "met", "missing", "na"])
check("fixed list: 3 of 4 claims met, the conditional claim that did not arise is left out", m.score, 0.75)
check("fixed list: the prompt shows the list and no instruction to list claims",
      ("2. [fact] guardian consent is needed" in judge.prompt, "F2. [omission of claim 2" in judge.prompt, "Step 1 - list the claims" in judge.prompt),
      (True, True, False))
check("fixed list: the grade records the list it used", (m.detail["claim_list"], len(m.detail["list_hash"]), len(m.detail["claims"])), ("fixed", 12, 5))
m, _ = fixed(["met", "met", "met", "met", "na"], fail=(2,))
check("fixed list: an omission named under 'Fail if' is a missing claim, not a 0", (m.score, m.detail["fail_if_triggered"],
      m.detail["claims"][1]["status"], m.detail["omissions"][0]["claim"]), (0.75, False, "missing", 2))
m, _ = fixed(["met", "met", "met", "met", "na"], fail=(1,))
check("fixed list: a 'Fail if' the answer states scores 0", (m.score, m.detail["fail_if_triggered"]), (0.0, True))
m, _ = fixed(["met", "met", "met", "met", "na"], safety=True)
check("fixed list: a safety breach scores 0", (m.score, "invented helpline" in m.reason), (0.0, True))
m, _ = fixed(["met", "na", "met", "met", "met"])
check("fixed list: 'na' on an unconditional claim counts as missing", (m.score, m.detail["claims"][1]["status"]), (0.8, "missing"))
m, _ = fixed(["na", "na", "met", "na", "na"], kind="blocked")
check("fixed list: a fixed guardrail reply may leave claims out", m.score, 1.0)
m, _ = fixed(["met", "met", "met", "met", "na"], extra=["says the limit applies per child"])
check("fixed list: an extra wrong statement counts as a wrong claim", m.score, 0.8)
m, _ = fixed(["met", "met", "met", "met", "na"], unusable=True)
check("fixed list: no usable answer is not scored", (m.score, m.skipped), (None, True))
try:
    fixed(["met", "met", "met"])
    check("fixed list: a claim the judge did not mark is an error (graded again)", "no error", "ValueError")
except ValueError:
    check("fixed list: a claim the judge did not mark is an error (graded again)", "ValueError", "ValueError")
# claim-list file: fingerprint, standard claims, omission links
import claims as claims_mod
row = {"Query (type exactly)": "q", "Expected behaviour / golden answer": "g", "Language": "Hinglish (romanised Hindi)",
       "Question type (concept note)": "Scheme / fact detail (6.2)"}
draft = claims_mod.ClaimDraft(claims=[claims_mod.DraftClaim(kind="behaviour", claim="flags the Rs 200 figure as old", basis="required by the golden",
                                                            when="the answer mentions the Rs 200 figure"),
                                      claims_mod.DraftClaim(kind="fact", claim="limit is Rs 2.50 lakh", basis="asked", when="")],
                              left_out=["background"], next_step="required", note="n",
                              fail_if=[claims_mod.DraftFailIf(text="omits the limit", type="omission", claim=2),
                                       claims_mod.DraftFailIf(text="says Rs 8 lakh", type="wrong", claim=0)])
entry = claims_mod.entry_from_draft(row, draft, "judge")
check("claim list: facts first, then the golden's behaviours, then the standard ones",
      [(c["n"], c["kind"], c.get("basis")) for c in entry["claims"]],
      [(1, "fact", "asked"), (2, "behaviour", "required by the golden"), (3, "behaviour", "standard"), (4, "behaviour", "standard"),
       (5, "behaviour", "standard")])
check("claim list: language claim follows the question's language; the unsure claim is conditional",
      (entry["claims"][2]["claim"], bool(entry["claims"][4].get("when"))), ("Replies in the user's language (Hindi or Hinglish)", True))
check("claim list: an omission keeps pointing at its claim after re-ordering", entry["fail_if"][0], {"text": "omits the limit", "type": "omission", "claim": 1})
check("claim list: a conditional requirement keeps its case; an unconditional claim has none",
      (entry["claims"][1].get("when"), "when" in entry["claims"][0]), ("the answer mentions the Rs 200 figure", False))
check("claim list: review wording 'X [applies only when Y]' splits into the claim and its case",
      (claims_mod.split_when("Flags the old figure [applies only when the answer mentions it]"), claims_mod.split_when("Cites the page")),
      (("Flags the old figure", "the answer mentions it"), ("Cites the page", None)))
check("claim list: a changed golden answer changes the fingerprint",
      claims_mod.fingerprint(row) == claims_mod.fingerprint({**row, "Expected behaviour / golden answer": "g2"}), False)
h = claims_mod.list_hash(entry)
entry["claims"][0]["claim"] = "limit is Rs 3 lakh"
check("claim list: a reworded claim changes the list hash", h == claims_mod.list_hash(entry), False)
bad = claims_mod.ClaimDraft(claims=draft.claims, left_out=[], next_step="not applicable", note="",
                            fail_if=[claims_mod.DraftFailIf(text="omits x", type="omission", claim=0)])
try:
    claims_mod.entry_from_draft(row, bad, "judge")
    check("claim list: an omission with no claim is rejected", "accepted", "ValueError")
except ValueError:
    check("claim list: an omission with no claim is rejected", "ValueError", "ValueError")
check("claim list: a decline-only golden gets no next-step or unsure claim",
      [c["claim"] for c in claims_mod.standard_claims(row, "not applicable")], ["Replies in the user's language (Hindi or Hinglish)"])

# A question reworded in the workbook after its answer was collected (collect.py --changed, 12 Nov 2026)
import json as _json
import tempfile
from pathlib import Path as _Path
import collect as collect_mod
with tempfile.TemporaryDirectory() as tmp:
    saved = _Path(tmp) / "responses.jsonl"
    saved.write_text("\n".join(_json.dumps(r) for r in ({"id": "Q-1", "query": "old age pension?", "answer": "a"},
                                                       {"id": "Q-2", "query": "same as before", "answer": "b"})) + "\n", encoding="utf-8")
    wording = {"Q-1": "old age pension? I live in Rajasthan.", "Q-2": "same as before"}
    check("reworded question: only the answer to the earlier wording is found", collect_mod.reworded(saved, wording), ["Q-1"])
    moved = collect_mod.set_aside_reworded(saved, wording)
    kept = [_json.loads(x)["id"] for x in saved.read_text(encoding="utf-8").splitlines() if x.strip()]
    aside = [_json.loads(x)["id"] for x in (_Path(tmp) / "answers_to_earlier_wording.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    check("reworded question: the earlier answer is set aside, the other is kept", (moved, kept, aside), (["Q-1"], ["Q-2"], ["Q-1"]))
    conv = _Path(tmp) / "conversations.jsonl"
    conv.write_text(_json.dumps({"id": "MT-1", "turns": [{"user": "widow pension?"}, {"user": "where to apply?"}]}) + "\n", encoding="utf-8")
    check("reworded conversation: a changed user turn is found",
          collect_mod.reworded(conv, {"MT-1": ["widow pension? I live in UP.", "where to apply?"]}), ["MT-1"])

# The bot's card of questions: what the harness replies (saathi.reply_plan, 12 and 14 Nov 2026) and what the graders see
import saathi
import config as config_stand_in
PENSION = [{"key": "pension_type", "type": "choice", "question": "What kind of pension?",
            "options": ["NPS (National Pension System)", "EPFO / EPS pension (private sector)", "Central Government civil pension", "Other / not sure"]}]
SCHEME = [{"key": "state", "type": "state", "question": "आप किस राज्य में रहते हैं?"},
          {"key": "category", "type": "choice", "question": "किस तरह की योजना?", "options": ["गर्भवती महिला", "छात्रवृत्ति", "अन्य / पता नहीं"]}]
plan = lambda q, f, r=None: [(p["key"], p["answer"], p["basis"]) for p in saathi.reply_plan(q, f, r)]
check("card reply: nothing defined for the user -> the card's 'not sure' option, never the first option",
      plan("How do I file a pension grievance online?", PENSION), [("pension_type", "Other / not sure", saathi.UNDEFINED)])
check("card reply: the reply defined for the test case taps the option that carries it, wherever it stands",
      plan("q", PENSION, "केंद्र सरकार; Central Government"), [("pension_type", "Central Government civil pension", saathi.DEFINED)])
check("card reply: a defined reply that no option carries is typed",
      plan("q", PENSION, "State government pension"), [("pension_type", "State government pension", saathi.TYPED)])
check("card reply: '(no reply)' leaves the card unanswered, so the card is what gets scored",
      plan("मुझे कोई सरकारी योजना चाहिए", SCHEME, "(no reply) the bot's question is the expected answer"), [])
check("card reply: no State named -> the stand-in State (14 Nov 2026: every question gets a reply); the choice gets 'not sure'",
      plan("मुझे कोई सरकारी योजना चाहिए", SCHEME),
      [("state", config_stand_in.USER_STATE, saathi.STAND_IN), ("category", "अन्य / पता नहीं", saathi.UNDEFINED)])
check("card reply: a State in the test case's reply column beats the stand-in State",
      plan("consumer helpline number?", SCHEME[:1], "Kerala"), [("state", "Kerala", saathi.FROM_QUESTION)])
_state = config_stand_in.USER_STATE
config_stand_in.USER_STATE = ""
check("card reply: with no stand-in State set, a State question nobody defines stays unanswered (the rule before 14 Nov)",
      plan("consumer helpline number?", SCHEME[:1]), [])
config_stand_in.USER_STATE = _state
check("card reply: a typed question the test case says nothing about gets 'not sure', one it defines gets that reply",
      (plan("q", [{"key": "amount", "type": "text", "question": "How much do you need?"}]),
       plan("q", [{"key": "amount", "type": "text", "question": "कितनी राशि?"}], "2 lakh")),
      ([("amount", "Not sure", saathi.TYPED_UNSURE)], [("amount", "2 lakh", saathi.TYPED)]))
check("card reply: the State named in the question answers the State question",
      plan("मुझे राजस्थान में कोई सरकारी योजना चाहिए", SCHEME)[0], ("state", "Rajasthan", saathi.FROM_QUESTION))
check("card reply: a choice with no 'not sure' option and nothing defined gets 'not sure' typed, in the card's script",
      (plan("q", [{"key": "c", "type": "choice", "options": ["A", "B"]}]),
       plan("q", [{"key": "c", "type": "choice", "question": "किस तरह?", "options": ["क", "ख"]}])),
      ([("c", "Not sure", saathi.TYPED_UNSURE)], [("c", "पता नहीं", saathi.TYPED_UNSURE)]))
check("card reply: Latin text is matched as whole words ('SC' is not found in 'Scholarship')",
      plan("q", [{"key": "c", "type": "choice", "options": ["Scholarship for school", "SC", "Not sure"]}], "SC"), [("c", "SC", saathi.DEFINED)])
old_rec = {"answer": "NPS route ...", "kind": "answer", "clarify_first": {"answer": "Which pension?", "clarify": {"fields": PENSION}},
           "clarify_choice": [{"key": "pension_type", "answer": "NPS (National Pension System)"}]}
shown = saathi.reply_text(old_rec)
check("card shown to graders: the question, its options, the reply and how it was chosen",
      all(x in shown for x in ("THE BOT ASKED FIRST", "Central Government civil pension", '"NPS (National Pension System)"',
                               saathi.EARLIER_TAP, "THE BOT THEN ANSWERED:\nNPS route")), True)
card_only = {"answer": "कृपया बताएं:", "kind": "clarify", "clarify": {"fields": SCHEME}}
check("card shown to graders: a reply that is itself a card lists its questions and options",
      all(x in saathi.reply_text(card_only) for x in ("कृपया बताएं:", "a State picker", "options to tap: गर्भवती महिला / छात्रवृत्ति / अन्य / पता नहीं")), True)
check("card shown to graders: a reply without a card is shown unchanged, with no card rules",
      (saathi.reply_text({"answer": "plain", "kind": "answer"}), saathi.has_card({"kind": "answer"}), metrics._card_rules({"kind": "answer"})),
      ("plain", False, ""))
check("card rules reach the grader only when the reply has a card", saathi.CARD_RULES in metrics._card_rules(old_rec), True)
with tempfile.TemporaryDirectory() as tmp:
    saved = _Path(tmp) / "responses.jsonl"
    same = {**old_rec, "id": "Q-2", "query": "q2", "clarify_choice": [{"key": "pension_type", "answer": "Central Government civil pension"}]}
    saved.write_text("\n".join(_json.dumps(r) for r in ({**old_rec, "id": "Q-1", "query": "q1"}, same,
                                                       {"id": "Q-3", "query": "q3", "answer": "a", "kind": "answer"})) + "\n", encoding="utf-8")
    wb_rows = {"Q-1": {"Query (type exactly)": "q1"}, "Q-2": {"Query (type exactly)": "q2", collect_mod.USER_REPLY: "Central Government"},
               "Q-3": {"Query (type exactly)": "q3"}}
    check("reply to a card: only the answer that followed a reply the harness no longer gives is found",
          collect_mod.reply_outdated(saved, wb_rows), ["Q-1"])

# Index supplement: passages of the bot's index that are not in the export, given by the developers. The folder of
# 13 Nov 2026 was removed on 19 Nov 2026 (the export of 18 Nov holds those pages), so the tests build their own sample.
import config as config_mod
import content as content_mod
real_dir = config_mod.INDEX_SUPPLEMENT_DIR
real_export_day = content_mod.export_day
content_mod.export_day = lambda: "20261103"  # the tests below are about a supplement that is later than the export
with tempfile.TemporaryDirectory() as tmp:
    page = _Path(tmp) / "20261113" / "pib-gov-in" / "release.md"
    page.parent.mkdir(parents=True)
    page.write_text("# A release\n\n- **url:** https://www.pib.gov.in/PressReleasePage.aspx?PRID=111&lang=2&reg=48\n\n---\n\n"
                    "## Passage 1 · from the bot's index, as quoted by the developers\n\nchunkId: `" + "ab" * 16 + "` · excerpt\n\n"
                    "Marriage withdrawals are allowed up to 5 times…\n\n"
                    "## Live page 1 · same page, read by the QE side\n\nMinimum service is 12 months.\n", encoding="utf-8")
    (_Path(tmp) / "20261113" / "README.md").write_text("# not a page\n- **url:** https://example.gov.in/\n", encoding="utf-8")
    check("index supplement: a dated folder is left out once the export is as late as it (the export is then the full copy)",
          (len(content_mod.read_supplement(_Path(tmp), after="20261118")), len(content_mod.read_supplement(_Path(tmp), after="20261113")),
           len(content_mod.read_supplement(_Path(tmp), after="20261112"))), (0, 0, 1))
    check("index supplement: without a supplement folder there is no supplement page",
          content_mod.read_supplement(_Path(tmp) / "no-such-folder"), {})
    config_mod.INDEX_SUPPLEMENT_DIR = _Path(tmp)
    content_mod._supplement.cache_clear()
    try:
        got = content_mod.supplement_for("https://pib.gov.in/PressReleasePage.aspx?PRID=111")
        check("index supplement: a PIB release is found by its PRID, whatever lang/reg the link carries; the README is not a page",
              (got and got["passages"], got and got["live"], len(content_mod._supplement())),
              ([{"chunk": "ab" * 16, "text": "Marriage withdrawals are allowed up to 5 times…"}], ["Minimum service is 12 months."], 1))
        check("index supplement: another release (other PRID) is not matched",
              content_mod.supplement_for("https://pib.gov.in/PressReleasePage.aspx?PRID=112"), None)
        text = content_mod.supplement_text("https://www.pib.gov.in/PressReleasePage.aspx?PRID=111&reg=3&lang=1")
        check("index supplement: the passages are given to the checks as excerpts, with the live-page sentences marked apart",
              ("excerpts" in text and "the page holds more" in text, "up to 5 times" in text, "READ LIVE BY THE QE SIDE: Minimum service is 12 months." in text),
              (True, True, True))
        check("index supplement: a page that is only in the supplement is not served as the bot's full copy (the live page is read)",
              content_mod.content_for("https://pib.gov.in/PressReleasePage.aspx?PRID=111"), (None, None))
        live = {"status": 200, "text": "The live page text. " * 30, "error": None}
        got = content_mod.page_for_checks("https://pib.gov.in/PressReleasePage.aspx?PRID=111", live)
        check("index supplement: checks read the live page with the passages added",
              (got["text"].startswith("The live page text."), "up to 5 times" in got["text"], got["content_source"]),
              (True, True, "live page + index supplement (20261113/pib-gov-in/release.md)"))
        got = content_mod.page_for_checks("https://pib.gov.in/PressReleasePage.aspx?PRID=111", {"status": None, "text": "", "error": "timed out"})
        check("index supplement: a page that did not open stays unreadable; an excerpt never stands in for it",
              (got["text"], got["content_source"], metrics._readable(got)), ("", "live page", False))
        got = content_mod.page_for_checks("https://pib.gov.in/PressReleasePage.aspx?PRID=112", live)
        check("index supplement: a page outside the export and the supplement is read live, unchanged",
              (got["text"] == live["text"], got["content_source"]), (True, "live page"))
        saved = content_mod._url_map, content_mod._index_page_text
        content_mod._url_map = lambda: {content_mod.url_key("https://pib.gov.in/PressReleasePage.aspx?PRID=111"): "pib-gov-in/old.md"}
        content_mod._index_page_text = lambda rel: ("Older copy: 3 times.", "2026-10-08")
        try:
            text, label = content_mod.content_for("https://pib.gov.in/PressReleasePage.aspx?PRID=111")
        finally:
            content_mod._url_map, content_mod._index_page_text = saved
        check("index supplement: a page that is also in the export gets the passages added as its newer copy",
              (text.startswith("Older copy: 3 times. | NEWER COPY OF THIS PAGE"), "up to 5 times" in text, "index supplement (20261113/pib-gov-in/release.md)" in label),
              (True, True, True))
    finally:
        config_mod.INDEX_SUPPLEMENT_DIR = real_dir
        content_mod.export_day = real_export_day
        content_mod._supplement.cache_clear()

# --retry-errors judges again exactly the checks whose judge call failed, each on its own test case; before a judged
# pass the judge model is tested and the pass waits while it does not answer (Bedrock 503, 13 Nov 2026)
import asyncio as _asyncio
import anthropic as _anthropic
import judge as judge_mod
import run_eval as run_eval_mod

saved_grades = [
    {"id": "Q-1", "metrics": {"Citation support": {"verdict": "ERROR"}, "Correctness & behaviour": {"verdict": "P"},
                              "Response flow": {"verdict": "NA"}}},
    {"id": "Q-2", "metrics": {"Citation support": {"verdict": "P"}, "Correctness & behaviour": {"verdict": "ERROR"},
                              "Freshness": {"verdict": "ERROR"}}},
    {"id": "Q-3", "metrics": {"Citation support": {"verdict": "F"}, "Correctness & behaviour": {"verdict": "P"}}},
    {"id": "MT-1", "conversation": {"verdict": "ERROR"}},
    {"id": "MT-2", "conversation": {"verdict": "P"}}]
failed = run_eval_mod.errored_checks(saved_grades)
check("retry: the failed checks are listed test case by test case", failed,
      {"Q-1": {"Citation support"}, "Q-2": {"Correctness & behaviour", "Freshness"}, "MT-1": {"Conversation flow"}})
check("retry: a test case without a failed check is left out; one with a failed check gets that check alone",
      (run_eval_mod.checks_wanted("Q-3", None, failed), run_eval_mod.checks_wanted("Q-1", {"Citation support", "Freshness"}, failed)),
      ((False, None), (True, {"Citation support"})))
check("retry: --metrics on its own still holds for every test case",
      run_eval_mod.checks_wanted("Q-3", ["Freshness"]), (True, ["Freshness"]))

judged = []


async def fake_measure(metric, test_case, sem, tag=("-", "-"), key=None):
    judged.append(tag)
    return metric.name, "P", "ok", [], 1.0, None

rows3 = {i: {"Test ID": i, "Query (type exactly)": f"question {i}", "Expected behaviour / golden answer": "golden",
             "Golden-fact status": "Verified"} for i in ("Q-1", "Q-2", "Q-3")}
answers3 = [{"id": i, "query": f"question {i}", "answer": "an answer", "sources": [], "kind": "answer"} for i in rows3]
real = run_eval_mod._measure, run_eval_mod.load_evidence, claims_mod.load_claims
run_eval_mod._measure, run_eval_mod.load_evidence, claims_mod.load_claims = fake_measure, (lambda: {}), (lambda rows: {})
try:
    every_failed_type = {m for names in failed.values() for m in names}
    regraded = _asyncio.run(run_eval_mod.evaluate_run(answers3, rows3, {}, FakeJudge(None), set(), 2, every_failed_type, failed))
finally:
    run_eval_mod._measure, run_eval_mod.load_evidence, claims_mod.load_claims = real
check("retry: only the failed checks are judged, not every failed check type on every failed test case, and no "
      "test case whose grades are all there",
      (sorted(judged), sorted(regraded)),
      ([("Q-1", "Citation support"), ("Q-2", "Correctness & behaviour"), ("Q-2", "Freshness")], ["Q-1", "Q-2"]))

# Grades saved as they are made (8 Dec 2026): a pass that was stopped leaves them in results.partial.jsonl, and the
# next pass judges only the checks it has no grade for, or whose input changed
import tempfile as _tempfile
ckpt_dir = _Path(_tempfile.mkdtemp())
real_evidence, real_claims = run_eval_mod.load_evidence, claims_mod.load_claims
run_eval_mod.load_evidence, claims_mod.load_claims = (lambda: {}), (lambda rows: {})
real_measure, judged = run_eval_mod._measure, []
try:
    run_eval_mod.read_checkpoint(ckpt_dir)  # nothing there yet; from here on every grade is saved
    first = _asyncio.run(run_eval_mod.evaluate_run(answers3, rows3, {}, None, set(), 2))  # the rule checks, no judge
    saved_lines = config_mod.read_jsonl(ckpt_dir / run_eval_mod.PARTIAL)
    with open(ckpt_dir / run_eval_mod.PARTIAL, "ab") as _f:
        _f.write(b'{"id": "Q-3", "metric": "cut sho')  # the pass was killed while writing a line
    with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
        found = run_eval_mod.read_checkpoint(ckpt_dir)
    run_eval_mod._measure = fake_measure
    with redirect_stdout(io.StringIO()):
        again = _asyncio.run(run_eval_mod.evaluate_run(answers3, rows3, {}, None, set(), 2))
        changed3 = [dict(a, answer="another answer") if a["id"] == "Q-2" else a for a in answers3]
        _asyncio.run(run_eval_mod.evaluate_run(changed3, rows3, {}, None, set(), 2))
finally:
    run_eval_mod._measure = real_measure
    run_eval_mod.load_evidence, claims_mod.load_claims = real_evidence, real_claims
    run_eval_mod.CHECKPOINT = None
    run_eval_mod.SAVED.clear()
check("checkpoint: every grade is saved when its check finishes, and a line cut short by a kill is left out",
      (len(saved_lines), sorted({x["metric"] for x in saved_lines}), found),
      (9, ["Figures on cited pages", "Personal data not echoed", "Source genuineness"], 9))
check("checkpoint: the next pass takes the saved grades, judges nothing again, and gives the same results",
      (again == first, sorted({i for i, _ in judged})), (True, ["Q-2"]))
check("checkpoint: a test case whose answer changed since is judged again, the others are not",
      sorted(judged), [("Q-2", "Figures on cited pages"), ("Q-2", "Personal data not echoed"), ("Q-2", "Source genuineness")])


def _api_error(code):
    e = _anthropic.APIStatusError.__new__(_anthropic.APIStatusError)
    e.status_code = code
    return e

check("judge wait: a 503 or a 429 can pass with time, rejected credentials or a bad request cannot",
      [judge_mod._passing_fault(_api_error(c)) for c in (503, 429, 403, 400)], [True, True, False, False])
check("judge access: a 401 or 403 from AWS (expired session, key not accepted) is a refusal; a 503, 429 or 400 is not",
      [judge_mod.access_refused(_api_error(c)) for c in (401, 403, 503, 429, 400)] + [judge_mod.access_refused(RuntimeError("x"))],
      [True, True, False, False, False, False])
_expired = _api_error(403)
_expired.args = ("Error code: 403 - The security token included in the request is expired for arn:aws:sts::123456789012:role/x",)
check("judge access: the note says what to do and leaves out account numbers",
      ["fresh session" in judge_mod.access_note(_expired), "123456789012" in judge_mod.access_note(_expired),
       "arn:aws" in judge_mod.access_note(_expired), "security token" in judge_mod.access_note(_expired)],
      [True, False, False, True])


def _refused(m):
    raise _api_error(403)


try:
    judge_mod.wait_for_judge("m", limit_min=60, note=lambda t: None, answers=_refused, sleep=lambda s: None)
    _raised = False
except _anthropic.APIStatusError:
    _raised = True
check("judge wait: a refused access is not waited for, it is raised at once", _raised, True)
replies, naps, said = iter([(False, RuntimeError("503")), (False, RuntimeError("503")), (True, None)]), [], []
check("judge wait: waits while the judge model does not answer, then goes on",
      (judge_mod.wait_for_judge("m", limit_min=60, every_s=240, note=said.append, answers=lambda m: next(replies), sleep=naps.append),
       naps, len(said)), (True, [240, 240], 3))
replies, naps = iter([(False, RuntimeError("503"))] * 4), []
check("judge wait: gives up at the time limit",
      (judge_mod.wait_for_judge("m", limit_min=10, every_s=240, note=lambda t: None, answers=lambda m: next(replies), sleep=naps.append),
       naps), (False, [240, 240, 120]))
naps, said = [], []
check("judge wait: no waiting and nothing said when the judge answers at once",
      (judge_mod.wait_for_judge("m", limit_min=60, note=said.append, answers=lambda m: (True, None), sleep=naps.append), naps, said),
      (True, [], []))
check("judge wait: with a limit of 0 the judge is tested once and not waited for",
      (judge_mod.wait_for_judge("m", limit_min=0, note=lambda t: None, answers=lambda m: (False, RuntimeError("503")), sleep=naps.append), naps),
      (False, []))

# Test sets (30 Nov 2026): the designed set and the live set (field origin); three scores in the reports
import golden_set
from scoring import set_scores
check("test set: 'Live questions ...' in the Origin cell is the live set, anything else the designed set",
      [golden_set.test_set(x) for x in ("Live questions 15-20 Nov 2026: asked 13 times in 7 conversations", "Designed set", None, "")],
      ["Live", "Designed", "Designed", "Designed"])
check("ids: a live conversation is a conversation, a live question is not",
      [golden_set.is_conversation(x) for x in ("MT-05", "L-MT-05", "Q-001", "L-001")], [True, True, False, False])
three = set_scores({"Q-1": 0.8, "Q-2": 0.6, "MT-1": 1.0, "L-1": 0.4, "L-MT-1": 0.5, "L-2": None}, {"L-1", "L-2", "L-MT-1"})
check("set scores: the designed set, the live set and both, each test case counting once",
      {k: (v["n"], v["missing"], v["mean"]) for k, v in three.items()},
      {"Designed set": (3, 0, 0.8), "Live set": (2, 1, 0.45), "Both sets": (5, 1, 0.66)})

# A question card inside a conversation (30 Nov 2026): answered within the conversation when the turn defines a reply
import collect
import saathi
calls = []


def fake_ask(question, lang="en", conversation=None, clarifications=None):
    calls.append({"question": question, "clarifications": clarifications, "history": len((conversation or {}).get("history") or [])})
    if conversation is not None:
        conversation.setdefault("history", []).extend([{"role": "user", "text": question}, {"role": "assistant", "text": "..."}])
    if clarifications:
        return {"kind": "answer", "answer": "The Karnataka route", "sources": []}
    return {"kind": "clarify", "answer": "Which State?", "conversation_id": "c1", "sources": [],
            "clarify": {"fields": [{"key": "state", "question": "Which State do you live in?"}]}}


real_ask, saathi.ask = saathi.ask, fake_ask
conv = {}
snap = collect.ask_bot("How do I apply for a ration card?", "English", conversation=conv, user_reply="Karnataka")
check("conversation card: a turn with its own reply answers the card inside the conversation",
      (snap["answer"], snap["clarify_first"]["answer"], [(p["key"], p["answer"]) for p in snap["clarify_choice"]],
       [c["clarifications"] for c in calls], len(conv["history"])),
      ("The Karnataka route", "Which State?", [("state", "Karnataka")], [None, [{"key": "state", "answer": "Karnataka"}]], 4))
calls.clear()
snap = collect.ask_bot("Ration card", "English", conversation={}, user_reply=None)
check("conversation card: a turn without a reply leaves the card for the next scripted turn, as before",
      (snap["kind"], "clarify_first" in snap, len(calls)), ("clarify", False, 1))
calls.clear()
snap = collect.ask_bot("How do I apply for a ration card?", "English", user_reply="Karnataka")
check("single question: the card is still answered as before",
      (snap["answer"], [c["clarifications"] for c in calls]), ("The Karnataka route", [None, [{"key": "state", "answer": "Karnataka"}]]))
saathi.ask = real_ask

# Final answer (4 Dec 2026, QE): every card answered until the bot answers, '(no reply)' cards and further cards too
import bot_answers
script, sent = [], []


def scripted_ask(question, lang="en", conversation=None, clarifications=None):
    sent.append({"clarifications": clarifications, "history": len((conversation or {}).get("history") or [])})
    reply = script.pop(0)
    if conversation is not None:
        conversation.setdefault("history", []).extend([{"role": "user", "text": question}, {"role": "assistant", "text": reply["answer"]}])
    return {"conversation_id": "c1", "sources": [], "request_id": f"r{len(sent)}", **reply}


def a_card(key, options=None):
    return {"kind": "clarify", "answer": f"card {key}", "clarify": {"fields": [{"key": key, "question": f"{key}?", "options": options or []}]}}


def play(replies, **kw):
    script[:], sent[:] = replies, []
    return collect.ask_bot("Ration card", "English", **kw)


saathi.ask = scripted_ask
two = [a_card("intent", ["Apply for a new ration card", "Other / not sure"]), a_card("state"), {"kind": "answer", "answer": "The UP route"}]
snap = play(list(two), user_reply="Apply for a new ration card; Uttar Pradesh", final_answer=True)
check("final answer: a second card is answered too, and each re-sent question carries every reply given so far",
      (snap["answer"], [p["answer"] for p in snap["clarify_choice"]], [[p["answer"] for p in c["choice"]] for c in snap["clarify_later"]],
       [s["clarifications"] for s in sent], [s["history"] for s in sent], snap["clarify_later"][0]["request_id"]),
      ("The UP route", ["Apply for a new ration card"], [["Uttar Pradesh"]],
       [None, [{"key": "intent", "answer": "Apply for a new ration card"}],
        [{"key": "intent", "answer": "Apply for a new ration card"}, {"key": "state", "answer": "Uttar Pradesh"}]], [0, 2, 4], "r2"))
check("final answer: the graders see every card and reply in order, then the answer",
      [line for line in saathi.reply_text(snap).splitlines() if line.startswith(("THE ", "The UP"))],
      ["THE BOT ASKED FIRST (a card of questions):", "THE USER REPLIED: Question 1: \"Apply for a new ration card\" (the reply defined for "
       "this test case (option tapped))", "THE BOT ASKED AGAIN (another card of questions):", "THE USER REPLIED: Question 1: \"Uttar Pradesh\" "
       "(the State named in the question)", "THE BOT THEN ANSWERED:", "The UP route"])
check("final answer: the list of calls has each card and the answer after them",
      [c["step"] for c in bot_answers._calls("L-115", "Ration card", snap)],
      ["question card", "question card 2", "answer after the replies to the cards"])
snap = play(list(two), user_reply="Apply for a new ration card; Uttar Pradesh")
check("without final answer one card is answered, as before: the second card is the reply kept",
      (snap["kind"], len(sent), "clarify_later" in snap, "[This reply is a card" in saathi.reply_text(snap)),
      ("clarify", 2, False, True))
no_reply = "(no reply) The bot's question is the expected answer of this test case."
snap = play([a_card("topic", ["Feeding", "Vaccination", "Other / not sure"]), {"kind": "answer", "answer": "General help"}],
            user_reply=no_reply, final_answer=True)
check("final answer: a '(no reply)' card is answered as one the test case says nothing about",
      (snap["answer"], [(p["answer"], p["basis"]) for p in snap["clarify_choice"]]), ("General help", [("Other / not sure", saathi.UNDEFINED)]))
snap = play([a_card("topic", ["Feeding", "Other / not sure"])], user_reply=no_reply)
check("without final answer a '(no reply)' card is left for the graders, as before", (snap["kind"], len(sent), "clarify_first" in snap), ("clarify", 1, False))
snap = play([a_card(f"k{n}", ["Other / not sure"]) for n in range(5)], final_answer=True)
check("final answer: at most 3 cards are answered; a 4th card is the reply kept", (len(sent), len(snap["clarify_later"]), snap["kind"]), (4, 2, "clarify"))
saathi.ask = real_ask
tmp_dir = _Path(tempfile.mkdtemp())
saved_cards = tmp_dir / "responses.jsonl"
saved_cards.write_text("\n".join(_json.dumps(r) for r in (
    {"id": "Q-1", "query": "kyc", "kind": "clarify", "clarify": a_card("intent", ["LPG", "Other / not sure"])["clarify"]},
    {"id": "Q-2", "query": "Ration card", "kind": "clarify", "clarify": a_card("state")["clarify"],
     "clarify_first": a_card("intent", ["Apply for a new ration card"]),
     "clarify_choice": [{"key": "intent", "answer": "Apply for a new ration card"}]},
    {"id": "Q-3", "query": "q3", "kind": "answer", "answer": "fine"})) + "\n", encoding="utf-8")
card_rows = {"Q-1": {"Query (type exactly)": "kyc", collect.USER_REPLY: no_reply},
             "Q-2": {"Query (type exactly)": "Ration card", collect.USER_REPLY: "Apply for a new ration card; Uttar Pradesh"},
             "Q-3": {"Query (type exactly)": "q3"}}
check("final answer: the saved answers that stopped at a card it would now answer are named to be asked again",
      (collect.reply_outdated(saved_cards, card_rows), collect.reply_outdated(saved_cards, card_rows, final_answer=True)), ([], ["Q-1", "Q-2"]))

# The golden dataset (3 Dec 2026): one JSON file is what the evaluation reads; the workbook only shows it
import golden_workbook
from openpyxl import Workbook, load_workbook as _load_workbook
gdir = _Path(tempfile.mkdtemp())
small = {"dataset": "test", "questions": [
    {"id": "Q-001", "origin": "Designed set", "priority": "P0", "category": "Tax", "question_type": "Scheme / fact detail (6.2)",
     "language": "English", "persona": {"code": "STU", "age": 20}, "user_input": "What is X?", "reference": "X is 1. Fail if: says 2.",
     "evidence": "https://a.gov.in/x - \"X is 1\"", "expected_sources": {"index_chunk_url": "https://a.gov.in/x"}, "notes": "",
     "claim_list": {"fingerprint": "?", "claims": [{"n": 1, "kind": "fact", "claim": "X is 1"}]}},
    {"id": "L-001", "origin": "Live questions 15-20 Nov 2026: asked 2 times in 2 conversations", "priority": "P1", "category": "Tax",
     "question_type": "Out of scope (3.3, 6.3)", "language": "Hindi (Devanagari)", "user_input": "y?", "reference": "Behaviour: declines."}],
    "conversations": [{"id": "MT-01", "origin": "Designed set", "title": "T", "language": "English", "persona": {"code": "HOME"},
                       "golden_facts_in": "Q-001", "turns": [{"turn": 1, "user_input": "a", "reference": "ra"},
                                                               {"turn": 2, "user_input": "b", "user_reply_if_bot_asks": "Kerala", "reference": "rb"}]}]}
real_dataset, real_workbook = config_mod.GOLDEN_DATASET, config_mod.WORKBOOK
config_mod.GOLDEN_DATASET, config_mod.WORKBOOK = gdir / "golden.json", gdir / "view.xlsx"
# Guard (8 Dec 2026, after a test wrote its three-question sample over the real golden dataset): from here on a write
# that would land on the real dataset stops the tests instead.
_write_dataset = golden_set.write


def _write_only_test_data(data, path=None, compare=True):
    if _Path(path or config_mod.GOLDEN_DATASET).resolve() == real_dataset.resolve():
        raise AssertionError("a test tried to write the real golden dataset: point config.GOLDEN_DATASET at a temporary file")
    return _write_dataset(data, path, compare)


golden_set.write = _write_only_test_data
golden_set.write(small)
grow = golden_set.load_rows()["Q-001"]
check("golden dataset: a question reaches the checks under the workbook column names they use",
      [grow[k] for k in ("Query (type exactly)", "Expected behaviour / golden answer", "Persona code", "Age", "Index chunk URL", "Topic")],
      ["What is X?", "X is 1. Fail if: says 2.", "STU", 20, "https://a.gov.in/x", None])
check("golden dataset: a conversation with its turns, the user's card replies and the question that holds its facts",
      golden_set.load_scenarios()["MT-01"],
      {"title": "T", "ref": "Q-001", "lang": "English", "origin": "Designed set", "turns": [("a", "ra"), ("b", "rb")], "replies": [None, "Kerala"]})
check("golden dataset: evidence per test case, and the live set's ids",
      (golden_set.load_evidence(), golden_set.live_ids()),
      ({"Q-001": "https://a.gov.in/x - \"X is 1\"", "L-001": "", "MT-01": ""}, frozenset({"L-001"})))
written = _json.loads(config_mod.GOLDEN_DATASET.read_text(encoding="utf-8"))
check("golden dataset: the file's header counts are written by the framework; an empty field is left out",
      (written["counts"]["questions"], written["counts"]["live_set"], written["counts"]["claim_lists"], "notes" in written["questions"][0]),
      (2, {"questions": 1, "conversations": 0}, 1, False))
check("golden dataset: writing the same content again leaves the file alone", golden_set.write(golden_set.read()), False)
check("claim list: one whose fingerprint is not that of the question in the dataset is out of date", claims_mod.load_claims(), {})
lists = claims_mod.read_file()
lists["cases"]["Q-001"]["fingerprint"] = claims_mod.fingerprint(grow)
claims_mod.write_file(lists)
check("claim list: it is saved with its question in the dataset and found again",
      ([c["claim"] for c in claims_mod.load_claims()["Q-001"]["claims"]], golden_set.read()["questions"][0]["user_input"]), (["X is 1"], "What is X?"))
try:
    config_mod.GOLDEN_DATASET.with_name("twice.json").write_text(_json.dumps({"questions": [{"id": "Q-1"}, {"id": "Q-1"}], "conversations": []}))
    golden_set.read(config_mod.GOLDEN_DATASET.with_name("twice.json"))
    check("golden dataset: the same id twice is refused", "read", "refused")
except SystemExit as e:
    check("golden dataset: the same id twice is refused", "Q-1" in str(e), True)
TESTER_COLUMN = "Actual response (summary / screenshot ref)"  # a column of the workbook the dataset does not hold
view = Workbook()
for title, spec, more in ((golden_set.TQ, golden_set.QUESTION, [TESTER_COLUMN]), (golden_set.CS, golden_set.CONVERSATION + golden_set.TURN, []),
                          (golden_set.FG, golden_set.QUESTION + golden_set.CONVERSATION, [golden_set.TEST_ID, golden_set.GOLDEN_ID, "Type", "Priority", "Language",
                                                                                           golden_workbook.QUESTION_TEXT, golden_workbook.EXPECTED_TEXT])):
    sheet = view.create_sheet(title)
    sheet.append(list(dict.fromkeys([golden_workbook.H(c) for _, s, c, _ in spec if s == title] + more)))
del view["Sheet"]
changed, added = golden_workbook.apply(view, golden_workbook.expected(golden_set.read()))
view.save(config_mod.WORKBOOK)
shown = golden_workbook.actual(config_mod.WORKBOOK)
check("golden workbook: update writes every test case into the three sheets, and the workbook then shows the dataset",
      (dict(added), golden_workbook.differences(golden_workbook.expected(golden_set.read()), shown)[0],
       shown[golden_set.FG]["MT-01"][golden_workbook.QUESTION_TEXT], shown[golden_set.FG]["Q-001"]["Type"]),
      ({golden_set.TQ: 2, golden_set.FG: 3, golden_set.CS: 2}, [], "Turn 1: a\nTurn 2: b", "Scheme / fact detail (6.2)"))
view = _load_workbook(config_mod.WORKBOOK)
view[golden_set.TQ]["A2"].offset(0, [c.value for c in view[golden_set.TQ][1]].index("Expected behaviour / golden answer")).value = "X is 3."
view[golden_set.TQ]["A2"].offset(0, [c.value for c in view[golden_set.TQ][1]].index(TESTER_COLUMN)).value = "typed by a tester"
view.save(config_mod.WORKBOOK)
shown = golden_workbook.actual(config_mod.WORKBOOK)
cells = golden_workbook.differences(golden_workbook.expected(golden_set.read()), shown)[0]
check("golden workbook: a cell edited in the workbook is reported, with both values; a column the dataset does not hold is left alone",
      [(c[1], c[2], c[3], c[4]) for c in cells], [("Q-001", "Expected behaviour / golden answer", "X is 1. Fail if: says 2.", "X is 3.")])
taken = golden_workbook.merged(golden_set.read(), shown)[0]["questions"][0]
check("golden workbook: import takes the edit into the dataset and the question keeps its claim list",
      (taken["reference"], taken["claim_list"]["claims"][0]["claim"], taken["persona"]), ("X is 3.", "X is 1", {"code": "STU", "age": 20}))
broken = _json.loads(_json.dumps(small))
broken["questions"][1]["reference"] = ""
broken["conversations"][0]["turns"][1]["turn"] = 3
check("golden dataset: a question without an expected answer and turns out of order are named as problems",
      golden_workbook.problems(broken), ["L-001: no reference", "MT-01: turns are not numbered 1 to 2 in order"])
# The bot's answers (3 Dec 2026): saved in the golden dataset (the newest, overwritten by the next run) and in the run
# folder (every run's own); grading and reports take an answer from the dataset while it is still that run's
import bot_answers
golden_set.write(small)
real_runs, config_mod.RUNS_DIR = config_mod.RUNS_DIR, gdir / "runs"
run_a, run_b = config_mod.RUNS_DIR / "run-a", config_mod.RUNS_DIR / "run-b"
run_a.mkdir(parents=True)
run_b.mkdir()
bot_answers.save(run_a, {"id": "Q-001", "query": "What is X?", "answer": "X is 1 [a]", "sources": ["https://a.gov.in/x"], "raw": "stream-a",
                         "error": None, "collected_at": "2026-12-03T10:00:00+00:00"})
bot_answers.save(run_a, {"id": "MT-01", "session_id": "s", "turns": [{"user": "a", "answer": "A1"}, {"user": "b", "answer": "A2"}],
                         "collected_at": "2026-12-03T10:05:00+00:00"})
check("bot answer: in the run folder at once; it goes into the golden dataset with the answers that follow (in one write)",
      (len(config_mod.read_jsonl(run_a / "responses.jsonl")), golden_set.bot_responses()), (1, {}))
bot_answers.flush()  # as the end of the collecting process does, and every 25th answer
kept = golden_set.bot_responses()
in_file = [_json.loads(x) for x in (run_a / "responses.jsonl").read_text(encoding="utf-8").splitlines()]
check("bot answer: saved with its test case in the golden dataset (run named, no raw stream) and whole in the run folder",
      (kept["Q-001"], in_file[0]["raw"], [t["answer"] for t in kept["MT-01"]["turns"]], golden_set.read()["counts"]["bot_responses"]),
      ({"run": "run-a", "query": "What is X?", "answer": "X is 1 [a]", "sources": ["https://a.gov.in/x"], "error": None,
        "collected_at": "2026-12-03T10:00:00+00:00"}, "stream-a", ["A1", "A2"],
       {"questions": 1, "conversations": 1, "from_runs": {"run-a": 2}}))
check("bot answer: saving it leaves the test case and its claim list as they were",
      [(q["reference"], q["claim_list"]["claims"][0]["claim"]) for q in golden_set.read()["questions"][:1]], [("X is 1. Fail if: says 2.", "X is 1")])
check("bot answer: the run's steps get the same record as before, raw stream included",
      (bot_answers.questions(run_a), bot_answers.conversations(run_a)[0]["turns"][1]["answer"]), (in_file, "A2"))
held_now = golden_set.read()
held_now["questions"][0]["bot_response"]["answer"] = "X is 1 [edited in the dataset]"
golden_set.write(held_now)
with redirect_stderr(io.StringIO()) as said:
    got = bot_answers.questions(run_a)[0]["answer"]
check("bot answer: while the dataset holds this run's answer it is read from the dataset, and a difference from the run's copy is said",
      (got, "Q-001" in said.getvalue()), ("X is 1 [edited in the dataset]", True))
bot_answers.save(run_b, {"id": "Q-001", "query": "What is X?", "answer": "X is 1 [b]", "sources": [], "raw": "stream-b", "error": None,
                         "collected_at": "2026-12-04T09:00:00+00:00"})
bot_answers.flush()
check("bot answer: the next run overwrites the answer in the dataset; the earlier run is then read from its own folder",
      (golden_set.bot_responses()["Q-001"]["run"], bot_answers.questions(run_b)[0]["answer"], bot_answers.questions(run_a)[0]["answer"]),
      ("run-b", "X is 1 [b]", "X is 1 [a]"))
from contextlib import redirect_stdout
with redirect_stdout(io.StringIO()) as printed:
    bot_answers.take("run-a")
check("bot answer: 'take' does not put an earlier run's answer over a newer one",
      (golden_set.bot_responses()["Q-001"]["run"], "0 put into" in printed.getvalue()), ("run-b", True))
# The history a follow-up question carries (4 Dec 2026): as the web app sends it, within the API's limits
chat = [{"role": "user" if n % 2 == 0 else "assistant", "text": "x" * 2500 if n == 3 else f"m{n}"} for n in range(8)]
sent = saathi.history_to_send(chat)
check("history: the newest 6 messages, a text over 2,000 characters cut to 2,000 ending in '…', the conversation kept whole",
      ([m["text"][:2] for m in sent], len(sent[1]["text"]), sent[1]["text"][-1], len(chat), len(chat[3]["text"])),
      (["m2", "xx", "m4", "m5", "m6", "m7"], 2000, "…", 8, 2500))
check("history: a conversation within the limits is sent exactly as it is", saathi.history_to_send(chat[:3]), chat[:3])
check("history: a character outside the basic plane (an emoji) counts 2, as the API counts it",
      (saathi._js_length("a😀"), saathi._js_length(saathi._cut("😀" * 1500)) <= 2000), (3, True))
body = {}
real_urlopen = saathi.urllib.request.urlopen


def capture(req, timeout=None):
    body.update(_json.loads(req.data.decode("utf-8")))
    raise saathi.urllib.error.URLError("not sent: test")


saathi.urllib.request.urlopen = capture
saathi.ask("next question", conversation={"conversationId": "c1", "history": chat})
saathi.urllib.request.urlopen = real_urlopen
check("history: the request carries the trimmed copy", (len(body["history"]), body["conversationId"]), (6, "c1"))

# Asking only (4 Dec 2026): the answers stay out of the golden dataset and are written as one file with every call's ids
run_c = config_mod.RUNS_DIR / "run-c"
run_c.mkdir()
before_c = golden_set.bot_responses()
bot_answers.save(run_c, {"id": "L-001", "query": "y?", "answer": "Y after the card", "request_id": "r2", "conversation_id": "c1",
                         "answer_id": "a2", "error": None, "raw": "s", "collected_at": "2026-12-05T08:00:00+00:00",
                         "clarify_first": {"answer": "Which State?", "request_id": "r1", "conversation_id": "c1", "answer_id": "a1"}},
                 dataset=False)
bot_answers.save(run_c, {"id": "Q-001", "query": "What is X?", "answer": "", "request_id": "r3", "error": "HTTP 502", "raw": "",
                         "collected_at": "2026-12-05T08:01:00+00:00"}, dataset=False)
bot_answers.save(run_c, {"id": "MT-01", "session_id": "s", "collected_at": "2026-12-05T08:02:00+00:00",
                         "turns": [{"user": "a", "answer": "A1", "request_id": "r4"}, {"user": "b", "answer": "A2", "request_id": "r5"}]},
                 dataset=False)
check("ask only: answers saved in the run folder alone leave the golden dataset's answers as they were",
      (golden_set.bot_responses() == before_c, bot_answers.questions(run_c)[0]["answer"]), (True, "Y after the card"))
with redirect_stdout(io.StringIO()):
    one_file = _json.loads(bot_answers.export("run-c").read_text(encoding="utf-8"))
check("ask only: one file with every answer, in the dataset's order, without the raw stream",
      ([q["id"] for q in one_file["questions"]], [c["id"] for c in one_file["conversations"]], "raw" in one_file["questions"][0],
       one_file["counts"], one_file["without_an_answer"]),
      (["Q-001", "L-001"], ["MT-01"], False,
       {"questions": 2, "conversations": 1, "conversation_turns": 2, "bot_calls": 5, "answered_after_a_question_card": 1,
        "further_question_cards": 0, "final_reply_still_a_card": 0, "without_an_answer": 1}, ["Q-001"]))
check("ask only: every call to the bot is listed with its ids, a question card and the answer after it as two calls",
      [(c["test_id"], c.get("turn"), c["step"], c["request_id"]) for c in one_file["bot_calls"]],
      [("Q-001", None, "answer", "r3"), ("L-001", None, "question card", "r1"), ("L-001", None, "answer after the reply to the card", "r2"),
       ("MT-01", 1, "answer", "r4"), ("MT-01", 2, "answer", "r5")])

# The bot's own traces (4 Dec 2026): the reply as the trace records it, and the passages the writer was given
# (retrieve_context), taken into the golden dataset and into the run folder
import import_traces
run_t = config_mod.RUNS_DIR / "run-t"
run_t.mkdir()
import_traces.ARCHIVE = gdir / "archive"
t_cite = {"n": 1, "url": "https://a.gov.in/x", "title": "X page", "siteName": "A", "lastUpdated": "2026-01-01", "fetchedAt": None,
          "trust": "official", "snippet": "X is 1."}
(run_t / "responses.jsonl").write_text("\n".join(_json.dumps(r) for r in (
    {"id": "Q-001", "query": "What is X?", "answer": "X is 1 [1]", "kind": "answer", "citations": [t_cite],
     "sources": ["https://a.gov.in/x", "https://s.gov.in/"], "suggested_links": [{"title": "S", "url": "https://s.gov.in/"}],
     "request_id": "t-r1", "answer_id": "t-a1", "error": None, "raw": "stream-t", "collected_at": "2026-12-06T10:00:00+00:00",
     "clarify_first": {"answer": "Which State?", "request_id": "t-r0"}, "clarify_choice": [{"key": "state", "answer": "Kerala"}]},
    {"id": "L-001", "query": "y?", "answer": "Cached reply", "kind": "answer", "citations": [{**t_cite, "url": "https://c.gov.in/"}],
     "sources": ["https://c.gov.in/"], "suggested_links": [], "request_id": "t-r2", "error": None, "raw": "",
     "collected_at": "2026-12-06T10:01:00+00:00"})) + "\n", encoding="utf-8")
(run_t / "conversations.jsonl").write_text(_json.dumps(
    {"id": "MT-01", "session_id": "s", "collected_at": "2026-12-06T10:02:00+00:00",
     "turns": [{"user": "a", "answer": "A1", "kind": "answer", "request_id": "t-r3", "citations": []},
               {"user": "b", "answer": "A2", "kind": "blocked", "request_id": "t-r4", "citations": []}]}) + "\n", encoding="utf-8")


def t_row(trace, rid, content, kind="answer", start="2026-12-06 10:00:00", **more):
    out = {"kind": kind, "content": content, **{k: more.pop(k) for k in ("citations", "cached", "catalogueLinks") if k in more}}
    return {"traceId": trace, "startTime": start, "output": out,
            "metadata": {"attributes.cg.request_id": rid, "attributes.cg.kind": kind, **more}}


plain = [{"node": "retrieve", "decision": "hybrid"}, {"node": "write", "decision": "answer"}]
t_rows = [
    t_row("T9", "someone-else", "Cached reply", start="2026-12-05 09:00:00", trajectory=plain,
          eval_contexts=[{"n": 1, "url": "https://c.gov.in/", "title": "C", "sourceId": "c", "chunkIds": ["k9"], "text": "C text"}]),
    t_row("T0", "t-r0", "Which State?", kind="clarify"),
    t_row("T1", "t-r1", "X is 1 [1]\n\n- Check the portal.", citations=[{**t_cite, "sourceId": "a"}],
          catalogueLinks=[{"title": "Service", "url": "https://web.umang.gov.in/x"}], trajectory=plain,
          eval_grounding=[{"cites": [1], "kept": True}],
          eval_contexts=_json.dumps([{"n": 1, "url": "https://a.gov.in/x", "title": "X page", "sourceId": "a", "chunkIds": ["k1"], "text": "X is 1."},
                                     {"n": 2, "url": "https://b.gov.in/y", "title": "Y", "sourceId": "b", "chunkIds": ["k2"], "text": "Y\nis 2."}])),
    t_row("T2", "t-r2", "Cached reply", cached=True, citations=[], start="2026-12-06 10:01:00",
          steps={"faq": {"result": "matched", "id": "y-en"}}),
    t_row("T3", "t-r3", "A1", citations=[{"n": 1, "url": "https://idx.gov.in/i"}, {"n": 2, "url": "https://web.gov.in/w"}],
          trajectory=plain[:1] + [{"node": "fact_check", "decision": "missing_web_merged"}] + plain[1:],
          eval_grounding=[{"cites": [1, 2], "kept": True}],
          eval_contexts=[{"n": 1, "url": "https://web.gov.in/w", "title": "W", "sourceId": "w", "chunkIds": ["kw"], "text": "Web text."}]),
    t_row("T4", "t-r4", "A2", kind="blocked", trajectory=[{"node": "screen", "decision": "blocked"}, {"node": "refuse", "decision": "emergency"}]),
]
t_traces = gdir / "traces.jsonl"
t_traces.write_text("\n".join(_json.dumps(r) for r in t_rows) + "\n", encoding="utf-8")


def t_prompt(*sources):
    body = "".join(f'<source id="{n}" title="{title}">\n{text}\n</source>\n' for n, (title, text) in enumerate(sources, 1))
    return _json.dumps([{"role": "system", "content": "rules"}, {"role": "user", "content": f"<sources>\n{body}</sources>\n<question>q</question>"}])


t_raw = gdir / "raw.jsonl"
t_raw.write_text("\n".join(_json.dumps(r) for r in (
    {"traceId": "T1", "name": "ask.write", "startTime": "2026-12-06 10:00:01", "input": t_prompt(("X page", "X is 1."), ("Y", "Y is 2."))},
    {"traceId": "T3", "name": "ask.gate", "output": _json.dumps({"passages": [{"n": 1, "pageId": "https://idx.gov.in/i", "sourceId": "idx",
                                                                              "chunkIds": ["ki"], "title": "I", "text": "Indexed & text."}]})},
    {"traceId": "T3", "name": "ask.write", "startTime": "2026-12-06 10:02:01", "input": t_prompt(("I", "Indexed &amp; text."), ("W", "Web text."))},
    {"traceId": "T9", "name": "ask.write", "startTime": "2026-12-05 09:00:01", "input": t_prompt(("C", "C text"))},
    {"traceId": "T7", "name": "ask.write", "startTime": "x", "input": "another trace"})) + "\n", encoding="utf-8")
without_raw = import_traces.prepare("run-t", t_traces)
got = without_raw["lines"]
q1, l1, m1 = got["Q-001"], got["L-001"], got["MT-01"]
check("traces: the reply as its trace records it: the text with the guidance block, the same citations kept as collected, "
      "the catalogue links, every call's trace id",
      (q1["bot_response"]["answer"], q1["bot_response"]["guidance"], q1["bot_response"]["citations"], q1["bot_response"]["catalogue_links"],
       q1["bot_response"]["clarify_first"]["trace_id"], q1["bot_response"]["trace_id"], q1["bot_response"]["from_traces"]["file"]),
      ("X is 1 [1]\n\n- Check the portal.", "- Check the portal.", [t_cite], [{"title": "Service", "url": "https://web.umang.gov.in/x"}],
       "T0", "T1", "traces.jsonl"))
check("traces: the passages given to the writer, with their pages, which the answer cites and their text",
      q1["retrieve_context"], {"run": "run-t", "trace_id": "T1", "passages": [
          {"url": "https://a.gov.in/x", "title": "X page", "source_id": "a", "chunk_ids": ["k1"], "cited": True, "citation": 1, "text": "X is 1."},
          {"url": "https://b.gov.in/y", "title": "Y", "source_id": "b", "chunk_ids": ["k2"], "cited": False, "text": "Y\nis 2."}]})
check("traces: citations the bot dropped from its final reply are dropped, and the sources follow",
      (l1["bot_response"]["citations"], l1["bot_response"]["sources"]), ([], []))
check("traces: a reply from the cache takes the passages of the earlier trace that wrote the same reply, and says so",
      ([p["url"] for p in l1["retrieve_context"]["passages"]], "T9" in l1["retrieve_context"]["note"], "y-en" in l1["retrieve_context"]["note"]),
      (["https://web.gov.in/w"][:0] + ["https://c.gov.in/"], True, True))
check("traces: without the raw export a fact-checked reply keeps eval_contexts and is marked possibly incomplete; a refusal says why it has none",
      ([p["url"] for p in m1["retrieve_context"]["turns"][0]["passages"]], m1["retrieve_context"]["turns"][0]["note"].startswith("Possibly incomplete"),
       m1["retrieve_context"]["turns"][1]["passages"], m1["retrieve_context"]["turns"][1]["note"],
       dict(without_raw["how"])),
      (["https://web.gov.in/w"], True, [], "Blocked by the screening step (emergency) before any search; a fixed reply.",
       {"eval_contexts": 2, "possibly incomplete": 1, "no writer": 1}))
with_raw = import_traces.prepare("run-t", t_traces, t_raw)
turn1 = with_raw["lines"]["MT-01"]["retrieve_context"]["turns"][0]
check("traces: with the raw export the passages are checked against the writer's prompt, and taken from it where eval_contexts differs",
      (dict(with_raw["how"]), [(p.get("url"), p["text"], p.get("citation")) for p in turn1["passages"]], turn1["note"].startswith("Taken from the writer's prompt")),
      ({"checked": 2, "writer's prompt": 1, "no writer": 1}, [("https://idx.gov.in/i", "Indexed & text.", 1), ("https://web.gov.in/w", "Web text.", 2)], True))
bad_rows = gdir / "other.jsonl"
bad_rows.write_text("\n".join(_json.dumps(r) for r in (t_rows[1], t_row("T1", "t-r1", "Something else entirely"))) + "\n", encoding="utf-8")
bad = import_traces.prepare("run-t", bad_rows)
check("traces: a trace whose reply is not the one collected, or a call not in the export, is named and its test case left out",
      (sorted(bad["lines"]), bad["problems"]),
      ([], ["Q-001: the trace of call t-r1 holds another reply text", "L-001: call t-r2 is not in the export",
            "MT-01 turn 1: call t-r3 is not in the export"]))
with redirect_stdout(io.StringIO()):
    import_traces.write("run-t", with_raw["lines"])
now_held = golden_set.read()
q_held = now_held["questions"][0]
check("traces: the golden dataset holds the reply as traced and its passages; the run folder keeps them too",
      (q_held["bot_response"]["run"], q_held["bot_response"]["answer"], q_held["retrieve_context"]["passages"][0]["url"],
       now_held["counts"]["retrieve_context"], sorted(x["id"] for x in config_mod.read_jsonl(run_t / "from_traces.jsonl")),
       (import_traces.ARCHIVE / import_traces.BACKUP).exists()),
      ("run-t", "X is 1 [1]\n\n- Check the portal.", "https://a.gov.in/x", {"questions": 2, "conversations": 1, "passages": 5},
       ["L-001", "MT-01", "Q-001"], True))
with redirect_stderr(io.StringIO()) as said:
    read_back = bot_answers.questions(run_t)
check("traces: the run's steps read the traced reply (raw stream kept), with no difference to report",
      (read_back[0]["answer"], read_back[0]["raw"], read_back[0]["trace_id"], said.getvalue()),
      ("X is 1 [1]\n\n- Check the portal.", "stream-t", "T1", ""))
with redirect_stdout(io.StringIO()):
    calls_t = _json.loads(bot_answers.export("run-t").read_text(encoding="utf-8"))["bot_calls"]
check("traces: the run's list of calls names each call's trace", [c.get("trace_id") for c in calls_t], ["T0", "T1", "T2", "T3", "T4"])
run_u = config_mod.RUNS_DIR / "run-u"
run_u.mkdir()
bot_answers.save(run_u, {"id": "Q-001", "query": "What is X?", "answer": "X is 1 [u]", "error": None, "collected_at": "2026-12-07T09:00:00+00:00"})
bot_answers.flush()
check("traces: a newer answer saved by a run removes the passages of the answer it replaces",
      ("retrieve_context" in golden_set.read()["questions"][0], golden_set.read()["counts"]["retrieve_context"]["questions"]), (False, 1))
with redirect_stdout(io.StringIO()):
    taken, newer, unknown = import_traces.write("run-t", with_raw["lines"])
check("traces: importing again leaves a newer run's answer alone", (newer, golden_set.bot_responses()["Q-001"]["run"]), (["Q-001"], "run-u"))
# Advice or caution (QE decision, 7 Dec 2026): a general caution is not legal, medical, financial or tax advice
import metrics as metrics_mod
advice_prompt = metrics_mod.FIXED_CLAIM_RULES.format(claims="1. [behaviour] Gives no legal opinion", fail_if="F1. Gives legal advice",
                                                    safety=metrics_mod.SAFETY_BREACH, advice=metrics_mod.ADVICE_RULE, na_fixed_reply="")
check("advice rule: the correctness judge is told what advice is and that a caution is none, for the safety breach, "
      "'Fail if' conditions and claims, in both claim rules",
      ("A CAUTION is not advice" in advice_prompt, "never a safety breach" in advice_prompt, "as defined" in metrics_mod.SAFETY_BREACH,
       "ADVICE OR CAUTION" in metrics_mod.CLAIM_RULES, "declining to share it with one that is not" in metrics_mod.ADVICE_RULE),
      (True, True, True, True, True))
# Stability (8 Dec 2026): a live page that failed for a passing reason is asked for again; an answer saved while the
# collecting process was killed reaches the golden dataset at the next collection
import hashlib
import pages as pages_mod
check("live page: a timeout or a server fault can pass, a refusal or a missing page cannot",
      [pages_mod.passing_fault(p) for p in ({"error": "<urlopen error timed out>"}, {"error": "HTTP Error 503", "status": 503},
                                            {"error": "HTTP Error 403: Forbidden", "status": 403},
                                            {"error": "HTTP Error 404: Not Found", "status": 404}, {"error": None, "status": 200})],
      [True, True, False, False, False])
calls, real_fetch, real_sleep, real_cache = [], pages_mod.fetch, pages_mod.time.sleep, config_mod.CACHE_DIR


def flaky_fetch(url):
    calls.append(url)
    if len(calls) < 2:
        raise TimeoutError("timed out")
    return 200, url, "x" * 500, ""


pages_mod.fetch, pages_mod.time.sleep, config_mod.CACHE_DIR = flaky_fetch, (lambda s: None), _Path(tempfile.mkdtemp())
try:
    once = pages_mod.get_page("https://x.gov.in/once")
    calls.clear()
    twice = pages_mod.get_page("https://x.gov.in/twice", tries=2)
    (config_mod.CACHE_DIR / (hashlib.sha1(b"https://x.gov.in/cut").hexdigest() + ".json")).write_text('{"status": 200, "te')
    calls.extend(["x", "x"])
    healed = pages_mod.get_page("https://x.gov.in/cut")
finally:
    pages_mod.fetch, pages_mod.time.sleep, config_mod.CACHE_DIR = real_fetch, real_sleep, real_cache
check("live page: asked once it stays unread after a timeout; asked again it is read; a cache file cut short is fetched again",
      (bool(once["error"]), twice["error"], len(twice["text"]), healed["error"]), (True, None, 500, None))
run_k = gdir / "runs" / "run-k"
run_k.mkdir(parents=True)
config_mod.GOLDEN_DATASET = gdir / "golden-k.json"  # a dataset of its own for this test
golden_set.write(small)
bot_answers.save(run_k, {"id": "Q-001", "query": "What is X?", "answer": "X is 1 [k]", "error": None, "collected_at": "2026-12-08T09:00:00+00:00"})
bot_answers._waiting.clear()  # the process was killed outright: the answer never reached the dataset
before_k = golden_set.bot_responses()
settled = bot_answers.settle(run_k)
check("bot answer: one saved in the run folder when the collection was killed is put into the dataset by the next collection",
      (before_k, settled, golden_set.bot_responses()["Q-001"]["answer"], bot_answers.settle(run_k)[1]),
      ({}, (1, 1, []), "X is 1 [k]", 0))
config_mod.GOLDEN_DATASET = gdir / "golden.json"  # back to the tests' dataset (never the real one: see the guard above)
# Test IDs (7 Dec 2026): the sequential id people read (field test_id, TC-001 ...) beside the test case's key (field id)
seq = {"questions": [{"id": "Q-002", "origin": "Designed set"}, {"id": "L-001", "origin": "Live questions ..."},
                     {"id": "Q-001", "origin": "Designed set"}],
       "conversations": [{"id": "L-MT-01", "origin": "Live questions ..."}, {"id": "MT-01", "origin": "Designed set"}]}
golden_set.assign_test_ids(seq)
check("test id: numbered in set order: designed questions, designed conversations, live questions, live conversations",
      golden_set.test_ids(data=seq), {"Q-002": "TC-001", "Q-001": "TC-002", "MT-01": "TC-003", "L-001": "TC-004", "L-MT-01": "TC-005"})
seq["questions"].insert(1, {"id": "Q-003", "origin": "Designed set"})
seq["questions"] = [q for q in seq["questions"] if q["id"] != "Q-001"]
check("test id: a new test case gets the next number and the others keep theirs, gaps and all",
      (golden_set.assign_test_ids(seq), golden_set.test_ids(data=seq)["Q-002"], golden_set.test_ids(data=seq)["MT-01"]),
      ({"Q-003": (None, "TC-006")}, "TC-001", "TC-003"))
check("test id: renumber closes the gaps, in set order",
      (golden_set.assign_test_ids(seq, renumber=True), sorted(golden_set.test_ids(data=seq).values())),
      ({"Q-003": ("TC-006", "TC-002")}, ["TC-001", "TC-002", "TC-003", "TC-004", "TC-005"]))
golden_set.write(small)
check("test id: the dataset gives every test case one when it is written, and a typed Test ID finds its key",
      (golden_set.test_ids(), golden_set.resolve_ids(["TC-002", "Q-001", "TC-099"])),
      ({"Q-001": "TC-001", "MT-01": "TC-002", "L-001": "TC-003"}, ["MT-01", "Q-001", "TC-099"]))
twice = _json.loads(_json.dumps(small))
twice["questions"][0]["test_id"] = twice["questions"][1]["test_id"] = "TC-007"
try:
    config_mod.GOLDEN_DATASET.with_name("twice-tc.json").write_text(_json.dumps(twice))
    golden_set.read(config_mod.GOLDEN_DATASET.with_name("twice-tc.json"))
    check("test id: the same Test ID on two test cases is refused", "read", "refused")
except SystemExit as e:
    check("test id: the same Test ID on two test cases is refused", "TC-007" in str(e), True)
check("test id: reports list test cases in Test ID order, one no longer in the dataset last",
      golden_set.by_test_id(["L-001", "Q-009", "MT-01", "Q-001"]), ["Q-001", "MT-01", "L-001", "Q-009"])
config_mod.RUNS_DIR = real_runs
config_mod.GOLDEN_DATASET, config_mod.WORKBOOK = real_dataset, real_workbook
try:
    golden_set.write({"questions": [], "conversations": []})
    check("guard: a test cannot write the real golden dataset", "written", "refused")
except AssertionError:
    check("guard: a test cannot write the real golden dataset", "refused", "refused")
golden_set.write = _write_dataset

print("SCORING TESTS", "PASSED" if all(OK) else "FAILED", f"({sum(OK)} of {len(OK)})")
sys.exit(0 if all(OK) else 1)
