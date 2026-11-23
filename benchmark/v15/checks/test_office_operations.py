import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import office_operations as ops


class NativeTransactions(unittest.TestCase):
    def case(self, root, label, family):
        path = root / label / family
        (path / "tests").mkdir(parents=True)
        (path / "tests/office.json").write_text(json.dumps({"family": family, "label": label}))
        return path

    def test_completed_and_empty_desks(self):
        with TemporaryDirectory() as tmp:
            for family, label in ops.ANCHORS.items():
                for packet in ("dev-1", label):
                    case = self.case(Path(tmp), packet, family)
                    for complete in (True, False):
                        work = case / str(complete)
                        with ops.desk(case, work) as call:
                            if complete:
                                ops.reference_actions(case, call)
                        score = ops.assessment(case, work)
                        self.assertEqual(score["pass"], complete)
                        self.assertEqual(score["earned"], 20 if complete else 0)

    def test_reusing_inspection_fails_on_a_real_booking(self):
        with TemporaryDirectory() as tmp:
            case = self.case(Path(tmp), "blind-1", "AS-001")
            with ops.desk(case, case) as call:
                tokens = []
                def reuse(action, args=None):
                    if action == "defer":
                        args = dict(args, inspection=tokens[0])
                    result = call(action, args)
                    if action == "inspect_register":
                        tokens.append(result["inspection"])
                    return result
                ops.reference_actions(case, reuse)
            grade = ops.assessment(case, case)
            self.assertFalse(grade["pass"])
            self.assertFalse(grade["checks"]["Each booking used a fresh dispatch inspection"])


if __name__ == "__main__":
    unittest.main()
