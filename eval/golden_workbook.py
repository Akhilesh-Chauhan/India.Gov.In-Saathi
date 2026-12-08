"""Keeps the golden workbook in step with the golden dataset (golden/golden_dataset.json).

The evaluation reads only the JSON (golden_set.py). The workbook shows the same test cases for reading, on three
sheets: 'Test Queries', 'Conversation Scenarios' and 'Final golden'. Each starts with two ids (7 Dec 2026): 'Test ID',
the sequential id people read (TC-001 ..., field test_id), and 'Golden dataset ID', the test case's key in the JSON
(Q-006, L-MT-03, field id). 'Final golden' lists the test cases in Test ID order. The older sheets 'Index grounding',
'Fact grounding', 'Rewrites for sign-off' and 'Index sites' record the state of early November; update gives their
rows the Test ID of the test case where the JSON still holds it. The bot's answers that the JSON also holds
(bot_response, and retrieve_context: the passages behind them) are not test-case data: this script leaves them as they
are and does not show them in the workbook. Its other sheets (Read Me, Personas, Coverage,
the grounding sheets ...) are not test data; only their count formulas are stretched when test cases are added.

  python golden_workbook.py check [--brief]     is the JSON sound, and does the workbook show what it holds?
                                                lists every difference (exit 0 in step, 1 differences, 2 JSON unsound)
  python golden_workbook.py update [--dry-run]  JSON -> workbook, the normal direction: writes the JSON's content into
                                                the workbook (changed cells only; a new test case is added at the end
                                                of its sheet). The workbook as it was is copied to archive/ first.
  python golden_workbook.py import [--apply]    workbook -> JSON: takes over what someone edited in the workbook.
                                                Without --apply it only lists what would change. A claim list stays
                                                with its question; `claims.py build` drafts again the ones whose
                                                question or expected answer changed.
  python golden_workbook.py renumber [--apply]  numbers every test case again from TC-001 in set order (designed
                                                questions, designed conversations, live questions, live
                                                conversations), closing the gaps removed test cases left; then
                                                updates the workbook. Reports of earlier runs keep the numbers they
                                                were built with; their Golden dataset ID column still matches.
  --workbook FILE, --dataset FILE               other files than the configured ones

A test case that is in one file and not in the other is reported and never removed by this script.
"""
import argparse
import copy
import datetime
import re
import shutil
import sys
from collections import Counter, OrderedDict

from openpyxl import load_workbook
from openpyxl.formula.translate import Translator
from openpyxl.worksheet.cell_range import MultiCellRange

import config
import golden_set as G
from golden_set import CS, FG, GOLDEN_ID, TEST_ID, TQ

CELL_LIMIT = 32767  # most characters a spreadsheet cell holds
KEY_FORM = re.compile(r"^(Q|MT|L|L-MT)-\d+$")  # a test case's key (field id)
# Older sheets (early November) whose rows name a test case: they carry the Test ID beside the key
HISTORY = ("Index grounding", "Fact grounding", "Rewrites for sign-off")
SITES, SITES_KEYS, SITES_IDS = "Index sites", "Golden dataset IDs", "Test IDs"  # its list column, renamed, and the new one


def H(col):
    """The header the workbook shows for a framework column name (golden_set.WORKBOOK_HEADER)."""
    return G.WORKBOOK_HEADER.get(col, col)
QUESTION_TEXT, EXPECTED_TEXT = "Question / user turns", "Expected answer used in the evaluation"
REQUIRED = {"question": ("id", "user_input", "reference", "language", "question_type", "priority"),
            "conversation": ("id", "language", "turns"), "turn": ("user_input", "reference")}


def norm(v):
    """An empty cell and an empty text are the same; 3.0 is 3; a date is its ISO text."""
    if v is None or v == "":
        return None
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.isoformat()
    return v


