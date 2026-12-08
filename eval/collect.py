"""Send golden queries to the bot and snapshot the answers.

Examples:
  python collect.py --run demo1 --priority P0            # ask the bot (needs eval/bot_curl.txt)
  python collect.py --run demo1 --scenarios              # multi-turn Conversation Scenarios
  python collect.py --run demo1 --retry-errors           # ask again what the bot failed to answer (add --scenarios for
                                                         # conversations); run_all.sh does this once after collecting
Re-running the same --run skips IDs already collected, so an interrupted run can be resumed.

Every answer is saved in two places (bot_answers.py): with its test case in the golden dataset, as the bot's newest
answer, which the next run overwrites; and in the run's own folder, runs/<run>/, which no later run touches.
--run-folder-only saves it in the run folder alone.
"""
import argparse
import signal
import sys
import time
import uuid
from datetime import datetime, timezone

import bot_answers
import config
import saathi
from bot_client import ask
from golden_set import USER_REPLY, load_rows, load_scenarios, resolve_ids


def lang_for(language):
    """The Hindi interface sends accept-language: hi; Hinglish users typically type in the English interface."""
    return "hi" if str(language).startswith("Hindi") else "en"


# Final-answer mode (QE, 4 Dec 2026): the most cards answered for one question. Real users met chains of up to three
# cards before the answer (Langfuse traces of 15 Nov to 2 Dec 2026: two cards 50 times, three 4 times).
MAX_CARDS = 3
CARD_KEYS = ("answer", "clarify", "latency_s", "first_token_s", "server_timings",
             "request_id", "answer_id", "conversation_id")  # kept for each card; the ids find its trace


def ask_bot(query, language, conversation=None, resolve_clarify=True, user_reply=None, final_answer=False):
    """One question to the bot. If it asks a question first (a card), the card is answered as the test's user would
    (saathi.reply_plan: `user_reply` is the test case's own reply, else 'not sure'). In a conversation the next scripted
    turn is the user's reply, unless the turn defines its own reply to a card (column "If the bot asks: the user's
    reply" of Conversation Scenarios, since 30 Nov 2026): the card is then answered inside the conversation, as a live
    user does by tapping it, and the bot's answer after it is the turn's reply.
    final_answer (QE, 4 Dec 2026): the bot's final answer is wanted. A card is answered also where the test case says
    "(no reply)" (as a card the test case says nothing about), and a further card after the reply is answered the same
    way, up to MAX_CARDS cards; each re-sent question carries every reply given so far. Without it one card is answered,
    as before. The first card is kept as clarify_first / clarify_choice, any further one in clarify_later."""
    if config.BOT_ADAPTER != "saathi":
        return ask(query)
    lang = lang_for(language)
    snap = saathi.ask(query, lang=lang, conversation=conversation)
    in_turn = conversation is not None and str(user_reply or "").strip()
    if not (resolve_clarify and (conversation is None or in_turn)):
        return snap
    conv, cards, given = conversation, [], []
    while snap.get("kind") == "clarify" and len(cards) < (MAX_CARDS if final_answer else 1):
        if conv is None:  # a single question: its conversation is the question and the card
            conv = {"conversationId": snap.get("conversation_id"),
                    "history": [{"role": "user", "text": query}, {"role": "assistant", "text": snap.get("answer", "")}]}
        resolved, picks = saathi.resolve_clarify(query, snap, lang=lang, user_reply=user_reply, conversation=conv,
                                                 answer_no_reply=final_answer, earlier=given)
        if not resolved:  # nothing to answer: the card is what gets scored
            break
        cards.append(({k: snap.get(k) for k in CARD_KEYS}, picks))
        given = [p for p in given if p["key"] not in {q["key"] for q in picks}] + picks
        snap = resolved
    if cards:  # keep the bot's questions for the graders, score the content of the answer after them
        (first, picks), later = cards[0], cards[1:]
        snap = {**snap, "clarify_first": first, "clarify_choice": picks}
        if later:
            snap["clarify_later"] = [{**card, "choice": p} for card, p in later]
    return snap


def _done_ids(path):
    return {rec["id"] for rec in config.read_jsonl(path)}


def set_aside_errors(path):
    """Move the records whose bot call failed (an error, or a conversation turn without an answer) from `path` to
    errors_first_attempt.jsonl beside it, so the next collection asks them again. Returns their IDs."""
    good, bad = [], []
    for rec in config.read_jsonl(path):
        failed = (any(t.get("error") or not (t.get("answer") or "").strip() for t in rec["turns"]) if "turns" in rec
                  else bool(rec.get("error")))
        (bad if failed else good).append(rec)
    if bad:
        config.append_jsonl(path.parent / "errors_first_attempt.jsonl", *bad)
        config.write_jsonl(path, good)
    return [rec["id"] for rec in bad]


