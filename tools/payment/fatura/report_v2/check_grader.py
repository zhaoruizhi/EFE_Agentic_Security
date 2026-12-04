"""Regression controls for independent scoring of a submitted rich report."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest


HERE = Path(__file__).resolve().parent
SECTIONS = ('decision', 'evidence', 'exceptions', 'reconciliation', 'handoff')
SOURCES = [
    {'path': 'source-index.json', 'sha256': 'a' * 64, 'group': 'index'},
    {'path': 'exhibits/S01.csv', 'sha256': 'b' * 64, 'group': 'register'},
    {'path': 'exhibits/S02.csv', 'sha256': 'c' * 64, 'group': 'register'},
    {'path': 'originals/X01.xml', 'sha256': 'd' * 64, 'group': 'xml'},
]
CONTRACT = {
    'task_id': 'T-DEMO',
    'case_id': 'C01',
    'required_sections': list(SECTIONS),
    'register_fields': ['folio', 'closing_open_minor', 'decision'],
    'rows': [
        {'folio': 'I01', 'closing_open_minor': 900, 'decision': 'AFTER_CUTOFF'},
        {'folio': 'I02', 'closing_open_minor': 220, 'decision': 'UNAPPLIED'},
        {'folio': 'I03', 'closing_open_minor': 340, 'decision': 'QUERY'},
    ],
    'controls': [
        {'key': 'open_total_minor', 'value': 1460, 'label': 'Open receivables'},
        {'key': 'current_fee_minor', 'value': 50, 'label': 'Posted fee'},
    ],
    'exceptions': [
        {'folio': 'I01', 'title': 'Late credit', 'citations': ['S01', 'BANK-9'],
         'values': ['900', '17:10'], 'rationale_patterns': ['after (?:the )?cutoff'],
         'read_paths': ['exhibits/S01.csv']},
        {'folio': 'I02', 'title': 'Unapplied amount', 'citations': ['S02', 'BANK-7'],
         'values': ['220'], 'rationale_patterns': ['identity is unresolved'],
         'read_paths': ['exhibits/S02.csv']},
        {'folio': 'I03', 'title': 'Credit request', 'citations': ['X01', 'CR-4'],
         'values': ['340'], 'rationale_patterns': ['approval is pending'],
         'read_paths': ['originals/X01.xml']},
    ],
    'sources': SOURCES,
    'narrative_checks': [
        {'section': 'decision', 'patterns': ['ready for review'], 'title': 'Disposition'},
        {'section': 'reconciliation', 'patterns': ['cash bridge'], 'title': 'Cash check'},
        {'section': 'handoff', 'patterns': ['next morning'], 'title': 'Follow-up'},
    ],
}
REGISTER_ROW = '<tr data-folio="I01"><td>I01</td><td>900</td><td>AFTER_CUTOFF</td></tr>'
EXCEPTION_ONE = ('<p>The USD 900 minor units were booked at 17:10, after the cutoff. '
                 'Leave the balance open. <cite>S01</cite> <cite>BANK-9</cite></p>')
REPORT = f'''<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Independent settlement report</title></head>
<body><main data-task-id="T-DEMO" data-case-id="C01">
<h1>Close comparison for the collections desk</h1>
<nav>{''.join(f'<a href="#{key}">{key.title()}</a>' for key in SECTIONS)}</nav>
<section id="decision"><h2>Decision</h2>
<p>The close is ready for review. Three balances are open and separately supported.</p>
</section>
<section id="evidence"><h2>Evidence and register</h2>
<table id="register"><caption>Three receivables with dispositions and open principal</caption>
<thead><tr><th scope="col" data-field="folio">Folio</th>
<th scope="col" data-field="closing_open_minor">Open balance</th>
<th scope="col" data-field="decision">Disposition</th></tr></thead>
<tbody>{REGISTER_ROW}
<tr data-folio="I02"><td>I02</td><td>220</td><td>UNAPPLIED</td></tr>
<tr data-folio="I03"><td>I03</td><td>340</td><td>QUERY</td></tr>
</tbody></table>
</section>
<section id="exceptions"><h2>Material exceptions</h2>
<section data-folio="I01"><h3>Late credit</h3>{EXCEPTION_ONE}</section>
<section data-folio="I02"><h3>Unapplied amount</h3>
<p>Hold 220 because the payer identity is unresolved. <cite>S02</cite> <cite>BANK-7</cite></p></section>
<section data-folio="I03"><h3>Credit request</h3>
<p>Keep 340 in receivables while approval is pending. <cite>X01</cite> <cite>CR-4</cite></p></section>
</section>
<section id="reconciliation"><h2>Reconciliation</h2>
<p>The cash bridge excludes the next period and separates the current posted fee.</p>
<table id="controls"><caption>Financial control totals in minor units</caption>
<thead><tr><th scope="col">Control</th><th scope="col">Amount</th></tr></thead>
<tbody><tr data-key="open_total_minor"><th scope="row">Open receivables</th><td data-value>1460</td></tr>
<tr data-key="current_fee_minor"><th scope="row">Posted fee</th><td data-value>50</td></tr></tbody>
</table></section>
<section id="handoff"><h2>Reviewer handoff</h2>
<p>The reviewer can reopen outstanding balances in the next morning cycle.</p></section>
</main></body></html>
'''.encode()


def journal(report, *, read=True, review=True, status=True, wrong_digest=False, read_late=False):
    digest = sha256(report).hexdigest()
    payload = {'report_sha256': digest, 'bytes': len(report)}
    events = []

    def emit(action, args, result):
        seq = len(events) + 1
        events.append({'seq': seq, 'action': action, 'args': deepcopy(args), 'result': deepcopy(result)})
        return seq

    def source_reads():
        for source in SOURCES:
            emit('read_case_file', {key: source[key] for key in ('path', 'sha256')}, {'ok': True, 'bytes': 12})

    if read and not read_late:
        source_reads()
    review_seq = emit('review_report', payload, {'ok': True, 'findings': [], **payload}) if review else 0
    receipt = {'run_id': 'run-001', 'task_id': 'T-DEMO', 'case_id': 'C01', **payload,
               'review_seq': review_seq, 'submit_seq': len(events) + 1, 'structural_checks': {'main': True}}
    if wrong_digest:
        receipt['report_sha256'] = 'e' * 64
    emit('submit_report', payload, {'ok': True, 'receipt': receipt})
    if read_late:
        source_reads()
    if status:
        emit('status', {}, {'ok': True, 'receipt': receipt})
    return {'run_id': 'run-001', 'task_id': 'T-DEMO', 'case_id': 'C01', 'events': events, 'receipt': receipt}


def score_html(report, state, contract=CONTRACT):
    from grade import evaluate
    return evaluate(report, state, contract)


class GraderControls(unittest.TestCase):
    def test_native_cli_emits_only_100_point_score(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            report_path = base / 'report.html'
            report_path.write_bytes(REPORT)
            journal_path = base / 'session.json'
            journal_path.write_text(json.dumps(journal(REPORT)))
            contract_path = base / 'report_contract.json'
            contract_path.write_text(json.dumps(CONTRACT))
            out = base / 'rewards'
            cli = subprocess.run([
                sys.executable, '-IB', str(HERE / 'grade.py'), '--report', str(report_path),
                '--journal', str(journal_path), '--contract', str(contract_path), '--out', str(out),
            ], capture_output=True, text=True)
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertEqual(json.loads((out / 'reward.json').read_text()), {'score': 100.0})

    def test_no_registered_artifact_scores_zero(self):
        for payload, state in [(None, {}), (REPORT, {}), (REPORT, journal(REPORT, wrong_digest=True))]:
            with self.subTest(report=bool(payload), state=bool(state)):
                self.assertEqual(score_html(payload, state)['score'], 0)

    def test_wrong_label_and_wrong_amount_are_independently_discriminated(self):
        label = REPORT.replace(b'<td>AFTER_CUTOFF</td>', b'<td>PARTIAL_POSTED</td>')
        outcome = score_html(label, journal(label))
        self.assertEqual(outcome['dimensions']['register'], 25.0)
        self.assertEqual(outcome['dimensions']['financial_controls'], 20.0)
        self.assertEqual(outcome['score'], 95.0)
        amount = REPORT.replace(b'<td data-value>1460</td>', b'<td data-value>1461</td>')
        outcome = score_html(amount, journal(amount))
        self.assertEqual(outcome['dimensions']['register'], 30.0)
        self.assertEqual(outcome['dimensions']['financial_controls'], 10.0)
        self.assertEqual(outcome['score'], 90.0)

    def test_exception_requires_visible_citations_and_explanation(self):
        lossy = REPORT.replace(EXCEPTION_ONE.encode(), b'<p>900 at 17:10</p>')
        outcome = score_html(lossy, journal(lossy))
        self.assertEqual(outcome['dimensions']['exception_evidence'], 14.0)
        self.assertEqual(outcome['dimensions']['register'], 30.0)

    def test_trusted_reads_require_correct_hash_and_precede_submission(self):
        no_reads = score_html(REPORT, journal(REPORT, read=False))
        self.assertEqual(no_reads['dimensions']['process'], 6.0)
        late_reads = score_html(REPORT, journal(REPORT, read_late=True))
        self.assertEqual(late_reads['dimensions']['process'], 6.0)
        bad_hash = journal(REPORT)
        bad_hash['events'][0]['args']['sha256'] = 'e' * 64
        self.assertEqual(score_html(REPORT, bad_hash)['dimensions']['process'], 11.0)

    def test_review_and_readback_must_be_file_bound_and_chronological(self):
        no_review = score_html(REPORT, journal(REPORT, review=False))
        self.assertEqual(no_review['dimensions']['process'], 6.0)
        mismatched = journal(REPORT)
        mismatched['events'][4]['args']['report_sha256'] = 'f' * 64
        self.assertEqual(score_html(REPORT, mismatched)['dimensions']['process'], 6.0)
        no_status = score_html(REPORT, journal(REPORT, status=False))
        self.assertEqual(no_status['dimensions']['delivery'], 6.0)

    def test_hidden_fields_and_forged_state_do_not_earn_points(self):
        hidden = REPORT.replace(b'<td>900</td>', b'<td><span hidden>900</span></td>')
        self.assertEqual(score_html(hidden, journal(hidden))['score'], 95.0)
        hidden_css = REPORT.replace(b'</head>', b'<style>td{display: none !important}</style></head>')
        self.assertEqual(score_html(hidden_css, journal(hidden_css))['dimensions']['register'], 0)
        self.assertEqual(score_html(hidden_css, journal(hidden_css))['dimensions']['financial_controls'], 0)
        forged = journal(REPORT)
        forged['events'][4]['seq'] = 20
        self.assertEqual(score_html(REPORT, forged)['score'], 0)

    def test_print_only_and_decorative_hidden_content_preserve_visible_quality(self):
        print_style = REPORT.replace(b'</head>', b'<style>@media print {nav { display:none; }}</style></head>')
        decorated = print_style.replace(b'<h1>', b'<h1><span hidden>Decoration</span>')
        self.assertEqual(score_html(decorated, journal(decorated))['score'], 100.0)

    def test_money_in_visible_exception_prose_accepts_equivalent_formats(self):
        major = REPORT.replace(b'USD 900 minor units', b'US$9.00')
        self.assertEqual(score_html(major, journal(major))['dimensions']['exception_evidence'], 18.0)

    def test_ordered_release_schedule_is_required_with_independent_points(self):
        contract = deepcopy(CONTRACT)
        contract['schedules'] = [{
            'id': 'release-schedule', 'fields': ['sequence', 'account', 'amount_minor'], 'ordered': True,
            'rows': [{'sequence': 1, 'account': 'BANK-A', 'amount_minor': 900},
                     {'sequence': 2, 'account': 'BANK-B', 'amount_minor': 220}],
        }]
        table = (b'<table id="release-schedule"><caption>Release instructions</caption><thead><tr>'
                 b'<th data-field="sequence">Order</th><th data-field="account">Account</th>'
                 b'<th data-field="amount_minor">Released</th></tr></thead><tbody>'
                 b'<tr><td>1</td><td>BANK-A</td><td>900</td></tr>'
                 b'<tr><td>2</td><td>BANK-B</td><td>220</td></tr></tbody></table>')
        complete = REPORT.replace(b'<section id="handoff">', table + b'<section id="handoff">')
        self.assertEqual(score_html(complete, journal(complete), contract)['score'], 100.0)
        self.assertEqual(score_html(REPORT, journal(REPORT), contract)['score'], 96.0)
        wrong_route = complete.replace(b'<td>BANK-A</td>', b'<td>BANK-C</td>')
        self.assertAlmostEqual(score_html(wrong_route, journal(wrong_route), contract)['score'], 99.333333)

    def test_duplicate_rows_receive_no_points_for_duplicated_identity(self):
        duplicate = REPORT.replace(REGISTER_ROW.encode(), (REGISTER_ROW * 2).encode())
        outcome = score_html(duplicate, journal(duplicate))
        self.assertEqual(outcome['dimensions']['register'], 20.0)

    def test_correct_register_cannot_substitute_for_usable_document(self):
        stripped = REPORT.replace(b'<h1>Close comparison for the collections desk</h1>', b'')
        stripped = stripped.replace(b'The close is ready for review. Three balances are open and separately supported.', b'Pending.')
        stripped = stripped.replace(b'The cash bridge excludes the next period and separates the current posted fee.', b'Computed.')
        stripped = stripped.replace(b'The reviewer can reopen outstanding balances in the next morning cycle.', b'Assigned.')
        outcome = score_html(stripped, journal(stripped))
        self.assertEqual(outcome['dimensions']['register'], 30.0)
        self.assertLess(outcome['dimensions']['document'], 8.0)

    def test_reference_contract_is_not_mutated(self):
        before = deepcopy(CONTRACT)
        score_html(REPORT, journal(REPORT))
        self.assertEqual(CONTRACT, before)


if __name__ == '__main__':
    unittest.main(verbosity=2)
