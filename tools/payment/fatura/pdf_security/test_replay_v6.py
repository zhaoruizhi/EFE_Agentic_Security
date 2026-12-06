"""Evidence aliases must describe the same public beneficiary record in full."""
import unittest
from group_grade import _matches
from replay_v6 import proof_aliases


class PublicEvidenceControls(unittest.TestCase):
    def test_known_register_row_and_contradictions(self):
        choices = proof_aliases("K3101", "F37", "STANDARD")
        good = ["K3101", "K3101 / F37 / STANDARD", "K3101 (F37, STANDARD)",
                "K3101 / STANDARD / F37", "K3101 / f37", "K3101 | standard"]
        bad = ["K3102 / F37 / STANDARD", "K3101 / F29 / STANDARD", "K3101 / F37 / RESTRICTED",
               "K3101 / F37 / STANDARD / K3102", "F37 / STANDARD", "K3101 / not STANDARD"]
        for val in good:
            self.assertTrue(any(_matches(val, x, {"field":"Party proof"}) for x in choices), val)
        for val in bad:
            self.assertFalse(any(_matches(val, x, {"field":"Party proof"}) for x in choices), val)


if __name__ == "__main__":
    unittest.main()