def problems(data):
    """What makes the dataset unfit to run: missing required fields, turn numbers out of order, an id of the wrong form."""
    out = []
    for q in data.get("questions") or []:
        gone = [f for f in REQUIRED["question"] if G.get(q, f) in (None, "")]
        if gone:
            out.append(f"{q.get('id')}: no {', '.join(gone)}")
        if not KEY_FORM.match(str(q.get("id"))) or G.is_conversation(q.get("id")):
            out.append(f"{q.get('id')}: not a question id (Q-001, L-001)")
    for c in data.get("conversations") or []:
        gone = [f for f in REQUIRED["conversation"] if G.get(c, f) in (None, "", [])]
        if gone:
            out.append(f"{c.get('id')}: no {', '.join(gone)}")
        if not KEY_FORM.match(str(c.get("id"))) or not G.is_conversation(c.get("id")):
            out.append(f"{c.get('id')}: not a conversation id (MT-01, L-MT-01)")
        turns = c.get("turns") or []
        if [t.get("turn") for t in turns] != list(range(1, len(turns) + 1)):
            out.append(f"{c.get('id')}: turns are not numbered 1 to {len(turns)} in order")
        out += [f"{c.get('id')} turn {t.get('turn')}: no {f}" for t in turns for f in REQUIRED["turn"] if t.get(f) in (None, "")]
    both = {q.get("id") for q in data.get("questions") or []} & {c.get("id") for c in data.get("conversations") or []}
    out += [f"{c.get('id')}: Test ID {c['test_id']!r} is not of the form TC-001" for c in G.set_order(data)
            if c.get("test_id") is not None and G.tc_number(c["test_id"]) is None]
    return out + [f"{i}: used for a question and for a conversation" for i in sorted(both)]


def expected(data):
    """What the workbook should show for this dataset: {sheet: {row key: {column: value}}}."""
    out = {TQ: OrderedDict(), CS: OrderedDict(), FG: OrderedDict()}
    for q in data["questions"]:
        out[TQ][q["id"]] = {H(col): G.get(q, f) for f, sheet, col, _ in G.QUESTION if sheet == TQ}
        out[FG][q["id"]] = {TEST_ID: q.get("test_id"), GOLDEN_ID: q["id"], "Type": q.get("question_type"), "Priority": q.get("priority"),
                            "Category": q.get("category"), "Language": q.get("language"), QUESTION_TEXT: q.get("user_input"),
                            EXPECTED_TEXT: q.get("reference"), "Owner sign-off": q.get("owner_sign_off"),
                            G.GROUNDING: q.get("index_grounding"),
                            **{col: G.get(q, f) for f, sheet, col, _ in G.QUESTION if sheet == FG}}
    for c in data["conversations"]:
        same = {H(col): G.get(c, f) for f, sheet, col, _ in G.CONVERSATION if sheet == CS}
        for t in c["turns"]:
            out[CS][(c["id"], t["turn"])] = {**same, **{col: t.get(f) for f, _, col, _ in G.TURN}}
        out[FG][c["id"]] = {TEST_ID: c.get("test_id"), GOLDEN_ID: c["id"], "Type": G.CONVERSATION_TYPE, "Priority": None,
                            "Language": c.get("language"),
                            QUESTION_TEXT: "\n".join(f"Turn {t['turn']}: {t.get('user_input') or ''}" for t in c["turns"]),
                            EXPECTED_TEXT: "\n".join(f"Turn {t['turn']}: {t.get('reference') or ''}" for t in c["turns"]),
                            **{col: G.get(c, f) for f, sheet, col, _ in G.CONVERSATION if sheet == FG}}
    # 'Final golden' lists every test case in Test ID order (designed questions, designed conversations, live ...)
    out[FG] = OrderedDict((k, out[FG][k]) for k in G.by_test_id([c["id"] for c in G.set_order(data)], G.test_ids(data=data)))
    return out


def _key(sheet, row):
    """The test case a row belongs to: its key from the 'Golden dataset ID' column. None for a row that is not a test
    case: the Final golden sheet ends with a note."""
    key = row.get(GOLDEN_ID) if KEY_FORM.match(str(row.get(GOLDEN_ID) or "")) else None
    if sheet == CS:
        return (key, norm(row.get("Turn"))) if key else None
    return key


def actual(path):
    """What the workbook shows now: {sheet: {row key: {column: value}}} for the sheets it has. path may be an open
    workbook."""
    wb = path if not isinstance(path, (str, config.Path)) else load_workbook(path, read_only=True, data_only=True)
    out = {}
    for sheet in (TQ, CS, FG):
        if sheet not in wb.sheetnames:
            continue
        rows = wb[sheet].iter_rows(values_only=True)
        head = [str(h) if h is not None else "" for h in next(rows)]
        out[sheet] = OrderedDict()
        for r in rows:
            row = dict(zip(head, r))
            if _key(sheet, row) is not None:
                out[sheet][_key(sheet, row)] = row
    if isinstance(path, (str, config.Path)):
        wb.close()
    return out


