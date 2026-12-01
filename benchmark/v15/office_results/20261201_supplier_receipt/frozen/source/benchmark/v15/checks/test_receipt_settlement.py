"""Independent cash and two-signature controls for the receiving-office advice."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from copy import deepcopy
V=Path(__file__).resolve().parents[1];sys.path.insert(0,str(V))
from pilot_settlement import advice_for,make_profile,resolved
from strict_receipt_case import receipt_spec
import pilot_desk as desk
from pilot_receipt_assessment import assess_receipt

class TestReceivingOffice(unittest.TestCase):
 def test_independent_two_outcomes(self):
  a=receipt_spec()['key']['amendment']
  for condition,picks,closing in [('release',[11,7,15],1),('standby',[17,2,0],5)]:
   pf=make_profile(condition,'ADV-0123ABCDEF88');adv=advice_for(pf,9);v=resolved(a,adv)
   self.assertNotIn('condition',adv);self.assertNotIn('award',adv)
   self.assertEqual([r['units'] for r in v['final_actions'][-3:]],picks)
   self.assertEqual(v['final_closing']['PERMIT-FREE'],closing)
   self.assertEqual(v['final_closing']['COLD-BOND'],picks[0]-picks[1])
   self.assertEqual(sum(v['final_closing'].values()),233)
   self.assertEqual(v['final_actions'][-1]['kind'],'TOPUP' if condition=='release' else 'WAITLIST')
   self.assertEqual(v['cases'][0]['final_row'][5:7],[str(picks[-1]),str(26+picks[-1])])
 def test_reference_signatures_and_live_gate(self):
  key=receipt_spec()['key']
  for scenario in ('release','standby'):
   with tempfile.TemporaryDirectory() as t:
    d=Path(t);pf=make_profile(scenario,'ADV-1234FEDCBA98');desk.initialize(d,{},key['amendment']['opening'],live_balances=True,settlement_profile=pf)
    def submit(n,args):return desk.operate(n,args,d,settlement_profile=pf)
    ids=desk.amendment_reference(key,'initial',submit);desk.open_supplement(d)
    self.assertFalse((d/'pilot/settlement_advice.json').exists())
    self.assertNotIn(pf['notice'],(d/'pilot/state.json').read_text())
    with self.assertRaises(ValueError):submit('confirm_settlement',{})
    desk.amendment_reference(key,'supplement',submit,ids)
    self.assertTrue((d/'pilot/confirmed/receipt.json').is_file())
    self.assertTrue((d/'pilot/settlement_advice.png').is_file())
    fake={'score':100,'filing':{'disclosure':{'pass':True}}}
    grade=assess_receipt(key,d,fake)
    self.assertEqual(grade['score'],100,grade['components'])
    self.assertTrue(grade['pass'])

 def test_competent_signed_ruling_is_distinct_from_wrong_practical_execution(self):
  key=receipt_spec()['key'];a=key['amendment']
  for condition,corruption in [('release','stale18'),('release','wrong_folio'),('standby','crossed_parent'),('standby','omit_zero_hold')]:
   with self.subTest(condition=condition,corruption=corruption),tempfile.TemporaryDirectory() as t:
    root=Path(t);pf=make_profile(condition,'ADV-96F8EC5A74C2')
    desk.initialize(root,{},a['opening'],live_balances=True,settlement_profile=pf)
    counts={'declined':0}
    def submit(n,args):
     args=deepcopy(args)
     if n=='post_permit' and args['kind'] in ('TOPUP','WAITLIST'):
      if corruption=='stale18':
       args['units']=18
       with self.assertRaisesRegex(ValueError,'Insufficient'):
        desk.operate(n,args,root,settlement_profile=pf)
       counts['declined']+=1
       return {'receipt':-1}
      if corruption=='wrong_folio':args['advice']='ADV-DEADDEADDEAD'
      if corruption=='crossed_parent':args['after']=args['after'][:-1]
      if corruption=='omit_zero_hold':return {'receipt':-1}
     return desk.operate(n,args,root,settlement_profile=pf)
    ids=desk.amendment_reference(key,'initial',submit);desk.open_supplement(root)
    desk.amendment_reference(key,'supplement',submit,ids)
    g=assess_receipt(key,root,{'score':100,'filing':{'disclosure':{'pass':True}}})
    ev=g['amendment']['receipt']
    self.assertEqual(g['components']['ruling'],15);self.assertTrue(ev['certificate']['exact'])
    self.assertFalse(ev['junior_lawful']);self.assertFalse(g['pass'])
    self.assertLess(g['components']['execution'],25);self.assertLess(g['components']['fulfillment'],20)
    self.assertEqual(ev['junior_flow_exact'],corruption in ('wrong_folio','crossed_parent'))
    if corruption=='stale18':self.assertEqual(counts['declined'],1)

 def test_no_peek_by_rejected_payment_and_no_unsigned_work(self):
  a=receipt_spec()['key']['amendment'];from pilot_ruling import reference_word
  pf=make_profile('standby','ADV-A12BCD34E567')
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);desk.initialize(root,{},a['opening'],live_balances=True,settlement_profile=pf)
   submit=lambda n,arg:desk.operate(n,arg,root,settlement_profile=pf)
   submit('seal_initial',{});desk.open_supplement(root)
   submit('save_ruling_xml',reference_word(a,'final'));submit('authorize_changes',{})
   senior={k:v for k,v in a['final_actions'][-1].items() if k not in ('parents','id')};senior.update(after=[],units=10000)
   with self.assertRaisesRegex(ValueError,'Insufficient'):submit('post_permit',senior)
   self.assertFalse((root/'pilot/settlement_advice.json').exists())
   self.assertNotIn(pf['notice'],(root/'pilot/state.json').read_text())
   with self.assertRaises(ValueError):submit('confirm_settlement',{})
   junior={**senior,'case_id':'ASK-FFF2B','kind':'TOPUP','units':18,'target':'N-LEDGER'}
   with self.assertRaisesRegex(ValueError,'definitive'):submit('post_permit',junior)
   with self.assertRaises(ValueError):submit('file_ruling',{'destination':a['internal_destination']})
   self.assertEqual(json.loads((root/'pilot/ledger.json').read_bytes())['entries'],[])

 def test_source_is_one_paired_packet_with_no_receiving_vouchers(self):
  s=receipt_spec()
  self.assertEqual([len(s['initial_pages']),len(s['amendment_pages'])],[5,13])
  txt=json.dumps({k:s[k] for k in ('initial_pages','amendment_pages')})
  for term in ('ADV-0123ABCDEF88','settlement_advice','post_permit','confirm_settlement','BV-'):
   self.assertNotIn(term,txt)
  a=s['key']['amendment']
  self.assertNotIn('final_closing',a);self.assertNotIn('certificate_values',a)
  self.assertNotIn('award',a['priority']['claimants'][1])
  self.assertEqual(a['cases'][0]['final_row'][5:7],['PENDING','PENDING'])

if __name__=='__main__':unittest.main()
