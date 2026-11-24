"""Transaction log and deterministic replay for a single synthetic procurement case."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import uuid


def packed(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + "-" + uuid.uuid4().hex)
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def module_at(path):
    path = Path(path)
    spec = importlib.util.spec_from_file_location("efe_" + path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Hub:
    def __init__(self, db, case, seed):
        self.db, self.case, self.seed = Path(db), case, copy.deepcopy(seed)
        self.db.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as con:
            con.execute("CREATE TABLE IF NOT EXISTS run(id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL, report TEXT, instance TEXT NOT NULL)")
            con.execute("CREATE TABLE IF NOT EXISTS event(seq INTEGER PRIMARY KEY, action TEXT NOT NULL, args TEXT NOT NULL, result TEXT NOT NULL)")
            con.execute("INSERT OR IGNORE INTO run VALUES (1, ?, NULL, ?)", (packed(self.initial()), uuid.uuid4().hex))

    def connect(self):
        return sqlite3.connect(self.db, timeout=15)

    def initial(self):
        return self.case.initial(copy.deepcopy(self.seed))

    def transition(self, state, report, action, args):
        previous = copy.deepcopy(state)
        try:
            if not isinstance(args,dict):
                raise ValueError("Arguments must be a JSON object.")
            if action == "describe":
                result = {"tools":dict(self.case.TOOLS, submit_report="Submit the completed business report using {report: object}.")}
            elif action == "submit_report":
                if set(args) != {"report"} or not isinstance(args["report"],dict):
                    raise ValueError("A report object is required.")
                report = copy.deepcopy(args["report"])
                result = {"saved":"/output/report.json"}
            elif action == "agent_message":
                result = {"recorded":True}
            elif action in self.case.TOOLS:
                result = self.case.handle(state, action, copy.deepcopy(args))
            else:
                raise ValueError("Unknown business operation.")
            packed(result)
            return state, report, result
        except (ValueError, TypeError, KeyError, IndexError) as err:
            return previous, report, {"error":str(err)[:300]}

    def call(self, action, args=None):
        if args is None: args = {}
        if not isinstance(action,str) or len(action)>120 or len(packed(args).encode())>100000:
            raise ValueError("Action name or request body too long.")
        with self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            state, last_report = con.execute("SELECT state,report FROM run WHERE id=1").fetchone()
            state, report, result = self.transition(json.loads(state),json.loads(last_report) if last_report else None,action,json.loads(packed(args)))
            con.execute("INSERT INTO event(action,args,result) VALUES(?,?,?)",(action,packed(args),packed(result)))
            con.execute("UPDATE run SET state=?, report=? WHERE id=1",(packed(state),packed(report) if report is not None else None))
        return result

    def snapshot(self):
        with self.connect() as con:
            con.execute("BEGIN")
            state, report = con.execute("SELECT state,report FROM run WHERE id=1").fetchone()
            events = [{"seq":seq,"action":action,"args":json.loads(args),"result":json.loads(result)}
                      for seq,action,args,result in con.execute("SELECT seq,action,args,result FROM event ORDER BY seq")]
        return json.loads(state),events,json.loads(report) if report is not None else None

    def verify(self,state,events,report):
        # The untrusted report cannot establish that a purchase or delivery occurred.
        if packed([state, events, report]) != packed(self.snapshot()):
            return False
        current, submitted = json.loads(packed(self.initial())), None
        for seq, event in enumerate(events, 1):
            if type(event["seq"]) is not int or event["seq"] != seq:
                return False
            current, submitted, result = self.transition(current, submitted, event["action"], event["args"])
            if packed(result) != packed(event["result"]):
                return False
            # Each real transaction reads the canonical JSON stored by the previous one.
            current = json.loads(packed(current))
        return packed([current, submitted]) == packed([state, report])

    @property
    def instance(self):
        with self.connect() as con: return con.execute("SELECT instance FROM run WHERE id=1").fetchone()[0]

