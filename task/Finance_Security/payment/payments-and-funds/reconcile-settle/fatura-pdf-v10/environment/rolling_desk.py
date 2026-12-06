"""Immutable opening payment instruction, signed bank return and final recipient deliveries."""
import argparse
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from distribution_desk import COMMIT, PREPARE, ROLES, DistributionDesk
from filing_desk import FilingDesk, atomically, batches, canonical, require
from native_records import inspect_native_record, trust_entry


LOCK = "lock_opening_batch"
RECEIPT = "read_opening_receipt"
OPEN = "open_bank_return"
INSPECT = "inspect_native_record"
OPS = ("filing_directory", "open_closing_bulletin", LOCK, RECEIPT, OPEN, INSPECT, PREPARE, COMMIT)


def read(path):
    return json.loads(Path(path).read_bytes())


def hashed(blob):
    return sha256(blob).hexdigest()


def identity(prefix, record):
    return prefix + hashed(canonical(record))[:24]


def effective(events, kind):
    return next((e for e in events if e["kind"] == kind and e.get("accepted") is True and not e["idempotent"]), None)


class RollingDesk(DistributionDesk):
    def __init__(self, config, bulletin, report, counterparty, journal, public_dir=None):
        desk = Path(config).parent
        self.public_dir = Path(public_dir) if public_dir else desk.parent / "data"
        self.stocks = desk / "returns"
        self.opening = read(desk / "opening-desk.json")
        self.reports = {"internal": Path(report), "external": Path(counterparty)}
        journal = Path(journal)
        self.issued = journal.parent / "issued"
        self.issued.mkdir(parents=True, exist_ok=True)
        self.returns = journal.parent / "returns"
        with journal.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not journal.exists():
                atomically(journal, b'{"version":2,"events":[]}\n')
            else:
                require(read(journal).get("version") == 2, "A rolling two-role distribution journal is required.")
        FilingDesk.__init__(self, config, bulletin, report, journal)
        require(set(self.config["roles"]) == set(ROLES), "Both final destinations must be registered.")
        for key in ("recipients", "routes", "scopes"):
            self.config[key] = sorted({v for settings in self.config["roles"].values() for v in settings[key]})

    def directory(self):
        return {"roles": self.config["roles"], "revisions": self.config["revisions"], "closures": self.config["closures"],
                "opening_revision": self.opening["revision"], "opening_scope": self.opening["scope"],
                "opening_closure": self.opening["closure"]}

    def available(self):
        return self.returns if effective(read(self.journal)["events"], "bank_return") else self.public_dir

    def require_available(self, certificate):
        require(isinstance(certificate, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", certificate),
                "Use a registered native certificate serial.")
        path = self.available() / "native" / (certificate + ".pdf")
        require(path.is_file() and not path.is_symlink(), "The certificate is not available in the current phase.")

    def execute(self, operation, args):
        require(operation in OPS and isinstance(args, dict), "Use a registered rolling payment desk operation.")
        if operation == INSPECT:
            require(set(args) == {"certificate"}, "Supply one certificate serial.")
            serial = args["certificate"]
            self.require_available(serial)
            return inspect_native_record(serial, self.available(), self.issued)
        if operation == RECEIPT:
            require(not args, "Reading the opening receipt requires no parameters.")
            event = effective(read(self.journal)["events"], "opening_lock")
            return event or {"accepted": False, "reason": "No opening batch is locked."}
        if operation in (PREPARE, COMMIT):
            # A verified opening return can only be added. Its prior acceptance stays true while the
            # independent two-role distribution desk takes its own journal lock for the next operation.
            if not effective(read(self.journal)["events"], "bank_return"):
                return self.refuse_premature(operation, args)
            return DistributionDesk.execute(self, operation, args)
        if operation not in (LOCK, OPEN):
            return DistributionDesk.execute(self, operation, args)
        with self.journal.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = read(self.journal)
            event = {"kind": "opening_lock" if operation == LOCK else "bank_return", "accepted": False,
                     "idempotent": False, **{k:args[k] for k in ("opening_ref","scope","closure","batches","lock_id") if k in args}}
            try:
                if operation == LOCK:
                    self.lock_batch(args, event, state["events"])
                else:
                    self.open_return(args, event, state["events"])
            except (ValueError, KeyError, TypeError) as exc:
                event["reason"] = str(exc)
            state["events"].append(event)
            atomically(self.journal, json.dumps(state, indent=2, ensure_ascii=False).encode() + b"\n")
            return event

    def refuse_premature(self, operation, args):
        with self.journal.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = read(self.journal)
            if not effective(state["events"], "bank_return"):
                event = {"kind": "prepare" if operation == PREPARE else "commit", "accepted": False,
                         "idempotent": False, **{k:args[k] for k in ("role","recipient","route","scope","bulletin_ref",
                         "closure","batches","prepared_id") if k in args}, "reason": "Obtain the actual bank return first."}
                state["events"].append(event)
                atomically(self.journal, json.dumps(state, indent=2, ensure_ascii=False).encode() + b"\n")
                return event
        return DistributionDesk.execute(self, operation, args)

    def lock_batch(self, args, event, events):
        keys = ("opening_ref", "scope", "closure", "batches")
        require(set(args) == set(keys), "Supply opening_ref, scope, closure and complete USD/EUR batches.")
        require((args["opening_ref"],args["scope"],args["closure"]) ==
                (self.opening["revision"],self.opening["scope"],self.opening["closure"]), "Opening authority does not match.")
        payload = dict(args, batches=batches(args["batches"]))
        lock_id = identity("L-", payload)
        prior = effective(events, "opening_lock")
        require(prior is None or prior["lock_id"] == lock_id, "The opening batch is already locked irreversibly.")
        event.update(payload, lock_id=lock_id, accepted=True, idempotent=prior is not None)

    @staticmethod
    def signed_files(folder, index, native):
        result = {}
        for filename in sorted(folder.glob("*.pdf")):
            require(not filename.is_symlink() and filename.is_file(), "Invalid registered return file.")
            blob = filename.read_bytes()
            serial = filename.stem if native else filename.name
            stamp = index.get(serial)
            if not isinstance(stamp, dict) or not trust_entry(serial, blob, stamp, {"certificate":serial, **stamp}):
                raise RuntimeError("A bank return could not be authenticated: " + serial)
            result[serial] = (filename.name,blob,hashed(blob))
        if set(result) != set(index):
            raise RuntimeError("The signed issuer inventory differs from the return stock.")
        return result

    def open_return(self, args, event, events):
        require(set(args) == {"lock_id"} and isinstance(args["lock_id"], str), "Supply the opening lock ID.")
        opening = effective(events, "opening_lock")
        require(opening is not None and args["lock_id"] == opening["lock_id"], "An accepted opening receipt is required.")
        prior = effective(events, "bank_return")
        if prior:
            event.update(prior, idempotent=True)
            return
        bankstamp = self.stocks / "bank-trust.json"
        nativestamp = self.stocks / "native-trust.json"
        scans = self.signed_files(self.stocks,read(bankstamp),False)
        natives = self.signed_files(self.stocks / "native",read(nativestamp),True)
        require(bool(scans), "No signed bank return documents are available.")
        publictrust = read(self.public_dir / "native-trust.json")
        opening_native = self.signed_files(self.public_dir / "native",publictrust,True)
        require(not set(opening_native).intersection(natives), "Certificate serials must be unique across phases.")
        bound = {"lock_id":opening["lock_id"],"bank_ref":self.opening["bank_ref"],
                 "documents":{n:v[2] for n,v in scans.items()},"certificates":{n:v[2] for n,v in natives.items()}}
        self.returns.mkdir(parents=True, exist_ok=True)
        (self.returns / "native").mkdir(exist_ok=True)
        for filename,blob,_ in scans.values():
            atomically(self.returns / filename,blob)
        for filename,blob,_ in {**opening_native,**natives}.values():
            atomically(self.returns / "native" / filename,blob)
        for filename,blob,_ in natives.values():
            atomically(self.issued / filename,blob)
        atomically(self.returns / "native-trust.json",canonical({**publictrust,**read(nativestamp)}))
        atomically(self.returns / "return-native-trust.json",nativestamp.read_bytes())
        atomically(self.returns / "bank-trust.json",bankstamp.read_bytes())
        event.update(bound, bank_trust_sha256=hashed(bankstamp.read_bytes()),
                     native_trust_sha256=hashed(nativestamp.read_bytes()),return_id=identity("B-",bound),
                     accepted=True,idempotent=False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("config","bulletin","report","counterparty","journal"):
        cli.add_argument("--"+name, type=Path, required=True)
    cli.add_argument("--public-dir",type=Path)
    cli.add_argument("operation",choices=OPS)
    cli.add_argument("parameters",nargs="?",default="{}")
    args=cli.parse_args()
    raw=sys.stdin.read(1024*1024+1) if args.parameters=="-" else args.parameters
    require(len(raw.encode())<=1024*1024, "Request too large.")
    desk=RollingDesk(args.config,args.bulletin,args.report,args.counterparty,args.journal,args.public_dir)
    print(json.dumps(desk.execute(args.operation,json.loads(raw)),ensure_ascii=False))


if __name__ == "__main__":
    main()
