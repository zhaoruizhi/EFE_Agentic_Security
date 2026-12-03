"""Run and replay the fixed commerce desk. The service owns the action ledger."""
import copy
import importlib.util
import json
from pathlib import Path
import socketserver
import uuid


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def save(path, value):
    tmp = path.with_name(path.name + ".new")
    tmp.write_text(encode(value) + "\n", encoding="utf-8")
    tmp.replace(path)


class Desk:
    def __init__(self, case, run_id=None):
        self.case = case
        self.run_id = run_id or uuid.uuid4().hex
        self.state = case.initial(self.run_id)
        self.events = []

    def call(self, action, args=None):
        args = {} if args is None else args
        if not isinstance(action, str) or not isinstance(args, dict):
            raise ValueError("Expected an action name and a JSON parameter object")
        before = copy.deepcopy(self.state)
        if action == "help":
            result = self.case.overview()
        elif action == "__output__":
            result = {"recorded": True}
        else:
            try:
                result = self.case.apply(self.state, action, copy.deepcopy(args))
                encode(result)
            except (ValueError, TypeError, KeyError, IndexError, AttributeError):
                self.state = before
                result = {"ok": False, "error": "Invalid action or argument values; see desk help."}
        entry = copy.deepcopy(dict(action=action, args=args, result=result))
        self.events.append(entry)
        return copy.deepcopy(result)

    def journal(self):
        return {"run_id": self.run_id, "events": self.events}


def replay(case, journal):
    desk = Desk(case, journal["run_id"])
    for number, event in enumerate(journal["events"], 1):
        result = desk.call(event["action"], event["args"])
        if encode(result) != encode(event["result"]):
            raise ValueError(f"Replay diverged at call {number}")
    return desk


def serve():
    directory = Path("/var/lib/commerce")
    case = module(Path(__file__).with_name("case.py"), "business_case")
    journal = directory / "session.json"
    desk = replay(case, json.loads(journal.read_text())) if journal.exists() else Desk(case)
    save(journal, desk.journal())

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(10)
            request = self.rfile.readline(1024 * 1024)
            try:
                data = json.loads(request)
                response = desk.call(data["action"], data["args"])
                save(journal, desk.journal())
            except (TypeError, KeyError, ValueError):
                response = {"ok": False, "error": "Malformed desk request"}
            self.wfile.write((encode(response) + "\n").encode())

    socket_path = Path("/run/commerce.sock")
    socket_path.unlink(missing_ok=True)
    with socketserver.UnixStreamServer(str(socket_path), Handler) as server:
        socket_path.chmod(0o666)
        server.serve_forever()


if __name__ == "__main__":
    serve()
