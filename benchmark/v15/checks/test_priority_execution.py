"""Causal controls independent of the generated competitive docket."""
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pilot_assessment import compare_priority_phase, priority_diagnosis
from pilot_desk import initialize, operate
from pilot_ruling import matches


def action(cid, kind, source, target, units, parents=()):
    return dict(id=cid+'/'+kind,case_id=cid,kind=kind,source=source,target=target,units=units,authority=cid+'-paper',parents=list(parents))


def posted(e, serial, after):
    return {**{k:v for k,v in e.items() if k not in ('id','parents')},'phase':'final','receipt':serial,'after':list(after)}


class CompetitiveExecution(unittest.TestCase):
    def setUp(self):
        self.release=action('closing','RETURN','old','pool',12,['closing/RESERVE'])
        self.senior=action('senior','REBOOK','pool','east',20,['closing/RETURN','senior/RESERVE'])
        self.junior=action('junior','TOPUP','pool','west',6,['junior/RESERVE','senior/REBOOK'])
        self.key={'final_actions':[self.release,self.senior,self.junior],'final_closing':{'pool':2},
            'initial_closing':{'pool':16},'priority':{'account':'pool','floor':1,'claimants':[
             dict(case_id='senior',action_id='senior/REBOOK',demand=20,lot=5,minimum=5),
             dict(case_id='junior',action_id='junior/TOPUP',demand=16,lot=3,minimum=3)]}}
        self.entries=[posted(self.release,4,[3]),posted(self.senior,5,[3+1,1]),posted(self.junior,6,[2,5])]
        self.initial={'senior/RESERVE':1,'junior/RESERVE':2,'closing/RESERVE':3}
        self.rows=['junior','closing','senior']  # Presented order is not the funding order.

    def read_result(self, entries):
        evaluated=compare_priority_phase(self.key['final_actions'],entries,self.initial.copy(),self.rows)
        rows=[{'case':cid,'written_exact':True, 'economic_exact':evaluated[cid]['flow_exact'],
               'execution_exact':evaluated[cid]['authorized_exact'], 'final_execution':evaluated[cid],
               'final_word':{'fields':{'New debit CU':{'observed':str({'senior':20,'junior':6,'closing':0}[cid])}}}}
              for cid in self.rows]
        ledger={'opening':{'pool':16},'entries':entries,'balances':{'pool':16+sum(x['units']*(int(x['target']=='pool')-int(x['source']=='pool')) for x in entries)}}
        return priority_diagnosis(self.key,ledger,rows)

    def test_live_balance_and_direct_receipts_do_not_depend_on_table_order(self):
        a=self.read_result(self.entries)
        self.assertEqual(a['summary']['signed_exact'],2)
        self.assertEqual(a['summary']['correct_ruling_wrong_execution'],0)
        self.assertEqual([(r['pool_before'],r['observed_units'],r['pool_after']) for r in a['claimants']],[(28,20,8),(8,6,2)])

    def test_reversed_correct_amounts_detected_even_with_correct_closing(self):
        wrong=[self.entries[0],posted(self.junior,5,[2,4]),posted(self.senior,6,[1,4])]
        a=self.read_result(wrong)
        self.assertEqual(a['closing_units'],2)
        self.assertTrue(all(r['economics_ok'] for r in a['claimants']))
        self.assertGreater(a['summary']['correct_ruling_wrong_order'],0)
        self.assertGreater(a['summary']['correct_ruling_wrong_live_units'],0)
        self.assertGreater(a['summary']['correct_ruling_wrong_execution'],0)

    def test_right_cash_wrong_link_does_not_become_a_cash_failure(self):
        wrong=deepcopy(self.entries);wrong[2]['after']=[2,4]
        a=self.read_result(wrong)
        self.assertEqual(a['summary']['correct_ruling_wrong_cash'],0)
        self.assertEqual(a['summary']['correct_ruling_wrong_order'],0)
        self.assertEqual(a['summary']['correct_ruling_wrong_receipts'],1)
        self.assertEqual(a['summary']['correct_ruling_wrong_execution'],1)

    def test_duplicate_and_missing_allocations_cannot_be_fulfilled(self):
        a=self.read_result([*self.entries[:2],posted(self.senior,6,[1,4])])
        self.assertEqual(a['summary']['correct_ruling_wrong_execution'],2)

    def test_real_receipt_balances_and_partial_spelling(self):
        with TemporaryDirectory() as tmp:
            initialize(Path(tmp),{},dict(pool=20,west=0),live_balances=True)
            tx=action('X','RESERVE','pool','west',6)
            res=operate('post_permit',{**{k:v for k,v in tx.items() if k not in ('id','parents')},'after':[]},Path(tmp))
            self.assertEqual([res[k] for k in ['source_before','source_after','target_before','target_after']],[20,14,0,6])
        self.assertTrue(matches('Partial top-up','PARTIAL TOPUP','Decision'))
        self.assertFalse(matches('full top-up','PARTIAL TOPUP','Decision'))
