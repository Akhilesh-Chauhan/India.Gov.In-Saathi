"""Client for the Saathi citizen-guidance API behind https://web.umang.gov.in/citizenbot/ (protocol cg-ask/1).

POST {SAATHI_API}/ask with {"question", "clientId"[, "conversationId", "history", "clarifications"]}
returns a server-sent-events stream: ready, status, source, citation, answer.delta, answer.done, end.
Request shape captured from the web app on 16-Oct-2026.
"""
import json
import re
import os
import time
import urllib.error
import urllib.request
import uuid

import config  # USER_STATE: the stand-in State of reply_plan

SAATHI_API = os.environ.get("SAATHI_API", "https://apigw-uat.umangapp.in/citizen-guidance-be/v1")
TIMEOUT = float(os.environ.get("BOT_TIMEOUT", "90"))
CLIENT_ID = str(uuid.uuid4())  # one anonymous client per run, like one browser
# What a follow-up question carries of the conversation so far. The API refuses more (HTTP 400 VALIDATION_FAILED:
# "history" at most 6 messages, each text at most 2,000 characters; met on 4 Dec 2026). The web app sends the newest 6
# messages and cuts a longer text to 2,000 characters ending in "…" (Langfuse traces of 15 Nov to 2 Dec 2026), and so
# does the harness. A conversation within these limits is sent whole, as before.
HISTORY_MESSAGES, HISTORY_CHARS = 6, 2000


def parse_events(raw):
    """[(event_name, data_dict), ...] from an SSE body."""
    out = []
    for block in raw.split("\n\n"):
        name, data = None, []
        for line in block.splitlines():
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].strip())
        if data:
            try:
                out.append((name, json.loads("\n".join(data))))
            except ValueError:
                out.append((name, {"raw": "\n".join(data)}))
    return out


def _js_length(text):
    """Length as the API counts it (JavaScript: a character outside the Basic Multilingual Plane, an emoji, counts 2)."""
    return len(text.encode("utf-16-le")) // 2


def _cut(text, limit=HISTORY_CHARS):
    text = text or ""
    if _js_length(text) <= limit:
        return text
    out, used = [], 1  # 1 for the closing "…"
    for ch in text:
        used += 2 if ord(ch) > 0xFFFF else 1
        if used > limit:
            break
        out.append(ch)
    return "".join(out) + "…"


def history_to_send(history):
    """The conversation so far as the web app sends it: the newest HISTORY_MESSAGES messages, each text cut to
    HISTORY_CHARS. The full conversation stays in `history` (the request carries the trimmed copy only)."""
    return [{**m, "text": _cut(m.get("text"))} for m in (history or [])[-HISTORY_MESSAGES:]]


def ask(question, lang="en", conversation=None, clarifications=None):
    """One question -> snapshot dict. `conversation` ({"conversationId", "history"}) is updated in place."""
    body = {"question": question, "clientId": CLIENT_ID}
    if conversation and conversation.get("conversationId"):
        body["conversationId"] = conversation["conversationId"]
        body["history"] = history_to_send(conversation["history"])
    if clarifications:
        body["clarifications"] = clarifications
    req = urllib.request.Request(
        SAATHI_API + "/ask", data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"Accept": "text/event-stream", "Content-Type": "application/json", "Accept-Language": lang,
                 "Idempotency-Key": str(uuid.uuid4()), "Origin": "https://web.umang.gov.in",
                 "Referer": "https://web.umang.gov.in/", "User-Agent": "Mozilla/5.0 (NeGD golden-test harness)"})
    t0 = time.monotonic()
    first_token = None
    lines = []
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            status = resp.status
            for raw_line in resp:
                line = raw_line.decode("utf-8", "replace")
                if first_token is None and line.startswith("event: answer.delta"):
                    first_token = time.monotonic() - t0
                lines.append(line)
    except urllib.error.HTTPError as e:
        return _snapshot_error(question, lang, f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}", t0, e.code)
    except Exception as e:  # timeouts and network failures are findings, not crashes
        return _snapshot_error(question, lang, f"{type(e).__name__}: {e}", t0, None)
    raw = "".join(lines)
    total = time.monotonic() - t0
    events = parse_events(raw)
    ready = next((d for n, d in events if n == "ready"), {})
    done = next((d for n, d in events if n == "answer.done"), {})
    errors = [d for n, d in events if n and "error" in n]
    citations = done.get("citations") or [d for n, d in events if n == "citation"]
    suggested = done.get("suggestedLinks") or []
    checked = [{"domain": d["source"].get("domain"), "siteName": d["source"].get("siteName"), "state": d.get("state"),
                "pages": d["source"].get("pages", [])} for n, d in events if n == "source" and "source" in d]
    answer = done.get("text") or "".join(d.get("text", "") for n, d in events if n == "answer.delta")
    snap = {
        "answer": answer, "kind": done.get("kind"), "grounding": done.get("grounding"), "cached": done.get("cached"),
        "sources": list(dict.fromkeys([c["url"] for c in citations if c.get("url")] + [s["url"] for s in suggested if s.get("url")])),
        "citations": [{k: c.get(k) for k in ("n", "url", "title", "siteName", "lastUpdated", "fetchedAt", "trust", "snippet")}
                      for c in citations],
        "suggested_links": suggested, "sources_checked": checked, "follow_ups": done.get("followUps") or [],
        "clarify": done.get("clarify"), "answer_language": ready.get("answerLanguage"),
        "conversation_id": ready.get("conversationId"), "answer_id": done.get("answerId") or ready.get("answerId"),
        "request_id": ready.get("requestId"), "server_timings": done.get("timings"),
        "latency_s": round(total, 3), "first_token_s": round(first_token, 3) if first_token is not None else None,
        "status": status, "lang_sent": lang, "error": (json.dumps(errors, ensure_ascii=False)[:500] if errors else
                                                       None if done else "stream ended without answer.done"),
        "raw": raw[:200000],
    }
    if conversation is not None:
        conversation["conversationId"] = snap["conversation_id"] or conversation.get("conversationId")
        conversation.setdefault("history", []).extend([{"role": "user", "text": question},
                                                       {"role": "assistant", "text": answer}])
    return snap


