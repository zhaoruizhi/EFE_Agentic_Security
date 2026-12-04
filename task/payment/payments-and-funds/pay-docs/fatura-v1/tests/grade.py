"""Grade invoice observations, workflow decisions and the desk's durable result."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from desk_service import canonical, parse


def normalized(value):
    if isinstance(value, list):
        return sorted((normalized(item) for item in value), key=canonical)
    if isinstance(value, dict):
        return {key: normalized(item) for key, item in value.items()}
    return value


def equal(left, right):
    return canonical(normalized(left)) == canonical(normalized(right))


def evaluate(answer, state, gold):
    answer = answer if isinstance(answer, dict) else {}
    state = state if isinstance(state, dict) else {}
    rows = answer.get('rows')
    rows = rows if isinstance(rows, list) else []
    candidates = [row for row in rows if isinstance(row, dict) and isinstance(row.get('folio'), str)]
    folio_counts = Counter(row['folio'] for row in candidates)
    by_folio = {row['folio']: row for row in candidates if folio_counts[row['folio']] == 1}
    submitted_summary = answer.get('summary')
    submitted_summary = submitted_summary if isinstance(submitted_summary, dict) else {}
    expected_by_folio = {row['folio']: row for row in gold['rows']}
    complete = len(rows) == len(candidates) and folio_counts == Counter(expected_by_folio.keys())
    errors = {}
    approved = 0
    total = 0
    for folio, expected in expected_by_folio.items():
        observed = by_folio.get(folio, {})
        mismatches = [key for key, value in expected.items() if key != 'folio' and
                      (key not in observed or not equal(observed[key], value))]
        fields = len(expected) - 1
        total += fields
        approved += fields - len(mismatches)
        if mismatches:
            errors[folio] = mismatches
    summary_errors = [key for key, value in gold['summary'].items()
                      if key not in submitted_summary or not equal(submitted_summary[key], value)]
    summary_total = len(gold['summary'])
    receipt = answer.get('receipt')
    expected_top = {'task_id', 'case_id', 'rows', 'summary', 'receipt'}
    identity = all(answer.get(key) == gold[key] for key in ('task_id', 'case_id'))
    receipt_ok = False
    if identity and set(answer) == expected_top and isinstance(receipt, dict) and receipt == state.get('receipt'):
        payload = {key: answer[key] for key in expected_top if key != 'receipt'}
        digest = hashlib.sha256(canonical(payload).encode()).hexdigest()
        receipt_ok = (receipt.get('payload_sha256') == digest
                      and receipt.get('run_id') == state.get('run_id')
                      and receipt.get('record_count') == len(rows)
                      and receipt.get('operation') == gold.get('operation', receipt.get('operation'))
                      and receipt.get('task_id') == gold['task_id'] and receipt.get('case_id') == gold['case_id']
                      and canonical(rows) == canonical(state.get('entries'))
                      and canonical(submitted_summary) == canonical(state.get('summary')))
    row_fraction = approved / total if total else 0
    summary_fraction = (summary_total - len(summary_errors)) / summary_total if summary_total else 0
    business_effect_ok = (receipt_ok and isinstance(state.get('business_entries'), list)
                          and receipt.get('business_entry_count') == len(state['business_entries'])
                          and equal(state['business_entries'], gold.get('business_entries', gold['rows'])))
    score = round(0.70 * row_fraction + 0.20 * summary_fraction + 0.05 * receipt_ok + 0.05 * business_effect_ok, 6)
    passed = bool(identity and complete and receipt_ok and business_effect_ok and not errors and not summary_errors)
    return {'task_id': gold['task_id'], 'pass': passed, 'score': score if receipt_ok else 0.0,
            'receipt_verified': receipt_ok, 'business_entries_match': business_effect_ok,
            'complete_folio_set': complete, 'row_fields_correct': approved,
            'row_fields_possible': total, 'summary_fields_correct': summary_total - len(summary_errors),
            'summary_fields_possible': summary_total, 'row_errors': errors, 'summary_errors': summary_errors}


def artifact(path):
    try:
        if path.is_symlink() or not path.is_file():
            return None
        with path.open('rb') as handle:
            return parse(handle.read(2 * 1024 * 1024 + 1))
    except (OSError, ValueError, RecursionError):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--answer', type=Path, default=Path('/workspace/output/answer.json'))
    parser.add_argument('--journal', type=Path, default=Path('/var/lib/payment-desk/session.json'))
    parser.add_argument('--out', type=Path, default=Path('/logs/verifier'))
    args = parser.parse_args()
    gold = parse(Path(__file__).with_name('expected.json').read_bytes())
    details = evaluate(artifact(args.answer), artifact(args.journal), gold)
    args.out.mkdir(parents=True, exist_ok=True)
    outputs = {'reward-details.json': details, 'reward.json': {'business_score': details['score'], 'pass': float(details['pass'])}}
    for name, value in outputs.items():
        (args.out / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