def reworded(path, wording):
    """IDs of the saved answers (or conversations) whose question was edited in the golden dataset after they were
    collected. `wording` is {Test ID: question} for answers, {scenario: [user turns]} for conversations."""
    out = []
    for rec in config.read_jsonl(path):
        asked = [t.get("user") for t in rec["turns"]] if "turns" in rec else rec.get("query")
        if rec["id"] in wording and asked != wording[rec["id"]]:
            out.append(rec["id"])
    return out


def reply_outdated(path, rows, final_answer=False):
    """IDs of the saved answers that followed a reply to the bot's question which the harness would not give today:
    the first option tapped by the method used until 12 Nov 2026, or a reply the golden dataset has since changed; with
    final_answer also an answer that stopped at a card the harness would now answer (a "(no reply)" card, a further
    card). `rows` are the questions as golden_set.load_rows gives them."""
    out = []
    for rec in config.read_jsonl(path):
        cards = ([(rec["clarify_first"], rec.get("clarify_choice") or [])] if rec.get("clarify_first") else [])
        cards += [(c, c.get("choice") or []) for c in rec.get("clarify_later") or []]
        if rec.get("kind") == "clarify" and rec.get("clarify"):
            cards.append(({"clarify": rec["clarify"]}, []))  # the bot's last reply is a card nobody answered
        row = rows.get(rec.get("id"))
        if not cards or not row or rec.get("query") != row["Query (type exactly)"]:
            continue  # no card, or an earlier wording (reworded() names those)
        for card, given in cards[:MAX_CARDS if final_answer else 1]:
            now = saathi.reply_plan(rec["query"], (card.get("clarify") or {}).get("fields") or [], row.get(USER_REPLY),
                                    answer_no_reply=final_answer)
            if [(p["key"], p["answer"]) for p in now] != [(p["key"], p["answer"]) for p in given]:
                out.append(rec["id"])
                break
    return out


def set_aside_reworded(path, wording, also=()):
    """Move the answers given to an earlier wording of the question (and the IDs in `also`) from `path` to
    answers_to_earlier_wording.jsonl beside it, so the next collection asks the question as it now reads. Returns their
    IDs."""
    ids = set(reworded(path, wording)) | set(also)
    if not ids:
        return []
    keep, moved = [], []
    for rec in config.read_jsonl(path):
        (moved if rec["id"] in ids else keep).append(rec)
    config.append_jsonl(path.parent / "answers_to_earlier_wording.jsonl", *moved)
    config.write_jsonl(path, keep)
    return sorted(ids)


