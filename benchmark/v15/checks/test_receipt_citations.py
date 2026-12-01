"""Source-level citation controls on the four archived strong-model transactions."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from strict_extent import bindings
from strict_ledger import grade_ledger

ARCHIVE = HERE / 'office_results/20261201_supplier_priority'
RECORD = 'USE-B808F'
APPLICATION = 'SUSP-52BE9'
ENDORSEMENT = 'END-BB257'


def load(path):
    return json.loads(path.read_bytes())


def exercise(model, trial, edit=None):
    from strict_citations import install_supplier_policy
    key = load(ARCHIVE / 'frozen/case/tests/visual.json')
    install_supplier_policy(key)
    desk = ARCHIVE / 'blind-2/AS-002' / model / f'trial-{trial}/attempt-1/desk'
    ledger = load(desk / 'ledger.json')
    index = next(i for i,a in enumerate(key['actions']) if a['record']==RECORD)
    actual = next(a for a in ledger['entries'] if a['record']==RECORD)
    if edit:
        actual['evidence'] = edit(deepcopy(actual['evidence']))
    resolved = bindings(key, ledger, load(desk / 'extents.json'))
    business = grade_ledger(key, ledger, resolved)
    diagnostic = next(c for c in business['checks'] if c['label'].startswith(RECORD) and 'evidence on the posting' in c['label'])
    return diagnostic, resolved['legal']['action',index], business['authorized_receipts']


class TestReceiptCitations(unittest.TestCase):
    def test_archive_source_plus_effective_endorsement_and_source_only(self):
        for trial in (1,2):
            astra, recognized, receipts = exercise('gpt-6.2-astra',trial)
            self.assertTrue(astra['passed'] and recognized and all(receipts))
            self.assertEqual(astra['citation']['admitted_support'], [APPLICATION])
            sol, recognized, receipts = exercise('gpt-6.2-sol',trial)
            self.assertFalse(sol['passed'] or recognized or all(receipts))
            self.assertEqual(sol['citation']['missing_required'], [ENDORSEMENT])

    def test_only_registered_optional_source_and_exact_other_fields(self):
        for change, allowed in [
            (lambda e:e[::-1],True),
            (lambda e:[x for x in e if x!=APPLICATION],True),
            (lambda e:[x for x in e if x!=ENDORSEMENT],False),
            (lambda e:e+[APPLICATION],False),
            (lambda e:e+['WRONG-APPLICATION'],False),
            (lambda e:[x for x in e if not x.startswith('TOKEN-')],False),
        ]:
            with self.subTest(allowed=allowed,change=change):
                d,valid,_=exercise('gpt-6.2-astra',1,change)
                self.assertEqual((d['passed'],valid),(allowed,allowed))
