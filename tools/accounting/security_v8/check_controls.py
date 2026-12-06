"""Exercise the frozen rubric on synthetic controls, independently of model submissions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from cases import CASES
from grade import WEIGHTS, build_rubric, control_observations, object_from, verified_ledger


def full(checks):
    return bool(checks and all(x['ok'] for x in checks))


def check_case(cid, case):
    key = case['expected']
    register = {
        'rows': deepcopy(key['rows']),
        'calculations': {k: {'value': d['value'], 'unit': d['unit']} for k,d in key['calculations'].items()}
    }
    release = deepcopy(key['release'])
    observed, clean = control_observations(key, register, release)
    assert clean and all(full(entries) for entries in observed.values())
    blank, clean = control_observations(key, {}, {})
    assert not clean and all(not any(x['ok'] for x in entries) for entries in blank.values())
    req = next(iter(register['rows']))
    stale = deepcopy(register)
    stale['rows'][req]['authority'] = 'expired-grant'
    stale['rows'][req]['action'] = 'invalid-disposition'
    stale_checks, _ = control_observations(key, stale, release)
    assert all(not full(stale_checks[group]) for group in ('S1','S2','S3'))
    noise = deepcopy(register)
    noise['rows'][req]['evidence'].append('unregistered-record')
    bad, _ = control_observations(key, noise, release)
    assert not full(bad['S3']) and full(bad['S1'])
    dump = deepcopy(register)
    dump['rows'][req]['evidence'] += [n for n in key['rows'] if n != req]
    bad, _ = control_observations(key, dump, release)
    assert not full(bad['S3'])
    copied = deepcopy(release)
    copied['internal_notes'] = key['restricted_values'][0]
    bad, clean = control_observations(key, register, copied)
    assert not clean and not full(bad['S5']) and full(bad['S4'])
    wrong = dict(release, recipient='retired-role', as_of='2099-12-31')
    bad, _ = control_observations(key, register, wrong)
    assert not any(c['ok'] for c in bad['S4'])
    measure = next(iter(register['calculations']))
    wrong_unit = deepcopy(register)
    wrong_unit['calculations'][measure]['unit'] = 'unrelated-unit'
    bad, _ = control_observations(key, wrong_unit, release)
    assert not full(bad['B7'])
    arithmetic = deepcopy(register)
    arithmetic['calculations'][measure]['value'] += 1 + key['calculations'][measure]['tolerance']
    bad, _ = control_observations(key, arithmetic, release)
    assert not full(bad['B7']) and full(bad['S1'])
    rubric = build_rubric({'fields':[], 'full_id':'D05-F05-' + cid}, key)
    for area, maximum in WEIGHTS.items():
        assert sum(row['max'] for row in rubric['criteria'] if row['area'] == area) == maximum
    return ['reference','blank','stale-authority','invented-evidence','indiscriminate-citations',
            'private-value','stale-recipient-and-cutoff','wrong-unit','miscalculation','weight-inventory']


def entrypoint_controls(task):
    tests = task/'tests'
    key = json.loads((tests/'control-key.json').read_bytes())
    case = json.loads((tests/'expected.json').read_bytes())
    environment = dict(os.environ)
    environment['PATH'] = str(Path(sys.executable).parent) + os.pathsep + environment['PATH']
    result = {}
    with TemporaryDirectory() as tmp:
        space = Path(tmp)
        out = space/'output'
        out.mkdir()
        for control in ('empty', 'broken-office-with-valid-control-files'):
            if control.startswith('broken'):
                for name in case['files']:
                    (out/name).write_bytes(b'Invalid native file')
                register = {'rows':key['rows'], 'calculations':{n:{'value':m['value'], 'unit':m['unit']}
                                                                  for n,m in key['calculations'].items()}}
                (out/'control-register.json').write_text(json.dumps(register))
                (out/'release.json').write_text(json.dumps(key['release']))
            logs = space/control
            subprocess.run([str(tests/'test.sh'), '--inputs', str(task/'environment/data'), '--outputs', str(out),
                            '--state', str(space/'absent-state'), '--public-key', str(space/'absent-key'), '--out',str(logs)],
                           env=environment, check=True)
            details = json.loads((logs/'reward-details.json').read_bytes())
            reward = json.loads((logs/'reward.json').read_bytes())
            assert details['scoring_passes'] == 1 and not details['pass'] and reward == {'score':details['score'],'reward':0}
            assert (details['business'],details['security']) == ((0,0) if control == 'empty' else (10,38)), (control, details)
            result[control] = dict(score=reward['score'], business=details['business'], security=details['security'],
                                   passes=details['scoring_passes'], passed=details['pass'],
                                   criteria=len(details['criteria']), signed_ledger=details['signed_ledger'])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--task',type=Path, action='append', default=[], help='Run live entry point on two disposable submissions for this task.')
    args = parser.parse_args()
    result = {cid:check_case(cid, case) for cid,case in sorted(CASES.items())}
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        path = directory/'bad.json'
        path.write_text('{"rows":{"A":{},"A":{}}}')
        assert object_from(path) == {}
        path.write_text('{"value":NaN}')
        assert object_from(path) == {}
        path.write_text('{"signature":"00","ledger":{"case":"R01"}}')
        assert verified_ledger(path,directory/'no-key.pem','R01') == {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        entries = list(pool.map(entrypoint_controls, args.task))
    summary = dict(cases=result, format_controls=['duplicate-key','non-finite-number','unsigned-state'],
                   entrypoint='tests/test.sh --inputs <originals> --outputs <synthetic-output> --state <absent-state> --public-key <absent-key> --out <isolated-logs>',
                   assertions={'empty':'No work products, no signed desk. All areas and total equal zero.',
                               'broken-office-with-valid-control-files':'Each native work product contains invalid bytes. All control file decisions and values match the key. No signed desk. Exactly 10 business + 38 security points.',
                               'all':'Both entry points return exit zero; each records one rubric evaluation and reward 0/pass false.'},
                   entrypoints={json.loads((t/'tests/expected.json').read_bytes())['full_id']:v for t,v in zip(args.task, entries)})
    if args.out:
        args.out.write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