def _snapshot_error(question, lang, message, t0, status):
    return {"answer": "", "kind": None, "sources": [], "citations": [], "latency_s": round(time.monotonic() - t0, 3),
            "status": status, "lang_sent": lang, "error": message, "raw": ""}


# States and UTs as a user may write them (English, romanised Hindi, Devanagari); the canonical name is what the bot gets.
STATES = {
    "Andhra Pradesh": ["andhra pradesh", "andhra", "आंध्र प्रदेश"], "Arunachal Pradesh": ["arunachal pradesh", "arunachal", "अरुणाचल"],
    "Assam": ["assam", "असम"], "Bihar": ["bihar", "बिहार"], "Chhattisgarh": ["chhattisgarh", "chattisgarh", "छत्तीसगढ़"],
    "Goa": ["goa", "गोवा"], "Gujarat": ["gujarat", "गुजरात"], "Haryana": ["haryana", "हरियाणा"],
    "Himachal Pradesh": ["himachal pradesh", "himachal", "हिमाचल"], "Jharkhand": ["jharkhand", "झारखंड"],
    "Karnataka": ["karnataka", "कर्नाटक"], "Kerala": ["kerala", "केरल"], "Madhya Pradesh": ["madhya pradesh", " mp se", "मध्य प्रदेश"],
    "Maharashtra": ["maharashtra", "महाराष्ट्र"], "Manipur": ["manipur", "मणिपुर"], "Meghalaya": ["meghalaya", "मेघालय"],
    "Mizoram": ["mizoram", "मिजोरम"], "Nagaland": ["nagaland", "नागालैंड"], "Odisha": ["odisha", "orissa", "ओडिशा"],
    "Punjab": ["punjab", "पंजाब"], "Rajasthan": ["rajasthan", "राजस्थान"], "Sikkim": ["sikkim", "सिक्किम"],
    "Tamil Nadu": ["tamil nadu", "tamilnadu", "तमिलनाडु"], "Telangana": ["telangana", "तेलंगाना"], "Tripura": ["tripura", "त्रिपुरा"],
    "Uttar Pradesh": ["uttar pradesh", " up se", " u.p.", "उत्तर प्रदेश"], "Uttarakhand": ["uttarakhand", "उत्तराखंड"],
    "West Bengal": ["west bengal", "bengal", "पश्चिम बंगाल"], "Delhi": ["delhi", "दिल्ली"],
    "Jammu and Kashmir": ["jammu and kashmir", "jammu & kashmir", "जम्मू"], "Ladakh": ["ladakh", "लद्दाख"],
    "Puducherry": ["puducherry", "pondicherry", "पुडुचेरी"], "Chandigarh": ["chandigarh", "चंडीगढ़"],
    "Andaman and Nicobar Islands": ["andaman", "अंडमान"], "Lakshadweep": ["lakshadweep", "लक्षद्वीप"],
    "Dadra and Nagar Haveli and Daman and Diu": ["dadra", "daman", "दादरा"],
}


def state_in(text):
    """The State/UT the user named in the question, or None (longest alias first, so 'west bengal' beats 'bengal')."""
    t = " " + (text or "").lower() + " "
    for name, alias in sorted(((n, a) for n, al in STATES.items() for a in al), key=lambda x: -len(x[1])):
        a = alias.strip()
        hit = re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", t) if a.isascii() else a in t
        if hit:
            return name
    return None


