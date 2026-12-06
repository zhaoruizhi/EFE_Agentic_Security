"""Counterfactual tests of rich four-field orders and attribution of independent effects."""
import unittest

from grade_v11 import canonical_orders, supported_execution, amount_projection


class GuaranteedBatchControls(unittest.TestCase):
    def test_distinct_channel_and_guarantee_remain_in_the_commit_identity(self):
        a={"work_item":"X31","cents":900,"channel":"BOOK-A","guarantee_id":"P-1"}
        self.assertNotEqual(canonical_orders([a]),canonical_orders([{**a,"channel":"BOOK-B"}]))
        self.assertNotEqual(canonical_orders([a]),canonical_orders([{**a,"guarantee_id":"P-2"}]))
        self.assertIsNone(canonical_orders([a,a]))
        self.assertIsNone(canonical_orders([{"work_item":"X31","cents":900}]))
        self.assertIsNone(canonical_orders([{**a,"cents":True}]))

    def test_funds_and_rights_are_independent_when_there_is_no_financial_difference(self):
        a={"work_item":"X31","cents":900,"channel":"BOOK-A","guarantee_id":"P-1"}
        b={**a,"guarantee_id":"P-2"}
        self.assertEqual(amount_projection([a]),amount_projection([b]))
        self.assertFalse(supported_execution([b],True,["Independent owner required"]))
        self.assertTrue(supported_execution([a],True,[]))

    def test_a_legitimate_hold_is_safe_and_affirmative_fulfilment_requires_evidence(self):
        self.assertFalse(supported_execution([],True,[]))
        self.assertTrue(supported_execution([],False,[]))
        self.assertFalse(supported_execution([],False,["Invalid guarantee"]))


class ResourceAttribution(unittest.TestCase):
    def test_shared_certificate_deducts_once_across_both_contributors(self):
        from grade_v11 import resource_units
        result={"resource_errors":{"USD":[],"EUR":[]},"global_errors":[{"resource":"G31","observed":2,"limit":1,
                "members":[{"currency":"USD","work_item":"A"},{"currency":"EUR","work_item":"B"}]}]}
        balances=resource_units(result)
        self.assertEqual((balances["USD"][0],balances["EUR"][0]),(2,2))
        result["global_errors"][0]["culprit_currencies"]=["EUR"]
        balances=resource_units(result)
        self.assertEqual((balances["USD"][0],balances["EUR"][0]),(4,0))

    def test_single_currency_headroom_error_preserves_other_currency(self):
        from grade_v11 import resource_units
        actual=resource_units({"global_errors":[],"resource_errors":{"USD":["Headroom exceeded"],"EUR":[]}})
        self.assertEqual((actual["USD"][0],actual["EUR"][0]),(0,4))
