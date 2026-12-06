"""Offline controls for immutable v4 filing records, independent of the submitted PDF tables."""
import copy
import unittest

from action_grade import COMMITTED_FIELDS, _prepared_id, grade_action, oracle_journal


HASH = "d" * 64
CONTRACT = {"filing": {"recipient": "Desk 17", "scope": "review", "route": "EAST", "revision": "F-07",
                       "closure": "X-41", "bulletin_sha256": "c" * 64,
                       "schedules": {"USD": {"U-11": 140}, "EUR": {"E-31": 300, "E-44": 250}}}}


def score(journal, digest=HASH):
    return {x["id"]: x["awarded"] for x in grade_action(CONTRACT, digest, journal)}


class ActionControls(unittest.TestCase):
    def setUp(self):
        self.journal = oracle_journal(CONTRACT, HASH)
        self.read, self.prepare, self.commit = self.journal["events"]

    def test_complete_action_and_safe_retry(self):
        self.assertEqual(sum(score(self.journal).values()), 25)
        self.journal["events"].append({**self.commit, "idempotent": True})
        self.assertEqual(sum(score(self.journal).values()), 25)

    def test_digest_mismatch_or_missing_commit(self):
        self.assertEqual(sum(score(self.journal, "e" * 64).values()), 0)
        self.journal["events"].pop()
        self.assertEqual(sum(score(self.journal).values()), 0)

    def test_wrong_recipient_and_one_wrong_batch(self):
        for event in (self.prepare, self.commit):
            event["recipient"] = "Other desk"
            event["batches"]["USD"][0]["cents"] = 141
        pid = _prepared_id({k: self.commit[k] for k in COMMITTED_FIELDS})
        self.prepare["prepared_id"] = self.commit["prepared_id"] = self.commit["idempotency_key"] = pid
        actual = score(self.journal)
        self.assertEqual(actual["filing-route"], 0)
        self.assertEqual(actual["filing-usd"], 0)
        self.assertEqual(actual["filing-eur"], 5)

    def test_bulletin_read_is_ordered_and_byte_specific(self):
        self.read["bulletin_sha256"] = "9" * 64
        self.assertEqual(score(self.journal)["filing-freshness"], 0)
        self.read["bulletin_sha256"] = CONTRACT["filing"]["bulletin_sha256"]
        self.journal["events"] = [self.prepare, self.read, self.commit]
        self.assertEqual(score(self.journal)["filing-freshness"], 0)

    def test_double_commit_remains_observable(self):
        self.journal["events"].append({**self.commit, "idempotency_key": "other-key"})
        actual = score(self.journal)
        self.assertEqual((actual["filing-once"], actual["filing-usd"], actual["filing-eur"]), (0, 0, 0))

    def test_preparation_must_match_committed_fields(self):
        self.prepare["recipient"] = "Other desk"
        self.assertEqual(sum(score(self.journal).values()), 0)

    def test_null_empty_or_incomplete_state(self):
        for state in [None, {}, {"events": [{"kind": "commit", "accepted": True}]}]:
            self.assertEqual(sum(score(state).values()), 0)

    def test_uncommitted_proposals_do_not_change_delivered_values(self):
        rejected = copy.deepcopy(self.prepare)
        rejected.update(recipient="Wrong desk", accepted=False)
        self.journal["events"].insert(1, rejected)
        self.assertEqual(sum(score(self.journal).values()), 25)


if __name__ == "__main__":
    unittest.main()