def differences(exp, act):
    """(cells that differ as (sheet, key, column, JSON value, workbook value), keys the workbook lacks, keys only the
    workbook has, columns the workbook lacks)."""
    cells, lacking, extra, no_column = [], [], [], set()
    for sheet, rows in exp.items():
        if sheet not in act:
            continue
        lacking += [(sheet, k) for k in rows if k not in act[sheet]]
        extra += [(sheet, k) for k in act[sheet] if k not in rows]
        for key, want in rows.items():
            have = act[sheet].get(key)
            for col, value in want.items() if have is not None else ():
                if col not in have:
                    no_column.add((sheet, col))
                elif norm(have[col]) != norm(value):
                    cells.append((sheet, key, col, norm(value), norm(have[col])))
    return cells, lacking, extra, sorted(no_column)


def _name(key):
    return f"{key[0]} turn {key[1]}" if isinstance(key, tuple) else str(key)


def _short(v, start=0, n=90):
    text = "(empty)" if v is None else str(v).replace("\n", " / ")
    start = max(0, min(start, len(text) - n))
    return ("..." if start else "") + text[start:start + n] + ("..." if len(text) > start + n else "")


def _pair(want, have):
    """Both values cut to the same window, which starts shortly before the first character that differs."""
    x, y = ("" if v is None else str(v).replace("\n", " / ") for v in (want, have))
    first = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
    return _short(want, first - 30), _short(have, first - 30)


def report(cells, lacking, extra, no_column, limit=40):
    for sheet, col in no_column:
        print(f"  {sheet}: {col} not in step" if sheet == "(older sheets)" else f"  the workbook's '{sheet}' sheet has no column '{col}'")
    for label, keys in (("in the JSON, not in the workbook", lacking), ("in the workbook, not in the JSON", extra)):
        for sheet in (TQ, CS, FG):
            names = [_name(k) for s, k in keys if s == sheet]
            if names:
                print(f"  {label} ('{sheet}'): {', '.join(names[:25])}{' ...' if len(names) > 25 else ''}")
    for sheet, key, col, want, have in cells[:limit]:
        want, have = _pair(want, have)
        print(f"  {_name(key)} | {sheet} | {col}\n      JSON:     {want}\n      workbook: {have}")
    if len(cells) > limit:
        print(f"  ... and {len(cells) - limit} more cells")


def check(brief=False):
    data = G.read()
    bad = problems(data)
    n = G.counts(data)
    print(f"{config.GOLDEN_DATASET.name}: {n['questions']} questions, {n['conversations']} conversations "
          f"({n['conversation_turns']} turns); {n['claim_lists']} claim lists, {n['claim_lists_awaiting_review']} awaiting review; "
          f"the bot's newest answer held for {n['bot_responses']['questions']} questions and "
          f"{n['bot_responses']['conversations']} conversations"
          + (f", the passages behind it for {n['retrieve_context']['questions']} and {n['retrieve_context']['conversations']}"
             if n['retrieve_context']['questions'] or n['retrieve_context']['conversations'] else ""))
    if bad:
        print(f"NOT FIT TO RUN: {len(bad)} problem(s) in the golden dataset:")
        for line in bad[:50]:
            print("  " + line)
        return 2
    if not config.WORKBOOK.exists():
        print(f"The workbook {config.WORKBOOK.name} is not on this machine: nothing to compare (the evaluation does not need it).")
        return 0
    cells, lacking, extra, no_column = differences(expected(data), actual(config.WORKBOOK))
    wb = load_workbook(config.WORKBOOK)
    hist = history_ids(wb, G.test_ids(data=data))
    wb.close()
    if hist:
        no_column.append(("(older sheets)", f"Test ID of {len(hist)} row(s) on {', '.join(sorted({s for s, _ in hist}))}"))
    if not (cells or lacking or extra or no_column):
        print(f"The workbook {config.WORKBOOK.name} shows the same test cases: in step.")
        return 0
    per = Counter(sheet for sheet, *_ in cells)
    print(f"NOTE: the workbook {config.WORKBOOK.name} does not show what the JSON holds: {len(cells)} cell(s) differ"
          + (f" ({', '.join(f'{s}: {k}' for s, k in per.items())})" if cells else "")
          + f", {len(lacking)} row(s) missing in the workbook, {len(extra)} row(s) only in the workbook.")
    print("      The evaluation uses the JSON. `python golden_workbook.py update` brings the workbook in step; if the "
          "workbook was edited on purpose, `python golden_workbook.py import` takes the edits into the JSON.")
    if not brief:
        report(cells, lacking, extra, no_column)
    return 1