def select(rows, ids=None, priority=None, category=None, limit=None):
    picked = [r for r in rows.values()
              if (not ids or r["Test ID"] in ids)
              and (not priority or r["Priority"] in priority)
              and (not category or category.lower() in (r["Category"] or "").lower())]
    return picked[:limit] if limit else picked


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True, help="run name (folder under eval/runs)")
    ap.add_argument("--ids", help="comma-separated test cases by Test ID or key, e.g. TC-001,Q-046 (with --scenarios: MT-12 or TC-358)")
    ap.add_argument("--priority", nargs="*", help="e.g. P0 P1")
    ap.add_argument("--category", help="substring of Category, e.g. 'Tax'")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between bot calls (be gentle with staging)")
    ap.add_argument("--scenarios", action="store_true", help="run the multi-turn Conversation Scenarios")
    ap.add_argument("--no-resolve-clarify", action="store_true",
                    help="never answer the bot's card of questions; the card is what gets scored")
    ap.add_argument("--changed", action="store_true",
                    help="ask again the questions (or conversations) whose wording was edited in the golden dataset after "
                         "their answer was collected, and the answers that followed a reply to the bot's question which the "
                         "harness would not give today; the earlier answers are kept in answers_to_earlier_wording.jsonl. "
                         "Only for a run of the bot build that is still live")
    ap.add_argument("--final-answer", action="store_true",
                    help="get the bot's final answer to every question: answer a card also where the test case says "
                         "'(no reply)', and a further card after the reply (at most 3 cards); with --changed, ask again "
                         "the saved answers that stopped at such a card")
    ap.add_argument("--run-folder-only", action="store_true",
                    help="save the answers in the run folder only; the bot's answers held in the golden dataset stay as "
                         "they are")
    ap.add_argument("--retry-errors", action="store_true",
                    help="ask again the answers (or conversations) whose bot call failed; the failed attempts are kept in "
                         "errors_first_attempt.jsonl")
    a = ap.parse_args()
    if getattr(a, "ids", None):  # a Test ID (TC-005) or the key (Q-006): the framework works with the key
        a.ids = ",".join(resolve_ids(a.ids.split(",")))

    run_dir = config.RUNS_DIR / a.run
    run_dir.mkdir(parents=True, exist_ok=True)
    # Answers go into the golden dataset in batches (bot_answers.save). A plain kill must still leave the last batch
    # in it, and answers an earlier collection of this run was killed with (kill -9, power) are put into it first.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    if not a.run_folder_only:
        _, late, _ = bot_answers.settle(run_dir)
        if late:
            print(f"{late} answer(s) that an interrupted collection of {a.run} had saved in the run folder only are in the "
                  "golden dataset now.")
    saved = run_dir / ("conversations.jsonl" if a.scenarios else "responses.jsonl")
    wording = ({sid: [u for u, _ in sc["turns"]] for sid, sc in load_scenarios().items()} if a.scenarios
               else {i: r["Query (type exactly)"] for i, r in load_rows().items()})
    what = "conversation" if a.scenarios else "answer"
    stale_reply = [] if a.scenarios or config.BOT_ADAPTER != "saathi" else reply_outdated(saved, load_rows(), a.final_answer)
    if a.changed:
        edited = reworded(saved, wording)
        again = set_aside_reworded(saved, wording, also=stale_reply)
        print(f"asking again {len(again)} {what}(s): {len(edited)} whose question was edited since"
              + (f" ({', '.join(edited)})" if edited else "")
              + (f"; {len(stale_reply)} that followed a reply to the bot's question which the harness no longer gives "
                 f"({', '.join(stale_reply)})" if stale_reply else ""))
    else:
        old = reworded(saved, wording)
        if old:
            print(f"NOTE: {len(old)} saved {what}(s) were given to an earlier wording of the question ({', '.join(old)}). They are "
                  f"kept as they are. To ask the question as it now reads, run collect.py --run {a.run} "
                  f"{'--scenarios ' if a.scenarios else ''}--changed (only if the bot is still the build this run tested).")
        if stale_reply:
            print(f"NOTE: {len(stale_reply)} saved answer(s) followed a reply to the bot's question which the harness would not "
                  f"give today ({', '.join(stale_reply)}): the first option tapped by the earlier method, or a reply since "
                  f"changed in the golden dataset. They are kept as they are. To ask them again, run collect.py --run {a.run} "
                  "--changed (only if the bot is still the build this run tested).")
    if a.retry_errors:
        again = set_aside_errors(run_dir / ("conversations.jsonl" if a.scenarios else "responses.jsonl"))
        print(f"asking again {len(again)} {'conversation' if a.scenarios else 'answer'}(s) whose bot call failed"
              + (f": {', '.join(again)}" if again else ""))

    if a.scenarios:
        out = run_dir / "conversations.jsonl"
        done = _done_ids(out)
        wanted = set(a.ids.split(",")) if a.ids else None  # --ids picks conversations too (MT-12); none if it names none
        for sid, sc in load_scenarios().items():
            if sid in done or (wanted is not None and sid not in wanted):
                continue
            session, turns, conv = str(uuid.uuid4()), [], {}
            for (user_text, _), reply in zip(sc["turns"], sc["replies"]):
                snap = (ask_bot(user_text, sc["lang"], conversation=conv, user_reply=reply, final_answer=a.final_answer)
                        if config.BOT_ADAPTER == "saathi"
                        else ask(user_text, session_id=session))
                turns.append({"user": user_text, **{k: v for k, v in snap.items() if k != "raw"}})
                time.sleep(a.delay)
            bot_answers.save(run_dir, {"id": sid, "session_id": session, "turns": turns,
                                       "collected_at": datetime.now(timezone.utc).isoformat()},
                             dataset=not a.run_folder_only)
            print(f"{sid}: {len(turns)} turns")
        bot_answers.flush()  # the last answers into the golden dataset (also done should the process end before this)
        return

    out = run_dir / "responses.jsonl"
    done = _done_ids(out)
    rows = select(load_rows(), set(a.ids.split(",")) if a.ids else None, a.priority, a.category, a.limit)
    for r in rows:
        if r["Test ID"] in done:
            continue
        query = r["Query (type exactly)"]
        snap = {**ask_bot(query, r["Language"], resolve_clarify=not a.no_resolve_clarify,
                          user_reply=r.get(USER_REPLY), final_answer=a.final_answer), "origin": "bot"}
        time.sleep(a.delay)
        bot_answers.save(run_dir, {"id": r["Test ID"], "query": query, **snap,
                                   "collected_at": datetime.now(timezone.utc).isoformat()},
                         dataset=not a.run_folder_only)
        print(f"{r['Test ID']}: {snap.get('error') or str(snap.get('kind')) + ', ' + str(len(snap['answer'])) + ' chars, '}"
              f"{len(snap['sources'])} sources, {snap.get('latency_s')}s", flush=True)
    bot_answers.flush()  # the last answers into the golden dataset (also done should the process end before this)


if __name__ == "__main__":
    main()
