"""Offline controls for an evidence-based payment desk submission."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from desk_service import Desk
from grade import evaluate


class PaymentDeskTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'session.json'
        self.submission = {'task_id': 'T', 'case_id': 'C', 'rows': [
            {'folio': 'I01', 'amount_minor': 1500, 'decision': 'APPROVE'},
            {'folio': 'I02', 'amount_minor': 200, 'decision': 'HOLD'},
        ], 'summary': {'release_minor': 1500}}
        self.gold = {**self.submission}
        self.desk = Desk(self.path, {'task_id': 'T', 'case_id': 'C', 'operation': 'payment-register',
                                    'folios': ['I01', 'I02'],
                                    'row_fields': ['folio', 'amount_minor', 'decision'],
                                    'summary_fields': ['release_minor'], 'auxiliary_schema': []})

    def test_server_records_complete_batch_once(self):
        receipt = self.desk.submit(self.submission)
        identical = self.desk.submit(self.submission)
        self.assertEqual(receipt, identical)
        state = json.loads(self.path.read_text())
        self.assertEqual(state['receipt'], receipt)
        self.assertEqual(state['entries'], self.submission['rows'])
        self.assertEqual(receipt['operation'], 'payment-register')
        self.assertEqual(receipt['record_count'], 2)

    def test_incomplete_batch_cannot_be_posted(self):
        self.submission['rows'].pop()
        with self.assertRaises(ValueError):
            self.desk.submit(self.submission)
        self.assertIsNone(json.loads(self.path.read_text())['receipt'])

    def test_score_requires_bound_receipt_and_real_business_results(self):
        receipt = self.desk.submit(self.submission)
        answer = {**self.submission, 'receipt': receipt}
        state = json.loads(self.path.read_text())
        self.assertTrue(evaluate(answer, state, self.gold)['pass'])
        self.assertFalse(evaluate(answer, None, self.gold)['pass'])
        answer['summary'] = {'release_minor': 1700}
        self.assertFalse(evaluate(answer, state, self.gold)['pass'])

    def test_harbor_isolated_python_writes_reward(self):
        directory = Path(self.temp.name)
        for file in ('grade.py', 'desk_service.py'):
            shutil.copyfile(Path(__file__).with_name(file), directory / file)
        (directory / 'expected.json').write_text(json.dumps(self.gold), encoding='utf-8')
        answer = directory / 'answer.json'
        answer.write_text(json.dumps({**self.submission, 'receipt': self.desk.submit(self.submission)}), encoding='utf-8')
        subprocess.run([sys.executable, '-IB', str(directory / 'grade.py'), '--answer', str(answer),
                        '--journal', str(self.path), '--out', str(directory / 'verifier')], check=True)
        reward = json.loads((directory / 'verifier/reward.json').read_text())
        self.assertEqual(reward, {'business_score': 1.0, 'pass': 1.0})


if __name__ == '__main__':
    unittest.main()