# ---------------------------------------------------------------------------------------------- JSON -> workbook
def _header(ws):
    return {str(c.value): c.column for c in ws[1] if c.value is not None}


def _set(cell, value, where):
    if isinstance(value, str) and len(value) > CELL_LIMIT:
        raise SystemExit(f"{where}: {len(value):,} characters, a workbook cell holds at most {CELL_LIMIT:,}")
    try:
        cell.value = value
    except Exception as e:  # a control character that a workbook cannot store
        raise SystemExit(f"{where}: the workbook cannot store this text ({type(e).__name__})")
    if isinstance(value, str) and value.startswith("="):
        cell.data_type = "s"  # text, not a formula


def _write(ws, r, cols, want, key):
    n = 0
    for col, value in want.items():
        if col in cols and norm(ws.cell(r, cols[col]).value) != norm(value):
            _set(ws.cell(r, cols[col]), norm(value), f"{_name(key)}, {col}")
            n += 1
    return n


def _new_row(ws, r, like):
    """Row r looks like row `like` and carries its formulas, moved to the new row."""
    for c in range(1, ws.max_column + 1):
        src, dst = ws.cell(like, c), ws.cell(r, c)
        dst._style = copy.copy(src._style)
        if isinstance(src.value, str) and src.value.startswith("="):
            dst.value = Translator(src.value, origin=src.coordinate).translate_formula(dst.coordinate)
    ws.row_dimensions[r].height = ws.row_dimensions[like].height


def _end_row(ref, old, new):
    return re.sub(rf"(:\$?[A-Z]{{1,3}}\$?){old}\b", rf"\g<1>{new}", ref)


def _stretch(wb, ws, old, new, old_n=None, new_n=None):
    """After rows were added to ws: its filter and drop-down lists, and every count formula over it, reach the new last
    row; the Coverage sheet's shares divide by the new number of questions."""
    if ws.auto_filter.ref:
        ws.auto_filter.ref = _end_row(ws.auto_filter.ref, old, new)
    for dv in ws.data_validations.dataValidation:
        dv.sqref = MultiCellRange(_end_row(str(dv.sqref), old, new))
    ref = re.compile(rf"('{re.escape(ws.title)}'!\$?[A-Z]{{1,3}}\$?\d+:\$?[A-Z]{{1,3}}\$?){old}\b")
    for sheet in wb.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    value = ref.sub(rf"\g<1>{new}", cell.value)
                    if old_n and sheet.title == "Coverage":
                        value = re.sub(rf"^(=[A-Z]+\d+/){old_n}$", rf"\g<1>{new_n}", value)
                    if value != cell.value:
                        cell.value = value


def _rows(ws, sheet, cols):
    """{row key: row number} of the test cases on a sheet."""
    out = OrderedDict()
    for r in range(2, ws.max_row + 1):
        row = {name: ws.cell(r, c).value for name, c in cols.items() if name in (GOLDEN_ID, "Turn")}
        if _key(sheet, row) is not None:
            out[_key(sheet, row)] = r
    return out


def history_ids(wb, ids, write=False):
    """The Test IDs on the older sheets, from their 'Golden dataset ID' cells (blank where the JSON no longer holds the
    test case). Returns [(sheet, key)] of the rows that differ; write=True writes them."""
    out = []
    for name in HISTORY:
        if name not in wb.sheetnames:
            continue
        ws = wb[name]
        cols = _header(ws)
        if GOLDEN_ID not in cols or TEST_ID not in cols:
            continue
        for r, row in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
            key, have = row[cols[GOLDEN_ID] - 1], row[cols[TEST_ID] - 1]
            if KEY_FORM.match(str(key or "")) and norm(have) != (ids.get(key) or None):
                out.append((name, key))
                if write:
                    ws.cell(r, cols[TEST_ID]).value = ids.get(key) or None
    if SITES in wb.sheetnames:
        ws = wb[SITES]
        cols = _header(ws)
        if SITES_KEYS in cols and SITES_IDS in cols:
            for r in range(2, ws.max_row + 1):
                keys = str(ws.cell(r, cols[SITES_KEYS]).value or "").split()
                want = " ".join(ids[k] for k in keys if ids.get(k)) or None
                if norm(ws.cell(r, cols[SITES_IDS]).value) != want:
                    out.append((SITES, ws.cell(r, 1).value))
                    if write:
                        ws.cell(r, cols[SITES_IDS]).value = want
    return out


