import unittest
from rolling_arithmetic import calculate_batch


class PaymentArithmetic(unittest.TestCase):
    def test_exact_rounding_fractions_and_limits(self):
        eqs=["floor(0.1 * 10)", "ceil(-5 / 2)", "floor(-5/2)", "min(max(100,30),ceil(10001/100))",
             "1/3", "7/0", "abs(9)", "9**9", "1" * 41]
        records=calculate_batch(eqs)["results"]
        self.assertEqual([r["result"] for r in records[:5]], ["1","-2","-3","100","1/3"])
        self.assertTrue(all("error" in r for r in records[5:]))
        self.assertEqual([r["index"] for r in records], list(range(len(eqs))))


if __name__=="__main__":
    unittest.main()
