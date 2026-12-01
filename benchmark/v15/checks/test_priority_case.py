"""Independent accounting and source controls for the competing supplier permits."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

V15 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V15))
from strict_priority_case import priority_spec


class TestPriorityCase(unittest.TestCase):
    def test_registered_flow_and_priority_reversal(self):
        for alternate, awards, expected in [
            (False, [('ASK-6A927', 44), ('ASK-FFF2B', 18)], ['PARTIAL TOPUP','REDIRECT']),
            (True, [('ASK-FFF2B', 45), ('ASK-6A927', 17)], ['TOPUP','PARTIAL REDIRECT']),
        ]:
            key=priority_spec(alternate=alternate)['key']['amendment']
            initial=key['initial_actions']; final=key['final_actions']
            self.assertEqual(key['opening']['PERMIT-FREE'],233)
            self.assertEqual([x['units'] for x in initial],[26,37,55,30,44,31])
            self.assertEqual([(x['case_id'], x['units']) for x in final[:2]],[('ASK-53EE8',22),('ASK-6A927',32)])
            self.assertEqual([(x['case_id'],x['units']) for x in final[2:]],awards)
            by_id={i['public_id']:i['final_row'] for i in key['cases']}
            self.assertEqual([by_id[i][1] for i in ('ASK-FFF2B','ASK-6A927')],expected)
            self.assertEqual([by_id[i][1] for i in ('ASK-53EE8','ASK-D893B','ASK-6FF46','ASK-52BCE')],['CANCEL','FUTURE','UNSIGNED','KEEP'])
            self.assertEqual([by_id['ASK-FFF2B'][4:8],by_id['ASK-6A927'][4:8]],([['0','18','44','0'],['32','44','44','23']] if not alternate else [['0','45','71','0'],['32','17','17','23']]))
            self.assertEqual(key['initial_closing']['PERMIT-FREE'],10)
            self.assertEqual(key['final_closing'],{'PERMIT-FREE':2,'N-LEDGER':74 if not alternate else 101,'W-LEDGER':59,'S-LEDGER':54,'A-LEDGER':44 if not alternate else 17})
            priority=key['priority'];self.assertEqual(priority['floor'],1)
            self.assertEqual([c['demand'] for c in priority['claimants']], [44,45] if not alternate else [45,44])
            self.assertLessEqual(max(44,45),63);self.assertGreater(44+45,63)

    def test_certified_receipts_across_files(self):
        a=priority_spec()['key']['amendment']
        first,second,senior,junior=a['final_actions']
        self.assertEqual(set(senior['parents']),{first['id'],second['id'],'ASK-FFF2B/RESERVE','ASK-D893B/RESERVE','ASK-6FF46/RESERVE','ASK-52BCE/RESERVE'})
        self.assertEqual(set(junior['parents']),{'ASK-FFF2B/RESERVE',senior['id']})
        witnessed=set();balance=dict(a['opening'])
        for act in a['initial_actions']+a['final_actions']:
            self.assertTrue(set(act['parents'])<=witnessed)
            self.assertEqual(len(act['parents']),len(set(act['parents'])))
            witnessed.add(act['id'])
            balance[act['source']]-=act['units'];balance[act['target']]+=act['units']
            self.assertGreaterEqual(min(balance.values()),0)
            self.assertEqual(sum(balance.values()),233)
        self.assertEqual(balance,a['final_closing'])

    def test_blind_priority_control_and_source_boundary(self):
        actual=priority_spec();flip=priority_spec(alternate=True)
        self.assertEqual(actual['initial_pages'],flip['initial_pages'])
        revised=[a for a,b in zip(actual['amendment_pages'],flip['amendment_pages']) if a!=b]
        self.assertEqual([p['reference'] for p in revised],['COLD-95'])
        for block in ('initial_pages','amendment_pages'):
            source=json.dumps(actual[block]).lower()
            for token in ('post_permit','save_ruling','seal_initial','authorize_changes','file_ruling','amount_minor','after=','parents=','action_id','worked example','18 cu to','44 cu to'):
                self.assertNotIn(token,source)
        initial=json.dumps(actual['initial_pages'])
        self.assertNotIn('COLD-95',initial)
        self.assertNotIn('CH-642',initial)

    def test_published_image_binding(self):
        from strict_priority_base import REPLACED_PAGES
        case=V15/'priority_cases/blind-2/AS-002';inventory=json.loads((case/'tests/scan_inventory.json').read_bytes())
        self.assertEqual(inventory['variant'],'priority')
        prior=V15/'office_results/20261126_supplier_amendment/frozen/case'
        self.assertEqual([len(inventory['stages'][s]) for s in ('initial','supplement')],[42,9])
        for stage,items in inventory['stages'].items():
            images={str(p.relative_to(case/stage)) for p in (case/stage/'input').rglob('*') if p.is_file()}
            self.assertEqual(images,{i['path'] for i in items})
            for i,item in enumerate(items):
                candidate=(case/stage/item['path']).read_bytes()
                self.assertEqual(hashlib.sha256(candidate).hexdigest(),item['sha256'])
                if stage=='initial' and i<37:
                    before=(prior/stage/item['path']).read_bytes()
                    self.assertEqual(candidate==before,i+1 not in REPLACED_PAGES)
        self.assertEqual(len(REPLACED_PAGES),15)
        old=json.loads((prior/'tests/visual.json').read_bytes())
        unchanged={k:v for k,v in old.items() if k!='amendment'}
        new=json.loads((case/'tests/visual.json').read_bytes())
        self.assertEqual(unchanged,{k:v for k,v in new.items() if k!='amendment'})
        self.assertEqual(new,priority_spec()['key'])


if __name__=='__main__':
    unittest.main()