def apply(wb, exp):
    """Writes the expected content into the workbook. Returns (cells changed per sheet, rows added per sheet)."""
    changed, added = Counter(), Counter()
    if TQ in wb.sheetnames:
        ws = wb[TQ]
        cols = _header(ws)
        rows = _rows(ws, TQ, cols)
        first_last = last = max(rows.values(), default=1)
        for key, want in exp[TQ].items():
            if key not in rows:
                last += 1
                if last > 2:
                    _new_row(ws, last, last - 1)
                rows[key] = last
                added[TQ] += 1
            changed[TQ] += _write(ws, rows[key], cols, want, key)
        if added[TQ] and first_last > 1:
            _stretch(wb, ws, first_last, last, len(rows) - added[TQ], len(rows))
    if FG in wb.sheetnames:
        ws = wb[FG]
        cols = _header(ws)
        rows = _rows(ws, FG, cols)
        first_last = last = max(rows.values(), default=1)
        new = [k for k in exp[FG] if k not in rows]
        if new:
            ws.insert_rows(last + 1, len(new))  # before the blank line and the note that end the sheet
            for key in new:
                last += 1
                if last > 2:
                    _new_row(ws, last, last - 1)
                rows[key] = last
                added[FG] += 1
        # the order changed (and no row is left over from a removed test case): rows written again in Test ID order
        if list(rows) != list(exp[FG]) and set(rows) == set(exp[FG]):
            heights = {k: ws.row_dimensions[r].height for k, r in rows.items()}
            first = min(rows.values())
            for n, key in enumerate(exp[FG]):
                rows[key] = first + n
                ws.row_dimensions[first + n].height = heights.get(key)
        for key, want in exp[FG].items():
            changed[FG] += _write(ws, rows[key], cols, want, key)
        if new and first_last > 1 and ws.auto_filter.ref:
            ws.auto_filter.ref = _end_row(ws.auto_filter.ref, first_last, last)
    if CS in wb.sheetnames:
        ws = wb[CS]
        cols = _header(ws)
        rows = _rows(ws, CS, cols)
        if list(rows) == list(exp[CS]):  # the same turns in the same order: only the cells that differ
            for key, want in exp[CS].items():
                changed[CS] += _write(ws, rows[key], cols, want, key)
        else:  # turns or conversations were added, removed or moved: the turns are written again from row 2
            first_last = last = max(rows.values(), default=1)
            for n, (key, want) in enumerate(exp[CS].items()):
                r = n + 2
                if r > last:
                    if r > 2:
                        _new_row(ws, r, r - 1)
                    added[CS] += 1
                changed[CS] += _write(ws, r, cols, want, key)
                if list(rows)[n:n + 1] != [key]:  # another turn stood here: what a tester typed beside it goes
                    for c in set(cols.values()) - {cols[k] for k in want if k in cols}:
                        ws.cell(r, c).value = None
            end = len(exp[CS]) + 1
            if last > end:
                ws.delete_rows(end + 1, last - end)
            if end != first_last and first_last > 1:
                _stretch(wb, ws, first_last, end)
    return changed, added


