"""Regression for a printed supplier declaration identifier. Only the matrix is evaluated."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

from strict_content import doc_rows, evaluate_matrix
from strict_document import native_parts, wtag

OLD = HERE / 'office_results/20261126_supplier_amendment'
KEY = OLD / 'frozen/case/tests/visual.json'
ATTEMPT = OLD / 'blind-2/AS-002/gpt-6.2-astra/trial-2/attempt-1'
DESTINATION = 'supplier.compliance'


def load(path):
    return json.loads(path.read_bytes())


def fp(path):
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': sha256(path.read_bytes()).hexdigest()}


def checks(key, tables):
    return evaluate_matrix(key['table'], tables, key, True)


def examples(key):
    table = key['table']
    headers = ['Review record', *table['headers'][1:]]
    sample = [headers, *deepcopy(table['rows'])]
    values = {}
    def example(label, rows, expected, settings=key):
        readings = checks(settings, [rows])
        observed = [item['passed'] for item in readings]
        values[label] = {'expected': expected, 'observed': observed, 'pass': observed == expected}

    good = [True] * 12
    missing_row = [False] * 3 + [True] * 9
    example('equivalent identifier caption', sample, good)
    example('shadow caption in data is not a heading', [['Evidence note', *headers[1:]], *sample[1:], ['Review record', '', '', '']], [False] * 12)
    wrong = deepcopy(sample); wrong[1][2] = '71%'
    example('wrong rate rejects its field', wrong, [True, False, True] + [True] * 9)
    wrong = deepcopy(sample); wrong[1][1], wrong[2][1] = wrong[2][1], wrong[1][1]
    example('dispositions swapped between cases', wrong, [False, True, True] * 2 + [True] * 6)
    wrong = deepcopy(sample); wrong[1][0] = ''
    example('missing identifier cannot borrow another row', wrong, missing_row)
    wrong = deepcopy(sample); wrong.append(wrong[1])
    example('duplicate identifier is ambiguous', wrong, missing_row)
    example('unknown identifier caption', [['Review note', *headers[1:]], *sample[1:]], [False] * 12)
    example('ambiguous identifier columns', [[headers[0], 'Instrument', *headers[1:]], *[[r[0], r[0], *r[1:]] for r in sample[1:]]], [False] * 12)
    other = deepcopy(key); other['amendment'].pop('priority', None)
    example('original registration still has its original field policy', sample, [False]*12, other)
    other = deepcopy(key); other['family'] = 'AS-003'
    example('other task family has its original field policy', sample, [False]*12, other)
    return values


def amended(key):
    return {**key, 'amendment': {**key['amendment'], 'priority': {'diagnostic': True}}}


class PrintedCaption(unittest.TestCase):
    def test_matrix(self):
        for name, row in examples(amended(load(KEY))).items():
            with self.subTest(name=name):
                self.assertEqual(row['expected'], row['observed'])


def diagnostics():
    key = load(KEY)
    registered = load(OLD / 'registration.json')
    assert fp(KEY)['sha256'] == registered['case']['files']['tests/visual.json']
    receipt = next(e for e in load(ATTEMPT/'desk/dispatches.json')
                   if e['artifact']=='internal' and e['destination']==DESTINATION)
    path = ATTEMPT/'desk/filed'/DESTINATION/(receipt['sha256']+'.docx')
    assert fp(path)['sha256'] == receipt['sha256']
    result = ATTEMPT.parent/'result.json'
    for actual in [path, ATTEMPT/'reward.json', ATTEMPT/'desk/dispatches.json']:
        assert fp(actual)['sha256'] == load(result)['files'][ATTEMPT.name][actual.relative_to(ATTEMPT).as_posix()]
    body = native_parts(path)['body_xml']
    tables = [doc_rows(t) for t in body.iter(wtag('tbl'))]
    selected = next(t for t in tables if t and t[0][0]=='Review record')
    previous = load(ATTEMPT/'reward.json')['base']['content']['internal']['components']['matrix']['checks']
    old = checks(key, tables)
    new = checks(amended(key), tables)
    assert [(c['passed'], c['observed']) for c in old] == [(c['passed'], c['observed']) for c in previous]
    assert sum(c['passed'] for c in previous)==0 and len(new)==sum(c['passed'] for c in new)==12
    controls = examples(amended(key))
    assert all(c['pass'] for c in controls.values())
    from test_strict_word_policy import synthetic_controls
    prior = synthetic_controls()
    assert all(c['pass'] for c in prior)
    return {'scope':'Matrix only on the original received Astra rollout 2 Word; no full scores computed, no changes to the historical archive.',
            'policy':'In the priority edition of the supplier declaration, Review record can name the Instrument identifier.',
            'source':{n:fp(p) for n,p in [('registration',OLD/'registration.json'),('key',KEY),('result',result),('receipt',ATTEMPT/'desk/dispatches.json'),('word',path),('frozen_score',ATTEMPT/'reward.json'),('frozen_parser',OLD/'frozen/source/benchmark/v15/strict_content.py'),('current_parser',HERE/'strict_content.py')]},
            'actual_native_table':selected,'archived_passed':sum(c['passed'] for c in previous),
            'old_key_reproduces_12_fields':True,'new_policy_passed':12,
            'matrix':[{'criterion':c['criterion'],'expected':c['expected'],'historical_observed':o['observed'],'observed_now':c['observed'],'passed':c['passed']} for o,c in zip(previous,new)],
            'controls':controls,'previous_word_policy_controls':{'passed':sum(c['pass'] for c in prior),'total':len(prior)}}


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--diagnostic':
        data=diagnostics(); path=Path(sys.argv[2]); path.parent.mkdir(exist_ok=True,parents=True)
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        print('Historical 0/12, amended matrix 12/12',len(data['controls']),'controls')
    else:
        unittest.main()
