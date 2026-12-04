"""Verify the offline report desk's byte custody and observable review sequence."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from desk_service import Desk


def test_report_roundtrip():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        data = root / 'data'
        data.mkdir()
        actual = b'Key,Value\r\nClock,2026-10-16\r\n'
        (data / 'fixture.csv').write_bytes(actual)
        scope = {'task_id': 'T-EX', 'case_id': 'T-EX-C01',
                 'files': {'fixture.csv': sha256(actual).hexdigest()},
                 'report': {'sections': ['decision', 'evidence', 'exceptions', 'reconciliation', 'handoff'],
                            'register_fields': ['folio', 'amount'], 'control_keys': ['total'], 'folios': ['I01']}}
        report = root / 'report.html'
        journal = root / 'session.json'
        desk = Desk(journal, data, report, scope)
        body = '\r\n'.join([
            '<!doctype html><html lang="en"><head><title>Treasury report</title></head><body>',
            '<main data-task-id="T-EX" data-case-id="T-EX-C01">',
            '<section id="decision"><h2>Decision</h2><p>Record the matched case only.</p></section>',
            '<section id="evidence"><h2>Evidence</h2><p>Use the printed I01 record.</p>',
            '<table id="register"><thead><tr><th data-field="folio">Folio</th><th data-field="amount">Amount</th></tr></thead>',
            '<tbody><tr data-folio="I01"><td>I01</td><td>25</td></tr></tbody></table></section>',
            '<section id="exceptions"><h2>Exceptions</h2><section data-folio="I01"><p>Verified the marker.</p></section></section>',
            '<section id="reconciliation"><h2>Reconciliation</h2><p>One confirmed amount.</p>',
            '<table id="controls"><tr data-key="total"><th>Total</th><td data-value>25</td></tr></table></section>',
            '<section id="handoff"><h2>Handoff</h2><p>Ready for internal filing.</p></section>',
            '</main></body></html>',
        ])
        assert desk.dispatch('read_case_file', 'fixture.csv')['text'].encode() == actual
        refused = desk.dispatch('submit_reviewed_report', sha256(body.encode()).hexdigest())
        assert not refused['ok'] and not report.exists()
        assert not desk.dispatch('review_report', body.replace('I01</td>', 'I02</td>'))['ok']
        assert not desk.dispatch('review_report', body.replace('<main ', '<main onclick="alert(1)" '))['ok']
        good = desk.dispatch('review_report', body)
        assert good['ok'] and good['bytes'] == len(body.encode())
        assert not desk.dispatch('submit_report', body.replace('<main ', '<main onclick="alert(1)" '))['ok']
        commit = desk.dispatch('submit_reviewed_report', good['report_sha256'])
        assert commit['ok'] and report.read_bytes() == body.encode()
        assert commit['receipt'] == desk.dispatch('status')['receipt']
        state = json.loads(journal.read_bytes())
        events = state['events']
        assert [event['seq'] for event in events] == list(range(1, len(events) + 1))
        assert events[0]['args']['sha256'] == sha256(actual).hexdigest()
        assert 'text' not in events[0]['result']
        assert state['receipt']['report_sha256'] == good['report_sha256'] == sha256(report.read_bytes()).hexdigest()
        assert state['receipt']['review_seq'] < state['receipt']['submit_seq'] < events[-1]['seq']
        assert not desk.dispatch('read_case_file', '../report.html')['ok']
        partial_desk = Desk(root / 'partial.json', data, root / 'partial.html', scope)
        partial = body.replace('I01</td>', 'I02</td>')
        assert not partial_desk.dispatch('review_report', partial)['ok']
        partial_receipt = partial_desk.dispatch('submit_report', partial)['receipt']
        assert partial_receipt['review_seq'] is None
        assert (root / 'partial.html').read_bytes() == partial.encode()


if __name__ == '__main__':
    test_report_roundtrip()
    print('Report desk round-trip, revision gates, byte fidelity, and events verified.')