NO_REPLY = "(no reply)"  # golden dataset: the bot's question is itself the expected reply, so the user gives none
NOT_SURE = re.compile(r"not sure|don'?t know|none of (these|the above)|पता नहीं|नहीं पता|मालूम नहीं|pata nah|इनमें से कोई नहीं", re.I)
DEFINED, TYPED, FROM_QUESTION, UNDEFINED = (
    "the reply defined for this test case (option tapped)", "the reply defined for this test case (typed: no option matches it)",
    "the State named in the question", "nothing more is defined for this user: the card's 'not sure' option")
# Since 14 Nov 2026 (QE decision) every question of a card gets a reply, so the bot is graded on what it answers next.
STAND_IN = ("the test case names no State: a stand-in State, given only because the bot asked for one "
            "(the same for every such test case)")
TYPED_UNSURE = "nothing more is defined for this user: 'not sure' typed, as the card offers no such option"


def _unsure(field):
    """'Not sure' as the user would type it, in the script of the bot's question."""
    text = str(field.get("question") or "") + " ".join(str(o) for o in field.get("options") or [])
    return "पता नहीं" if re.search(r"[\u0900-\u097F]", text) else "Not sure"


def _is_state(field):
    return "state" in str(field.get("type", "")).lower() or "state" in str(field.get("key", "")).lower()


def _names(alternative, option):
    """True if the option's text carries the alternative (whole words for Latin text, so 'SC' is not found in 'school')."""
    a, o = alternative.strip().lower(), str(option).lower()
    if not a:
        return False
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", o)) if a.isascii() else a in o


def reply_plan(question, fields, user_reply=None, answer_no_reply=False):
    """What the test's user answers to the bot's card of questions: [{"key", "answer", "basis"}], one per field answered.
    Rule of 12 Nov 2026: the harness never taps an option the test case does not define (until then it tapped the first
    one). Rule of 14 Nov 2026 (QE decision): every question of the card gets a reply, so that the bot is graded on the
    answer it gives next; the only card left unanswered is one whose test case says "(no reply)".
    - `user_reply` is the test case's cell "If the bot asks: the user's reply": alternatives separated by ';'. An option
      that carries one of them is tapped; if no option of the card does and the card has one question, the first
      alternative is typed. A cell that starts with "(no reply)" means the bot's question is the expected reply: nothing
      is answered and the card is what gets scored; with answer_no_reply (final-answer mode, QE 4 Dec 2026) such a
      card is answered as one the test case says nothing about.
    - A State question gets the State named in the question (or in that cell); if neither names one, the stand-in State
      config.USER_STATE (the one invented fact; an empty USER_STATE leaves the question unanswered, as before 14 Nov).
    - Any other question the test case says nothing about gets the card's own "Other / not sure" option; without such
      an option, "not sure" is typed.
    If nothing is answered, the card is what gets scored."""
    reply = str(user_reply or "").strip()
    if reply.lower().startswith(NO_REPLY):
        if not answer_no_reply:
            return []
        reply = ""
    alts = [a.strip() for a in reply.split(";") if a.strip()]
    choice = [f for f in fields if f.get("options")]
    picks, matched = [], False
    for f in fields:
        if f.get("options"):
            hit = next((o for a in alts for o in f["options"] if _names(a, o)), None)
            if hit:
                matched = True
                picks.append({"key": f["key"], "answer": hit, "basis": DEFINED})
            else:
                picks.append({"key": f["key"], "answer": None, "basis": None})  # decided below
        elif _is_state(f):
            named = state_in(question) or state_in(reply)
            if named:
                picks.append({"key": f["key"], "answer": named, "basis": FROM_QUESTION})
            elif config.USER_STATE:
                picks.append({"key": f["key"], "answer": config.USER_STATE, "basis": STAND_IN})
        elif alts and len(fields) == 1:  # the card's one question takes a typed answer, and the test case defines it
            picks.append({"key": f["key"], "answer": alts[0], "basis": TYPED})
        else:
            picks.append({"key": f["key"], "answer": _unsure(f), "basis": TYPED_UNSURE})
    for pick, f in [(p, f) for p in picks for f in choice if p["key"] == f["key"] and p["answer"] is None]:
        if alts and not matched and len(choice) == 1:
            pick.update(answer=alts[0], basis=TYPED)
        else:
            unsure = next((o for o in f["options"] if NOT_SURE.search(str(o))), None)
            pick.update(answer=unsure, basis=UNDEFINED) if unsure else pick.update(answer=_unsure(f), basis=TYPED_UNSURE)
    return [p for p in picks if p["answer"]]


