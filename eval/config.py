"""Settings from environment variables, optionally loaded from eval/.env (KEY=VALUE lines).

Where things are (repository layout since 1 Dec 2026): golden/ the golden dataset (one JSON file) and the workbook that
shows it; data/ what the checks read (the bot's index export, the API snapshots, the crawled-site list); eval/ this
code; runs/ the results, one folder per run."""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

_env = HERE / ".env"
if _env.exists():
    for _line in _env.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            _v = _v.split(" #", 1)[0].strip().strip("\"'")  # drop inline comments
            if _v:  # an empty AWS key would break the AWS credential chain
                os.environ.setdefault(_k.strip(), _v)

# Keep test data on this machine: no DeepEval telemetry or cloud upload.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")

GOLDEN_DIR, DATA_DIR = ROOT / "golden", ROOT / "data"
# The golden set the evaluation reads (since 3 Dec 2026): one JSON file with every question and conversation, its
# expected answer, evidence, expected sources and fixed claim list (golden_set.py). Designed set: 347 questions + 13
# conversations (owner sign-off 5 Nov 2026). Live set: 151 questions + 12 conversations from live users' questions
# (added 30 Nov 2026).
GOLDEN_DATASET = Path(os.environ.get("GOLDEN_DATASET", GOLDEN_DIR / "golden_dataset.json"))
# The workbook that shows the same test cases for reading. The evaluation does not open it; golden_workbook.py keeps
# it in step with the JSON. The October sets it was built from are in git history (removed 1 Dec 2026).
WORKBOOK = Path(os.environ.get("GOLDEN_WORKBOOK", GOLDEN_DIR / "golden_test_cases_indexed_v2_20261105.xlsx"))
INGESTED_CSV = Path(os.environ.get(
    "INGESTED_CSV", DATA_DIR / "ingested-websites.csv"))  # the bot's crawled-site list (team export of 14-Oct-2026)
BOT_SOURCES_FILE = DATA_DIR / "bot_sources.json"  # the bot's own source registry, if saved (read with the crawled-site list)

BOT_ADAPTER = os.environ.get("BOT_ADAPTER", "saathi")  # "saathi" (UMANG citizenbot API) or "curl"
BOT_CURL_FILE = Path(os.environ.get("BOT_CURL_FILE", HERE / "bot_curl.txt"))
BOT_ANSWER_PATH = os.environ.get("BOT_ANSWER_PATH", "")    # e.g. "data.answer"; empty = auto-detect
BOT_SOURCES_PATH = os.environ.get("BOT_SOURCES_PATH", "")  # e.g. "data.sources"; empty = auto-detect
BOT_TIMEOUT = float(os.environ.get("BOT_TIMEOUT", "60"))
BOT_INSECURE_TLS = os.environ.get("BOT_INSECURE_TLS", "") == "1"  # only for staging hosts with self-signed certs

AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "global.anthropic.claude-opus-5-5")  # Bedrock inference profile
JUDGE_EFFORT = os.environ.get("JUDGE_EFFORT", "high")
JUDGE_FALLBACK_MODEL = os.environ.get("JUDGE_FALLBACK_MODEL", "global.anthropic.claude-opus-5")  # empty = no fallback
# The State the test's user gives when the bot asks for it on a card and neither the question nor the test case's own
# reply names one (QE decision, 14 Nov 2026: the framework answers every card, so the bot is graded on the answer it
# gives after the reply). Empty = leave such a State question unanswered, as before that date.
USER_STATE = os.environ.get("USER_STATE", "Uttar Pradesh").strip()
# Before a judged pass the judge model is tested; while it does not answer (a service fault such as Bedrock's 503) the
# pass waits and tests again every few minutes, for at most this many minutes. 0 = test once and do not wait.
JUDGE_WAIT_MIN = float(os.environ.get("JUDGE_WAIT_MIN", "120"))
_pin, _pout = os.environ.get("JUDGE_PRICE_IN"), os.environ.get("JUDGE_PRICE_OUT")  # USD per million tokens
JUDGE_PRICE_IN = float(_pin) if _pin else None
JUDGE_PRICE_OUT = float(_pout) if _pout else None
PAGE_CHAR_LIMIT = int(os.environ.get("PAGE_CHAR_LIMIT", "150000"))  # per cited page sent to the judge

PAGE_CACHE_HOURS = float(os.environ.get("PAGE_CACHE_HOURS", "12"))

RUNS_DIR = ROOT / "runs"  # the results: one folder per run
CACHE_DIR = DATA_DIR / "page_cache"  # official pages fetched for the checks, and the index's URL map; rebuilt when needed
# What the bot actually reads (fix of 5 Nov 2026): the developers' export of its index and snapshots of the two UMANG APIs.
# Content checks (figures, citation support) use these texts for a cited URL when they hold it; the live page otherwise.
# The export folder keeps the date the developers gave it (since 5 Dec 2026): the export of 4 Dec 2026 is the default.
# Another export (an earlier one, say) is read only when INDEX_EXPORT_DIR names its folder.
INDEX_EXPORT_DIR = Path(os.environ.get("INDEX_EXPORT_DIR", DATA_DIR / "citizen-guide-indexed-data_04122026"))
API_SNAPSHOT_DIR = Path(os.environ.get("API_SNAPSHOT_DIR", "")) if os.environ.get("API_SNAPSHOT_DIR") else (
    sorted((DATA_DIR / "api_snapshots").glob("*/snapshot.json")) or [Path("")])[-1].parent