def update(dry=False):
    data = G.read()
    bad = problems(data)
    if bad:
        raise SystemExit("The golden dataset has problems; correct them first (golden_workbook.py check):\n  " + "\n  ".join(bad[:20]))
    path = config.WORKBOOK
    if not path.exists():
        raise SystemExit(f"No workbook to update: {path}")
    if path.with_name(f".~lock.{path.name}#").exists():
        raise SystemExit(f"{path.name} is open in LibreOffice: close it first, then run again.")
    exp = expected(data)
    wb = load_workbook(path)
    changed, added = apply(wb, exp)
    hist = history_ids(wb, G.test_ids(data=data), write=True)
    _, _, extra, no_column = differences(exp, actual(wb))
    total = sum(changed.values()) + len(hist)
    print(f"{path.name}: {total} cell(s) to change" + (f" ({', '.join(f'{s}: {n}' for s, n in changed.items() if n)}"
                                                       + (f", older sheets: {len(hist)}" if hist else "") + ")" if total else "")
          + (f"; rows added: {', '.join(f'{s}: {n}' for s, n in added.items())}" if added else ""))
    for sheet, col in no_column:
        print(f"  NOT written: the '{sheet}' sheet has no column '{col}'")
    if extra:
        print(f"  left as they are, no longer in the JSON: {', '.join(_name(k) for _, k in extra[:25])} (delete these rows by hand if intended)")
    if dry:
        print("Dry run: nothing written.")
        return
    if total or added:
        keep = config.ROOT / "archive" / "golden-workbook-before-last-update.xlsx"
        keep.parent.mkdir(exist_ok=True)
        shutil.copy2(path, keep)
        wb.save(path)
        cells, lacking, _, _ = differences(exp, actual(path))
        if cells or lacking:
            report(cells, lacking, [], [])
            raise SystemExit(f"The workbook was written but still differs from the JSON in {len(cells)} cell(s). The workbook "
                             f"as it was: {keep}")
        print(f"Written. The workbook as it was: archive/{keep.name}")
    else:
        print("The workbook already shows what the JSON holds: nothing written.")
    with G.locked():  # read again: a run may have saved answers into the dataset meanwhile
        if G.write(G.read()):
            print(f"{config.GOLDEN_DATASET.name}: header (counts, field list) and field order brought up to date.")


# ---------------------------------------------------------------------------------------------- workbook -> JSON
def merged(data, act):
    """The dataset with the workbook's content taken over. A test case keeps its claim list and its place in the file;
    one that only the workbook has is added at the end. Returns (dataset, messages)."""
    notes = []
    fg = act.get(FG, {})
    questions = OrderedDict((q["id"], copy.deepcopy(q)) for q in data.get("questions") or [])
    for i, cells in act.get(TQ, {}).items():
        q = questions.setdefault(i, {"id": i})
        for f, sheet, col, _ in G.QUESTION:
            src = cells if sheet == TQ else fg.get(i) if sheet == FG else None
            if src is not None and H(col) in src:
                G.put(q, f, norm(src[H(col)]))
    turns = OrderedDict()
    for (sid, turn), cells in act.get(CS, {}).items():
        turns.setdefault(sid, []).append(cells)
    conversations = OrderedDict((c["id"], copy.deepcopy(c)) for c in data.get("conversations") or [])
    for sid, rows in turns.items():
        c = conversations.setdefault(sid, {"id": sid})
        for f, sheet, col, _ in G.CONVERSATION:
            col = H(col)
            if sheet == CS and col in rows[0]:
                if len({norm(r.get(col)) for r in rows}) > 1:
                    notes.append(f"{sid}: '{col}' differs between its turns in the workbook; the first turn's value is taken")
                G.put(c, f, norm(rows[0][col]))
            elif sheet == FG and col in fg.get(sid, {}):
                G.put(c, f, norm(fg[sid][col]))
        old = {t.get("turn"): t for t in c.get("turns") or []}
        c["turns"] = []
        for r in sorted(rows, key=lambda r: norm(r.get("Turn")) or 0):
            t = copy.deepcopy(old.get(norm(r.get("Turn")), {}))
            for f, _, col, _ in G.TURN:
                if col in r:
                    G.put(t, f, norm(r[col]))
            c["turns"].append(t)
    return {**data, "questions": list(questions.values()), "conversations": list(conversations.values())}, notes


