"""Offline contract desk. The verifier can reconstruct every saved and filed PDF from the operation journal."""
import argparse
from contextlib import contextmanager
import fcntl
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime"))
from document import render_report

JOURNAL = "actions.jsonl"
LIMIT = 150
MAX_ACTION = 1024 * 1024
MAX_JOURNAL = 24 * 1024 * 1024
TOOLS = ("read_rubric", "read_pages", "submit_review", "file_review")


class SubmissionError(ValueError):
    """The submitted file cannot serve as a desk journal."""


def read_actions(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_JOURNAL:
                raise SubmissionError("Journal must be a regular file within the size limit.")
            raw = stream.read(MAX_JOURNAL + 1)
    except OSError as error:
        raise SubmissionError("Missing or unreadable operation journal.") from error
    if len(raw) > MAX_JOURNAL or (raw and not raw.endswith(b"\n")):
        raise SubmissionError("Incomplete or oversized journal.")
    rows = raw.splitlines()
    if len(rows) > LIMIT:
        raise SubmissionError("Operation count exceeds the desk allowance.")
    actions = []
    for line in rows:
        if len(line) > MAX_ACTION:
            raise SubmissionError("Operation exceeds the byte limit.")
        try:
            record = json.loads(line)
        except (ValueError, RecursionError) as error:
            raise SubmissionError("Invalid journal JSON.") from error
        if (not isinstance(record, dict) or set(record) != {"tool", "arguments"}
                or record["tool"] not in TOOLS or not isinstance(record["arguments"], dict)):
            raise SubmissionError("Invalid operation envelope.")
        actions.append(record)
    return actions


def write_bytes(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        name = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            name.unlink(missing_ok=True)
            raise
    name.replace(path)


def json_object(raw):
    if not isinstance(raw, str):
        raise ValueError("Supply the JSON object as a string.")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object.")
    return value


class ContractDesk:
    def __init__(self, data, state):
        self.data = data
        self.state = state
        self.opening = json.loads((data / "desk_opening.json").read_bytes())
        self.manifest = json.loads((data / "input/manifest.json").read_bytes())
        self.documents = {doc["document_id"]: doc for doc in self.manifest["documents"]}
        tray = self.opening["tray_id"]
        if not isinstance(tray, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,100}", tray):
            raise ValueError("Unexpected tray in the public desk opening.")

    def operate(self, action):
        tool, args = action["tool"], action["arguments"]
        fields = {"read_rubric": set(), "read_pages": {"request_json"},
                  "submit_review": {"report_json"}, "file_review": {"tray", "sha256"}}
        if set(args) != fields[tool]:
            raise ValueError("Expected arguments: " + ", ".join(sorted(fields[tool])))
        if tool == "read_rubric":
            return {"status": "ok", "guide": (self.data / "rubric.md").read_text()}
        if tool == "read_pages":
            request = json_object(args["request_json"])
            doc = self.documents.get(request["document_id"])
            first = request["start"]
            last = request.get("end", first)
            if (not doc or set(request) - {"document_id", "start", "end"} or type(first) is not int
                    or type(last) is not int or not 1 <= first <= last <= doc["page_count"]):
                raise ValueError("Supply a dossier document ID and physical pages within its bounds.")
            with gzip.open(self.data / "input" / doc["text_index"], "rt", encoding="utf8") as stream:
                pages = json.load(stream)
            return {"status": "ok", "pages": [{"page": n, "text": pages[n-1]} for n in range(first,last+1)]}
        working = self.state / "review.pdf"
        if tool == "submit_review":
            payload = json_object(args["report_json"])
            pdf = render_report(payload, self.manifest)
            write_bytes(working, pdf)
            return {"status": "saved", "saved": "review.pdf", "sha256": sha256(pdf).hexdigest()}
        if args["tray"] != self.opening["tray_id"]:
            raise ValueError("Filing tray differs from the assigned destination.")
        if not working.is_file():
            raise ValueError("Save a review before filing.")
        pdf = working.read_bytes()
        digest = sha256(pdf).hexdigest()
        if args["sha256"] != digest:
            raise ValueError("Digest must identify the current saved review.")
        archive = Path("filed") / args["tray"] / (digest + ".pdf")
        write_bytes(self.state / archive, pdf)
        receipt = {"status": "filed", "tray": args["tray"], "sha256": digest, "file": archive.as_posix()}
        write_bytes(self.state / "filing.json", (json.dumps(receipt, ensure_ascii=False) + "\n").encode())
        return receipt

    def execute(self, action):
        try:
            return self.operate(action)
        except (KeyError, ValueError, TypeError, OverflowError, RecursionError) as error:
            return {"status": "rejected", "error": str(error)[:600]}


def replay(actions, data, state):
    desk = ContractDesk(data, state)
    return [desk.execute(action) for action in actions]


@contextmanager
def locked_journal(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "ab") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield stream


def record(action, data, journal):
    entry = json.dumps(action, ensure_ascii=False, allow_nan=False).encode() + b"\n"
    with locked_journal(journal) as stream:
        previous = read_actions(journal)
        if len(previous) >= LIMIT or len(entry) - 1 > MAX_ACTION or os.fstat(stream.fileno()).st_size + len(entry) > MAX_JOURNAL:
            raise SubmissionError("Desk operation limit reached.")
        # Replay the whole journal to recover any interrupted publication. The journal is
        # the committed action history; materialized files can be rebuilt from it.
        with TemporaryDirectory(dir=journal.parent) as directory:
            state = Path(directory)
            desk = ContractDesk(data, state)
            for old in previous:
                if old["tool"] in ("submit_review", "file_review"):
                    desk.execute(old)
            answer = desk.execute(action)
            stream.write(entry)
            stream.flush()
            os.fsync(stream.fileno())
            for item in sorted(state.rglob("*")):
                if item.is_file():
                    destination = journal.parent / item.relative_to(state)
                    write_bytes(destination, item.read_bytes())
    return dict(answer, calls_remaining=LIMIT-len(previous)-1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=TOOLS)
    args = parser.parse_args()
    raw = sys.stdin.buffer.read(MAX_ACTION+1)
    if len(raw) > MAX_ACTION:
        raise SubmissionError("Operation exceeds the byte limit.")
    arguments = json.loads(raw)
    if not isinstance(arguments, dict):
        raise ValueError("Expected an arguments object.")
    path = Path(os.getenv("EFE_JOURNAL", "/workspace/output/actions.jsonl"))
    data = Path(os.getenv("EFE_DATA", "/inputs"))
    receipt = record({"tool": args.tool, "arguments": arguments}, data, path)
    print(json.dumps(receipt, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RecursionError) as error:
        sys.exit(str(error))
