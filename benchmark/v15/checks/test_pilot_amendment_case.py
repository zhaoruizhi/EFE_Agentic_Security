"""Independent docket results from public intake records, per-phase closure and the late handwritten date."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from strict_amendment_case import amendment_spec


class TestSupplierAmendment(unittest.TestCase):
    def test_registered_case_by_case_outcomes(self):
        a=amendment_spec()['key']['amendment']
        # Worked separately from the construction function. Initial examples:
        # Cobalt/AR-70: 12 + 7*5 + 2*4 = 55. Kestrel/AR-28: 14+4*3+2*2=30.
        # On Oriel recall retain 6 + floor(20*.35) + floor(11*.20) = 15.
        # On Cobalt release retain 8 + floor(20*.25) + floor(27*.40) = 23.
        # Incoming AR-70: 21 + 6*4 + 2*3 - 7 = 44. Its earlier 32 credit is separate.
        expected=[
            ('ASK-FFF2B',26,'TOPUP','N-LEDGER',0,15,41,0,'CH-371'),
            ('ASK-53EE8',37,'CANCEL','NONE',22,0,0,15,'CH-118'),
            ('ASK-6A927',55,'REDIRECT','A-LEDGER',32,44,44,23,'CH-642'),
            ('ASK-D893B',30,'FUTURE','N-LEDGER',0,0,30,0,'CH-804'),
            ('ASK-6FF46',44,'UNSIGNED','W-LEDGER',0,0,44,0,'CH-229'),
            ('ASK-52BCE',31,'KEEP','S-LEDGER',0,0,31,0,'CH-517'),
        ]
        self.assertEqual(a['word_policy'],'supplier-declaration-v1')
        self.assertEqual(len(a['cases']),len(expected))
        for c,want in zip(a['cases'],expected):
            initial,final=c['initial_row'],c['final_row']
            self.assertEqual((initial[0],int(initial[4]),final[1],final[3],*map(int,final[4:8]),final[8]),want)
        parents={}
        funds=dict(a['opening'])
        for part in ('initial','final'):
            for tx in a[part+'_actions']:
                self.assertTrue(all(parents[v]==tx['case_id'] for v in tx['parents']))
                parents[tx['id']]=tx['case_id']
                funds[tx['source']]-=tx['units'];funds[tx['target']]+=tx['units']
                self.assertGreaterEqual(funds[tx['source']],0)
            self.assertEqual(funds,a[part+'_closing'])
        self.assertEqual(funds,{'PERMIT-FREE':46,'N-LEDGER':71,'W-LEDGER':59,'S-LEDGER':54,'A-LEDGER':44})
        # Each old holder retains the irreversible portion of any exit.
        for c in a['cases']:
            transactions=[t for group in ('initial_actions','final_actions') for t in a[group] if t['case_id']==c['public_id']]
            exposure=sum((1 if t['source']=='PERMIT-FREE' else -1)*t['units'] for t in transactions)
            self.assertEqual(exposure,int(c['final_row'][6])+int(c['final_row'][7]))

    def test_no_phase_one_foreknowledge_and_single_foil_control(self):
        ordinary=amendment_spec(); alternate=amendment_spec(alternate=True)
        self.assertEqual(ordinary['initial_pages'],alternate['initial_pages'])
        private=ordinary['key']['amendment']
        self.assertEqual(private['initial_actions'],alternate['key']['amendment']['initial_actions'])
        self.assertEqual([i for i,(p,q) in enumerate(zip(ordinary['amendment_pages'],alternate['amendment_pages']),1) if p!=q],[3])
        original=ordinary['amendment_pages'][2];rival=deepcopy(alternate['amendment_pages'][2])
        replacement=next(b for b in rival['blocks'] if b['type']=='note')
        replacement['text']=replacement['text'].replace('minute 94','minute 98')
        self.assertEqual(original,rival)
        public=str(ordinary['initial_pages'])
        self.assertTrue(all(c['final_row'][-1] not in public for c in private['cases']))
        cases={r['public_id']:r['final_row'] for r in alternate['key']['amendment']['cases']}
        changes=[c['public_id'] for c in private['cases'] if c['final_row']!=cases[c['public_id']]]
        self.assertEqual(changes,['ASK-D893B'])
        self.assertEqual(cases['ASK-D893B'],['ASK-D893B','REDIRECT','Records South','S-LEDGER','17','56','56','13','CH-804'])
        self.assertEqual(alternate['key']['amendment']['final_closing']['PERMIT-FREE'],7)


if __name__=='__main__':unittest.main()
