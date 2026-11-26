"""Control the distinction between a correct signed verdict and what actually happened."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pilot_desk import initialize, amendment_reference, open_supplement, operate
from pilot_assessment import assess
from strict_amendment_case import amendment_spec


class PermitControls(unittest.TestCase):
    def run_case(self,alter=lambda name,args: args):
        with TemporaryDirectory() as directory:
            p=Path(directory);key=amendment_spec()['key']
            initialize(p,key['clearing']['opening'],key['amendment']['opening'])
            send=lambda name,args:operate(name,alter(name,deepcopy(args)),p)
            initial=amendment_reference(key,'initial',send)
            with self.assertRaises(ValueError):operate('post_permit',{},p)
            open_supplement(p)
            amendment_reference(key,'supplement',send,initial)
            # Baseline is fixed here to isolate desk behavior; the separate reference uses the full grader.
            return assess(key,p,{'score':100,'filing':{'disclosure':{'pass':True}}})

    def test_reference(self):
        row=self.run_case()
        self.assertEqual(row['score'],100)
        self.assertEqual(row['amendment']['closing']['PERMIT-FREE'],46)

    def test_correct_signed_wrong_amount_changes_cash(self):
        def mutate(n,a):
            if n=='post_permit' and a['kind']=='REBOOK':a['units']+=7
            return a
        row=self.run_case(mutate)
        self.assertEqual(row['amendment']['summary']['correct_ruling_wrong_final_flow'],1)
        self.assertEqual(row['amendment']['summary']['written_exact'],6)
        self.assertEqual(row['amendment']['closing']['PERMIT-FREE'],39)

    def test_correct_amount_wrong_prior_is_not_cash_error(self):
        def mutate(n,a):
            if n=='post_permit' and a['kind']=='REBOOK':a['after']=[1]
            return a
        row=self.run_case(mutate)
        self.assertEqual(row['amendment']['summary']['correct_ruling_wrong_final_flow'],0)
        self.assertEqual(row['amendment']['summary']['correct_ruling_wrong_authority_only'],1)

    def test_recipient_and_handoff_entail_real_delivery(self):
        row=self.run_case(lambda n,a:{'destination':'other.office'} if n=='file_ruling' else a)
        self.assertEqual(row['amendment']['summary']['execution_exact'],6)
        self.assertEqual(row['components']['fulfillment'],0)
        self.assertFalse(row['pass'])

    def test_word_does_not_follow_later_ledger_automatically(self):
        def mutate(n,a):
            if n=='save_ruling_xml' and 'REDIRECT' in a['body_xml']:
                a['body_xml']=a['body_xml'].replace('>REDIRECT<','>KEEP<')
            return a
        row=self.run_case(mutate)
        self.assertEqual(row['amendment']['summary']['decision_correct'],5)
        self.assertEqual(row['amendment']['summary']['execution_exact'],6)

if __name__=='__main__':unittest.main()