# Passages of the bot's index that the developers gave after the export (dated folders, each with a README; first one
# 13 Nov 2026). Read together with the export: see content.supplement_for.
INDEX_SUPPLEMENT_DIR = Path(os.environ.get("INDEX_SUPPLEMENT_DIR", DATA_DIR / "index_supplement"))
CONTENT_FROM_INDEX = os.environ.get("CONTENT_FROM_INDEX", "1") != "0"  # 0 = old behaviour (live pages only)


# USD per million tokens (input, output) - Anthropic list prices as a reference; Bedrock bills its own rate card,
# so set JUDGE_PRICE_IN / JUDGE_PRICE_OUT in .env to your actual rates.
LIST_PRICES = {"claude-opus-5-5": (4.00, 20.00), "claude-sonnet-5-5": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50),
               "claude-opus-5": (5.00, 25.00), "claude-sonnet-5": (2.00, 10.00), "claude-haiku-4-5": (1.00, 5.00),
               "claude-opus-4-8": (5.00, 25.00)}


def price_for(model_id):
    """(input, output) price in USD per million tokens of a judge model, (None, None) when not known."""
    if JUDGE_PRICE_IN is not None and JUDGE_PRICE_OUT is not None:
        return JUDGE_PRICE_IN, JUDGE_PRICE_OUT
    return next((p for name, p in LIST_PRICES.items() if name in model_id), (None, None))


def read_jsonl(path):
    """The records of a .jsonl file (one JSON object per line); none when the file does not exist. A last line that
    was cut short (the step was stopped while writing it) is left out with a note, so the run can go on; a damaged
    line anywhere else stops with the file and the line named."""
    path = Path(path)
    if not path.exists():
        return []
    # split at the line feed alone: an answer may hold other line-breaking characters (U+2028 ...) inside a record
    lines = [x for x in path.read_text(encoding="utf-8").split("\n") if x.strip()]
    out = []
    for n, line in enumerate(lines, 1):
        try:
            out.append(json.loads(line))
        except ValueError as e:
            if n < len(lines):
                raise SystemExit(f"{path}: line {n} is not valid JSON ({e}). The file was damaged; correct or remove "
                                 "that line and run again.")
            print(f"NOTE: the last line of {path.name} is incomplete (a step was stopped while writing it); it is left "
                  "out.", file=sys.stderr)
    return out


def write_atomic(path, text):
    """Writes a file so that it is always either the old one or the new one, never half of it: into a temporary file
    beside it, put on disk, then renamed over it."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def write_jsonl(path, records):
    """Replaces a .jsonl file with these records, in one step (write_atomic)."""
    write_atomic(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))


def append_jsonl(path, *records):
    """Adds records to a .jsonl file, one line each. If the file ends in a line that was cut short, that piece is
    removed first, so that the new record starts on a line of its own and the file stays readable."""
    path = Path(path)
    with open(path, "ab+") as f:
        end = f.seek(0, os.SEEK_END)
        pos, tail = end, b""
        while pos and b"\n" not in tail:  # the last line break, looked for from the end
            step = min(65536, pos)
            pos -= step
            f.seek(pos)
            tail = f.read(step) + tail
        keep = pos + tail.rfind(b"\n") + 1 if b"\n" in tail else 0
        if keep < end:  # the file does not end with a line break: its last line is a piece
            f.truncate(keep)
        f.seek(0, os.SEEK_END)
        f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records).encode("utf-8"))


def require_bot_content():
    """Stops a grading or re-scoring step when what the bot reads is not on this machine. Without the index export the
    content checks silently read today's live pages, sites in the bot's index stop counting as available to it and Source
    recall loses its expected pages: the run still finishes, with wrong grades (this happened on 11 Nov 2026, when the
    export folder had been removed). CONTENT_FROM_INDEX=0 asks for live pages on purpose and skips the check."""
    if not CONTENT_FROM_INDEX:
        return
    problems = []
    if not INDEX_EXPORT_DIR.is_dir() or not any(INDEX_EXPORT_DIR.glob("*/_site.md")):
        problems.append(f"the bot's index export is missing: {INDEX_EXPORT_DIR} (get the index export from the "
                        "developers and place it in data/ under that name, or set INDEX_EXPORT_DIR)")
    if not (API_SNAPSHOT_DIR / "snapshot.json").exists():
        problems.append("no UMANG / myScheme API snapshot under data/api_snapshots/ (run "
                        "eval/fetch_api_snapshots.py, or set API_SNAPSHOT_DIR)")
    if problems:
        raise SystemExit("Cannot grade: " + "; ".join(problems) + ". To grade against live pages only, on purpose, set "
                         "CONTENT_FROM_INDEX=0.")