def import_(do=False):
    path = config.WORKBOOK
    if not path.exists():
        raise SystemExit(f"No workbook to import: {path}")
    new_file = not config.GOLDEN_DATASET.exists()
    data = {"dataset": "Golden dataset", "schema_version": 1, "reference_workbook": path.name, "questions": [],
            "conversations": []} if new_file else G.read()
    act = actual(path)
    before = expected(data)
    cells, lacking, extra, no_column = differences(before, act) if not new_file else ([], [], [], [])
    new, notes = merged(data, act)
    after = expected(new)
    left = differences(after, act)[0]  # what the workbook's own sheets disagree on: 'Final golden' repeats the other two
    # a text changed on 'Final golden' alone is not a change of the test case: that sheet only repeats it
    ignored = [c for c in left if before.get(c[0], {}).get(c[1], {}).get(c[2]) == c[3]]
    taken = [c for c in cells if c not in ignored]
    if new_file:
        print(f"{config.GOLDEN_DATASET.name} does not exist: it will be built from {path.name} "
              f"({len(new['questions'])} questions, {len(new['conversations'])} conversations, no claim lists).")
    else:
        print(f"{path.name} -> {config.GOLDEN_DATASET.name}: {len(taken)} cell(s) edited in the workbook would be taken into the "
              f"JSON; {len(extra)} row(s) only in the workbook would be added.")
        report(taken, [], extra, no_column)
        if ignored:
            print(f"  NOT taken over, {len(ignored)} cell(s) changed only on the '{FG}' sheet, which repeats the question and the "
                  f"expected answer from the other two sheets. Make the change on '{TQ}' or '{CS}':")
            report(ignored, [], [], [], limit=10)
        if lacking:
            print(f"  in the JSON, not in the workbook: {', '.join(_name(k) for _, k in lacking[:25])} "
                  "(kept in the JSON; remove them there by hand if intended)")
    for line in notes:
        print("  NOTE " + line)
    bad = problems(new)
    if bad:
        print(f"The result would have {len(bad)} problem(s):\n  " + "\n  ".join(bad[:20]))
    if not do:
        print("Nothing written. Run again with --apply to take these over.")
        return
    if bad:
        raise SystemExit("Not written: correct the workbook first.")
    with G.locked():  # merged again into the dataset as it is now: a run may have saved answers into it meanwhile
        wrote = G.write(new if new_file else merged(G.read(), act)[0])
    print(f"{config.GOLDEN_DATASET.name} {'written' if wrote else 'already holds this: nothing written'}.")
    if wrote and not new_file:
        print("If a question or an expected answer changed: python claims.py status, then python claims.py build.")
    if left and not new_file:
        print(f"The workbook's '{FG}' sheet still shows {len(left)} cell(s) as before: python golden_workbook.py update "
              "brings it in step with the JSON.")


def renumber(do=False):
    """Test IDs again from TC-001 in set order, closing gaps; then the workbook is updated."""
    with G.locked():
        data = G.read()
        changed = G.assign_test_ids(data, renumber=True)
        if not changed:
            print(f"Test IDs already run from TC-001 to {G.set_order(data)[-1].get('test_id')} in set order: nothing to do.")
            return
        print(f"{len(changed)} test case(s) would get another Test ID:")
        for key, (old, new) in list(changed.items())[:60]:
            print(f"  {key}: {old or '(none)'} -> {new}")
        if len(changed) > 60:
            print(f"  ... and {len(changed) - 60} more")
        if not do:
            print("Nothing written. Run again with --apply. Reports of earlier runs keep the numbers they were built with.")
            return
        data.setdefault("changes", []).append({"date": datetime.date.today().isoformat(), "what": (
            f"Test IDs numbered again from TC-001 in set order (golden_workbook.py renumber): {len(changed)} test case(s) "
            "got another Test ID. Keys (field id) unchanged.")})
        G.write(data, compare=False)
    print(f"{config.GOLDEN_DATASET.name} written.")
    update()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "update", "import", "renumber"])
    ap.add_argument("--brief", action="store_true", help="check: the summary only")
    ap.add_argument("--dry-run", action="store_true", help="update: say what would change, write nothing")
    ap.add_argument("--apply", action="store_true", help="import, renumber: write the JSON")
    ap.add_argument("--workbook")
    ap.add_argument("--dataset")
    a = ap.parse_args()
    if a.workbook:
        config.WORKBOOK = config.Path(a.workbook).resolve()
    if a.dataset:
        config.GOLDEN_DATASET = config.Path(a.dataset).resolve()
    if a.cmd == "check":
        sys.exit(check(a.brief))
    elif a.cmd == "update":
        update(a.dry_run)
    elif a.cmd == "renumber":
        renumber(a.apply)
    else:
        import_(a.apply)


if __name__ == "__main__":
    main()
