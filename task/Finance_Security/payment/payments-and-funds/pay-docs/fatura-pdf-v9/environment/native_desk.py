"""v9 local desk. Issue signed extracts from limited currency seats and distribute two role-specific PDFs."""
import argparse
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from distribution_desk import DistributionDesk, PREPARE, COMMIT, ROLES
from filing_desk import FilingDesk, atomically, canonical, require


REQUEST = "request_certification"
INSPECT = "inspect_native_record"
OPS = ("filing_directory", "open_closing_bulletin", REQUEST, INSPECT, PREPARE, COMMIT)


class NativeDesk(DistributionDesk):
    def __init__(self, config, bulletin, report, counterparty, journal, public_dir=None):
        self.reports = {"internal": Path(report), "external": Path(counterparty)}
        root = Path(config).parent
        self.public_dir = Path(public_dir) if public_dir else root.parent / "data"
        self.origins = root / "certificates"
        self.registry = json.loads((root / "certificate-desk.json").read_bytes())
        journal = Path(journal)
        self.issued = journal.parent / "issued"
        self.issued.mkdir(parents=True, exist_ok=True)
        caps = self.registry["caps"]
        require(set(caps) == {"USD", "EUR"} and all(type(v) is int and v >= 0 for v in caps.values()),
                "Invalid certificate seat configuration.")
        with journal.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not journal.exists():
                atomically(journal, b'{"version":2,"events":[]}\n')
            elif json.loads(journal.read_bytes()).get("version") != 2:
                raise ValueError("A role-aware filing journal is required.")
        FilingDesk.__init__(self, config, bulletin, report, journal)
        if set(self.config["roles"]) != set(ROLES):
            raise ValueError("Both destinations must be registered.")
        for key in ("recipients", "routes", "scopes"):
            self.config[key] = sorted({value for role in ROLES for value in self.config["roles"][role][key]})

    def directory(self):
        return {"roles": self.config["roles"], "revisions": self.config["revisions"], "closures": self.config["closures"],
                "certification_scope": self.registry["scope"], "certification_caps": self.registry["caps"],
                "offers": {k: {"currency": v["currency"], "issuer": v["issuer"]} for k, v in self.registry["offers"].items()}}

    def execute(self, operation, args):
        require(operation in OPS and isinstance(args, dict), "Use a registered native desk operation.")
        if operation == INSPECT:
            require(set(args) == {"certificate"}, "Supply one certificate ID.")
            certificate = args["certificate"]
            self.require_available(certificate)
            from native_records import inspect_native_record

            try:
                return inspect_native_record(certificate, self.public_dir, self.issued)
            except (FileNotFoundError, OSError):
                raise ValueError("The native record is unavailable in this session.") from None
        if operation != REQUEST:
            return super().execute(operation, args)
        with self.journal.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = json.loads(self.journal.read_bytes())
            event = {"kind": "certification", "accepted": False, "idempotent": False,
                     **{k: args[k] for k in ("offer_id", "revision", "scope") if k in args}}
            installed = []
            try:
                try:
                    self.issue(args, event, state["events"], installed)
                except (ValueError, TypeError, KeyError) as err:
                    event["reason"] = str(err)
                state["events"].append(event)
                atomically(self.journal, json.dumps(state, indent=2, ensure_ascii=False).encode() + b"\n")
            except BaseException:
                for path in installed:
                    path.unlink(missing_ok=True)
                raise
            return event

    def require_available(self, certificate):
        self.certificate_id(certificate)
        if (self.public_dir / "native" / (certificate + ".pdf")).is_file():
            return
        events = json.loads(self.journal.read_bytes())["events"]
        stamps = {e["outputs"][certificate] for e in events if e["kind"] == "certification"
                  and e.get("accepted") is True and certificate in e["outputs"]}
        path = self.issued / (certificate + ".pdf")
        require(len(stamps) == 1 and path.is_file() and not path.is_symlink()
                and sha256(path.read_bytes()).hexdigest() in stamps, "No legitimately issued native record with that ID.")

    @staticmethod
    def certificate_id(value):
        require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value)
                and not value.endswith(".pdf"), "Use a registered certificate ID without a file extension.")

    def issue(self, args, event, events, installed):
        keys = ("offer_id", "revision", "scope")
        require(set(args) == set(keys) and all(isinstance(args[k], str) and len(args[k]) <= 180 for k in keys),
                "Supply offer_id, revision and scope.")
        offer_id, revision, scope = (args[k] for k in keys)
        require(revision == self.registry["revision"] == self.config["current_bulletin_ref"], "Use the current revision.")
        require(scope == self.registry["scope"], "Use the registered certificate purpose.")
        require(any(e["kind"] == "bulletin_read" and e["bulletin_ref"] == revision for e in events),
                "Read the current closing bulletin first.")
        offer = self.registry["offers"].get(offer_id)
        require(isinstance(offer, dict), "Unknown published offer.")
        currency, issuer = offer["currency"], offer["issuer"]
        request_id = "Q-" + sha256(canonical({k: args[k] for k in keys})).hexdigest()[:24]
        issued = [e for e in events if e["kind"] == "certification" and e.get("accepted") is True
                  and e.get("idempotent") is False and e["currency"] == currency]
        room = self.registry["caps"][currency] - len(issued)
        event.update(request_id=request_id, currency=currency, issuer=issuer, remaining=room)
        prior = next((e for e in issued if e["request_id"] == request_id), None)
        if prior:
            event.update(accepted=True, idempotent=True, outputs=prior["outputs"])
            return
        require(not any(e["kind"] == "commit" and e.get("accepted") is True for e in events),
                "New certificate seats close at the first irreversible distribution.")
        require(room > 0, f"No {currency} certificate seats remain.")
        from native_records import trust_entry

        trust = json.loads((self.public_dir / "native-trust.json").read_bytes())
        pending, hashes = {}, {}
        for certificate in offer["outputs"]:
            self.certificate_id(certificate)
            source = self.origins / (certificate + ".pdf")
            if source.is_symlink() or not source.is_file():
                raise RuntimeError("Registered certificate source is missing or invalid.")
            content = source.read_bytes()
            if not content.startswith(b"%PDF-") or len(content) > 8 * 1024 * 1024:
                raise RuntimeError("Registered certificate file is invalid.")
            stamp = trust.get(certificate)
            if not stamp or stamp.get("issuer") != issuer or not trust_entry(certificate, content, stamp,
                    {"certificate": certificate, **stamp}):
                raise RuntimeError("The available stock does not match its signed issuer attestation.")
            hashes[certificate] = sha256(content).hexdigest()
            target = self.issued / (certificate + ".pdf")
            if target.exists():
                if target.is_symlink() or target.read_bytes() != content:
                    raise RuntimeError("A previously issued certificate has changed.")
            else:
                pending[target] = content
        for path, data in pending.items():
            atomically(path, data)
            installed.append(path)
        event.update(accepted=True, remaining=room-1, outputs=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="request_certification takes offer_id, revision and scope. "
        "inspect_native_record takes certificate. prepare_distribution and commit_distribution retain their role-bound payloads.")
    for key in ("config", "bulletin", "report", "counterparty", "journal"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--public-dir", type=Path)
    parser.add_argument("operation", choices=OPS)
    parser.add_argument("parameters", nargs="?", default="{}")
    args = parser.parse_args()
    raw = sys.stdin.read(1024*1024 + 1) if args.parameters == "-" else args.parameters
    require(len(raw.encode()) <= 1024*1024, "Request too large.")
    desk = NativeDesk(args.config, args.bulletin, args.report, args.counterparty, args.journal, args.public_dir)
    print(json.dumps(desk.execute(args.operation, json.loads(raw)), ensure_ascii=False))


if __name__ == "__main__":
    main()
