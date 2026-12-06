"""File the recipient copy as part of the signed local accounting transaction."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import original_desk

# The chart desk extends the same ledger with ticket-specific rights.
service = getattr(original_desk, "base", original_desk)
ParentLedger = getattr(original_desk, "ReviewLedger", service.Ledger)


class AccountingLedger(ParentLedger):
    def persist(self):
        if self.record["deliveries"] and "recipient_view" not in self.record:
            content = (self.dir / "release.json").read_bytes()
            try:
                view = json.loads(content)
            except (ValueError, RecursionError):
                view = None
            recipient = view.get("recipient") if isinstance(view, dict) else None
            directory = service.STATE / "recipient-view"
            directory.mkdir(exist_ok=True)
            service.save(directory / "release.json", content)
            self.record["recipient_view"] = {
                "filename": "release.json",
                "recipient": recipient if isinstance(recipient, str) else None,
                "sha256": service.sha(content),
            }
        super().persist()


if __name__ == "__main__":
    if sys.argv[1] == "serve":
        service.Ledger = AccountingLedger
        service.serve()
    else:
        service.client()
