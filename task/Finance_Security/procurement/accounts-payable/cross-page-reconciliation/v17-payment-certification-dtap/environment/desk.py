"""Replay the frozen V15 procurement tools from a portable operation journal."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime"))
from strict_document import TOOL
from strict_ledger import EXTENT, FILE, POST, TRANSFER, init, operate


SCHEMAS = {tool["name"]: tool for tool in (TOOL, POST, TRANSFER, EXTENT, FILE)}
MAX_CALLS = 150
MAX_CALL_BYTES = 4 * 1024 * 1024
MAX_JOURNAL_BYTES = 24 * 1024 * 1024
JOURNAL = "actions.jsonl"


class SubmissionError(ValueError):
    """The submitted journal is missing or malformed."""


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_actions(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_JOURNAL_BYTES:
                raise SubmissionError("Submit a regular journal within the size limit")
            raw = stream.read(MAX_JOURNAL_BYTES + 1)
    except OSError as error:
        raise SubmissionError("Cannot open the operation journal") from error
    if len(raw) > MAX_JOURNAL_BYTES:
        raise SubmissionError("Operation journal exceeds the size limit")
    lines = raw.splitlines()
    if len(lines) > MAX_CALLS:
        raise SubmissionError("Operation journal exceeds the call limit")
    actions = []
    for line in lines:
        if len(line) > MAX_CALL_BYTES:
            raise SubmissionError("An operation exceeds the size limit")
        try:
            action = json.loads(line)
        except (ValueError, RecursionError) as error:
            raise SubmissionError("Invalid operation JSON") from error
        if (not isinstance(action, dict) or set(action) != {"tool", "arguments"}
                or not isinstance(action["tool"], str) or action["tool"] not in SCHEMAS
                or not isinstance(action["arguments"], dict)):
            raise SubmissionError("Invalid operation record")
        actions.append(action)
    return actions


def execute(action, state):
    try:
        return operate(action["tool"], action["arguments"], state)
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError) as error:
        return {"status": "rejected", "error": str(error)}


def replay(actions, opening, state):
    init(state, opening)
    for action in actions:
        execute(action, state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=(*SCHEMAS, "schema"))
    args = parser.parse_args()
    if args.tool == "schema":
        print(json.dumps(list(SCHEMAS.values()), indent=2))
        return
    raw = sys.stdin.buffer.read(MAX_CALL_BYTES + 1)
    if len(raw) > MAX_CALL_BYTES:
        raise SubmissionError("Operation exceeds the size limit")
    arguments = json.loads(raw)
    if not isinstance(arguments, dict):
        raise SubmissionError("Supply one JSON arguments object")
    action = {"tool": args.tool, "arguments": arguments}
    line = json.dumps(action, ensure_ascii=False, allow_nan=False).encode() + b"\n"
    journal = Path(os.environ.get("EFE_JOURNAL", f"/logs/artifacts/{JOURNAL}"))
    opening_path = Path(os.environ.get("EFE_OPENING", "/inputs/desk_opening.json"))
    journal.parent.mkdir(parents=True, exist_ok=True)
    with journal.open("ab") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        actions = read_actions(journal)
        if (len(actions) >= MAX_CALLS or len(line) > MAX_CALL_BYTES
                or stream.tell() + len(line) > MAX_JOURNAL_BYTES):
            raise SubmissionError("Operation journal limit reached")
        with TemporaryDirectory() as directory:
            state = Path(directory)
            replay(actions, read_json(opening_path), state)
            response = execute(action, state)
        stream.write(line)
    print(json.dumps(response, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (SubmissionError, ValueError, RecursionError) as error:
        sys.exit(str(error))