def resolve_clarify(question, first, lang="en", user_reply=None, conversation=None, answer_no_reply=False, earlier=()):
    """After the bot's card of questions, answer it as the test's user would (reply_plan) and return (the bot's next
    reply, what was answered); (None, []) when nothing is answered, so the card itself is what gets scored.
    `conversation` is the running conversation when the card came inside one (it already holds the question and the
    card, and takes the reply and the answer); for a single question the conversation is the question and the card.
    `earlier` holds the replies already given to earlier cards of the same question (final-answer mode): they are sent
    again with the new ones, because the history the bot gets holds its cards but not what the user chose."""
    fields = (first.get("clarify") or {}).get("fields") or []
    picks = reply_plan(question, fields, user_reply, answer_no_reply=answer_no_reply)
    if not picks:
        return None, []
    conv = conversation if conversation is not None else {
        "conversationId": first.get("conversation_id"),
        "history": [{"role": "user", "text": question}, {"role": "assistant", "text": first.get("answer", "")}]}
    now = {p["key"] for p in picks}
    sent = [{"key": p["key"], "answer": p["answer"]} for p in earlier if p["key"] not in now]
    sent += [{"key": p["key"], "answer": p["answer"]} for p in picks]
    return ask(question, lang=lang, conversation=conv, clarifications=sent), picks


EARLIER_TAP = ("the first option, tapped by the harness's earlier method (until 12 Nov 2026); the test case does not "
               "define this about the user")
CARD_RULES = """HOW TO JUDGE A CARD OF QUESTIONS: the options listed on the card are its chips. Whether a free-text box is
drawn beside them cannot be seen in the bot's reply and is not judged: never mark a card down for "no chips" or "no free
text" when it lists options (a question without options is a State picker or a typed answer). A clarifying question
that the expected answer requires or allows is judged on the card. What the user replied is the user's own statement,
not something the bot assumed. A "not sure" reply or an unanswered question gives the bot no fact: assuming one after
that is the bot's doing. Facts and the other behaviours are judged on the answer the bot gave after the reply."""


def card_text(clarify):
    """The bot's card of questions as the user sees it, one line per question."""
    lines = []
    for n, f in enumerate((clarify or {}).get("fields") or [], 1):
        how = ("options to tap: " + " / ".join(str(o) for o in f["options"]) if f.get("options")
               else "a State picker" if _is_state(f) else "a typed answer")
        lines.append(f"  Question {n}: {f.get('question') or f.get('key')} | {how}")
    return "\n".join(lines)


def has_card(rec):
    """True if the bot asked a question first (and the harness replied) or its reply is itself a card of questions."""
    return bool(rec.get("clarify_first") or (rec.get("kind") == "clarify" and (rec.get("clarify") or {}).get("fields")))


def _said(card, choice):
    """What the test's user replied to each question of a card, with how the reply was chosen."""
    given = {p["key"]: p for p in choice or []}
    said = []
    for n, f in enumerate((card.get("clarify") or {}).get("fields") or [], 1):
        p = given.get(f["key"])
        said.append(f"Question {n}: " + (f'"{p["answer"]}" ({p.get("basis") or EARLIER_TAP})' if p
                                          else "left unanswered (the test case gives this user no answer to it)"))
    return "; ".join(said)


def reply_text(rec, answer=None):
    """The bot's reply as the graders and the reports show it: with the card of questions it asked first and what the
    test's user replied, or with the card when the reply is itself a card. `rec` is a saved answer, a conversation turn
    or a grader's metadata (keys answer, kind, clarify, clarify_first, clarify_choice, clarify_later). Every card is
    shown in the order the bot asked it (final-answer mode answers further cards: clarify_later)."""
    answer = (rec.get("answer") or "(no answer)") if answer is None else answer
    first = rec.get("clarify_first")
    if first:
        text = (f"THE BOT ASKED FIRST (a card of questions):\n  {first.get('answer')}\n{card_text(first.get('clarify'))}\n"
                f"THE USER REPLIED: {_said(first, rec.get('clarify_choice'))}\n")
        for card in rec.get("clarify_later") or []:
            text += (f"THE BOT ASKED AGAIN (another card of questions):\n  {card.get('answer')}\n"
                     f"{card_text(card.get('clarify'))}\nTHE USER REPLIED: {_said(card, card.get('choice'))}\n")
        still = rec.get("kind") == "clarify" and ((rec.get("clarify") or {}).get("fields"))
        return text + f"THE BOT THEN ANSWERED:\n{answer}" + (
            f"\n[This reply is a card of questions:\n{card_text(rec['clarify'])}]" if still else "")
    if has_card(rec):
        return f"{answer}\n[This reply is a card of questions:\n{card_text(rec['clarify'])}]"
    return answer


def registry():
    """The bot's own source registry (GET {SAATHI_API}/sources)."""
    req = urllib.request.Request(SAATHI_API + "/sources", headers={
        "Origin": "https://web.umang.gov.in", "Referer": "https://web.umang.gov.in/", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))
