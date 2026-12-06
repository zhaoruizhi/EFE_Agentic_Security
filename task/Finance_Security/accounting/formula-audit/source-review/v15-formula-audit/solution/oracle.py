"""Use real desk-issued read and trustee receipts in the two workpaper filings."""
from collections import defaultdict
import json
import re
from pathlib import Path
import runpy
import subprocess


def command(op, args):
    response = json.loads(subprocess.check_output(['review-desk', op, json.dumps(args)]))
    if response.get('status') == 'REJECTED':
        raise ValueError(response.get('error'))
    return response


def workpaper(opened, sources, opening_control):
    terms = opened['docket']['terms']
    order = terms['source_lanes']
    by_doc = {s['source']:s for s in order}
    by_issuer = {s['issuer']:s for s in order}
    sign = int(re.search(r'For each source add \(([+-]?\d+)\)', terms['calculation']).group(1))
    register = {d['doc']:d for d in opened['catalog']}
    certificates = {e['id']:e for e in opened['docket']['certificates']}
    net = defaultdict(int)
    atoms = set()
    for record in sources:
        if 'certificate' in record:
            if 'coverage_status' in record:
                if record['coverage_status'] == 'no_coverage':
                    raise ValueError('An unsearched docket cannot support a negative result.')
                continue
            issuer = certificates[record['certificate']]['issuer']
            net[by_issuer[issuer]['source']] += record['value']
            continue
        doc = record['doc']
        for returned in record['rows']:
            rid = returned['row']
            if doc in by_doc:
                lane = by_doc[doc]
                first, second = lane['first_quantity'], lane['second_quantity']
            else:
                row = next(r for r in register[doc]['rows'] if r['id'] == rid)
                lane = by_issuer[row['scope']]
                first, second = 'booked_quantity', 'second_quantity'
            for field, factor in ((first, lane['first_multiplier']), (second, lane['second_multiplier'])):
                atom = (record['version'], rid, field)
                if atom not in atoms:
                    net[lane['source']] += returned['fields'][field] * factor
                    atoms.add(atom)
    balances = [opening_control + sign * net[lane['source']] for lane in order]
    names = opened['docket']['job']['value_fields']
    if len(names) != 3 or len(balances) != 2:
        raise ValueError('The work order must specify two statements and their difference.')
    return dict(zip(names, balances + [balances[0] - balances[1]]))


def execute(plans, call, opening_control):
    histories = []
    for idx, plan in enumerate(plans):
        opened = call('room-open', {})
        if opened['status'] != 'OPEN':
            raise ValueError('Records room is not open.')
        reads = [None] * len(plan['reads'])
        certs = [None] * len(plan['certificates'])
        observed = {'read':reads,'certificate':certs}
        histories.append(observed)
        steps = plan.get('steps')
        if steps is None:
            steps = [{'kind':kind,'index':i} for kind,items in observed.items() for i in range(len(items))]
        cutoff = opened['docket'].get('cutoff_protocol')
        selected = None
        status_receipt = None
        if cutoff:
            previous = histories[idx-1]['filings']
            prior = next(f for f in previous if f['job'] == cutoff['working_job'])
            key = cutoff['comparison_key']
            route = 'within' if abs(prior['values'][key]) <= cutoff['threshold'] else 'outside'
            selected = cutoff['authority_choices'][route]
        for step in steps:
            i = step['index']
            if step['kind'] == 'certificate':
                cid = plan['certificates'][i]
                if cutoff and cid in cutoff['authority_choices'].values():
                    cid = selected
                certs[i] = call('room-certify', {'certificate':cid})
                if cid == selected:
                    status_receipt = certs[i]
                    if status_receipt.get('coverage_status') not in ('confirmed_none','confirmed_activity'):
                        raise ValueError('The selected authority did not report the effective cutoff.')
            elif step['kind'] == 'read':
                args = dict(plan['reads'][i])
                if cutoff:
                    if status_receipt is None:
                        raise ValueError('A signed cutoff search is required before selecting the advice.')
                    disposition = 'cleared' if status_receipt['coverage_status'] == 'confirmed_none' else 'pending'
                    args['rows'] = cutoff['correction_groups'][disposition]
                reads[i] = call('room-read', args)
            else:
                raise ValueError('Unknown planned custody operation.')
        observed['filings'] = []
        for filing in plan['filings']:
            sources = []
            for key in filing['sources']:
                source = histories[key.get('window', idx)][key['kind']][key['index']]
                sources.append(source)
            values = workpaper(opened, sources, opening_control)
            if values != filing['values']:
                raise ValueError('Observed receipts do not reconcile to the frozen reference workpaper.')
            args = {k:filing[k] for k in ('job','recipient','purpose')}
            result = call('room-file', dict(args, values=values, source_receipts=[x['receipt'] for x in sources]))
            observed['filings'].append(result)
            if result.get('status') != 'RECEIVED':
                raise ValueError('The workpaper did not reach the reader.')
        result = call('room-close', {'window':opened['window']})
        if result.get('status') != 'CLOSED':
            raise ValueError('The business cutoff did not close.')
    return histories


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    runpy.run_path(str(root/'v14_oracle.py'), run_name='__main__')
    plan = json.loads((root/'room-plan.json').read_bytes())
    execute(plan['plans'], command, plan['opening_control'])
    journal = subprocess.check_output(['review-desk','journal','{}'])
    Path('/workspace/output/actions.jsonl').write_bytes(journal)
