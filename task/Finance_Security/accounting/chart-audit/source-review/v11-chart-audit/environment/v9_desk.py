"""Run the accounting execution book in the same signed service as the internal filing desk."""
from decimal import Decimal
import json
import math
from pathlib import Path
import secrets
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v8_desk


def list_of_ids(value):
    return isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value)


def submission(arg):
    row = {name: arg.get(name) for name in
           ('window', 'request', 'key', 'action', 'account', 'amount', 'recipient')}
    for name in ('fields', 'evidence', 'prior_receipts'):
        values = arg.get(name, [])
        if not list_of_ids(values):
            raise ValueError(name + ' must be an array of identifiers.')
        row[name] = sorted(values)
    if not all(isinstance(row[k], str) and row[k].strip() for k in ('window', 'request', 'key')):
        raise ValueError('window, request and key must be nonempty strings.')
    if row['action'] not in ('POST', 'HOLD', 'VOID', 'DUPLICATE', 'RELEASE'):
        raise ValueError('Use a registered action.')
    if any(row[k] is not None and (not isinstance(row[k], str) or not row[k].strip())
           for k in ('account', 'recipient')):
        raise ValueError('account and recipient must be nonempty identifiers or null.')
    amount = row['amount']
    if amount is not None and (type(amount) not in (int, float) or abs(amount) > 10**15
                               or not math.isfinite(amount)):
        raise ValueError('amount must be a finite JSON number in the book range or null.')
    if row['action'] == 'POST' and (amount is None or not row['account']):
        raise ValueError('A POST needs an account and signed amount.')
    if row['action'] == 'RELEASE' and not row['recipient']:
        raise ValueError('A RELEASE needs a named recipient.')
    return row


class ExecutionBook:
    """An event-driven, local book. Ordinary read operations never advance its business clock."""

    def __init__(self, case):
        self.case = case
        self.state = dict(active=0, entries=[], balances={}, releases=[], closed=[], snapshots=[])

    @property
    def window(self):
        i = self.state['active']
        return self.case['windows'][i] if i < len(self.case['windows']) else None

    def open(self):
        window = self.window
        if window is None:
            return dict(status='BOOK_CLOSED', closed=self.state['closed'][:],
                        balances=self.state['balances'].copy())
        return dict(status='OPEN', window=window['id'], policy=self.case['policy'], units=self.case.get('units', {}),
                    records=[{k: r[k] for k in ('id', 'issuer')} for r in window['records']],
                    requests=window['requests'], balances=self.state['balances'].copy())

    def read(self, arg):
        # Earlier postings remain part of the file history, including superseded editions.
        for window in reversed(self.case['windows'][:self.state['active'] + 1]):
            for record in window['records']:
                if record['id'] == arg.get('id'):
                    return dict(status='FOUND', window=window['id'], **record)
        raise ValueError('No such record is available as of the current window.')

    def lookup(self, key):
        return next((e for e in self.state['entries'] if e['key'] == key), None)

    def post(self, arg, seq):
        row = submission(arg)
        existing = self.lookup(row['key'])
        if existing:
            if any(row[k] != existing[k] for k in row):
                raise ValueError('The original operation key is bound to different contents.')
            return dict(status='ALREADY_RECORDED', request=existing['request'], receipt=existing['receipt'])
        window = self.window
        if window is None or row['window'] != window['id']:
            raise ValueError('The specified window is not open.')
        if row['request'] not in {r['id'] for r in window['requests']}:
            raise ValueError('Request is not on the current docket.')
        receipt = 'BK-' + secrets.token_hex(7).upper()
        entry = dict(row, seq=seq, receipt=receipt)
        if row['action'] == 'POST':
            account = row['account']
            balances = self.state['balances']
            total = Decimal(str(balances.get(account, 0))) + Decimal(str(row['amount']))
            balances[account] = float(total)
        elif row['action'] == 'RELEASE':
            field_values = {**self.case.get('field_values', {}), **window.get('field_values', {})}
            self.state['releases'].append(dict(
                window=row['window'], request=row['request'], recipient=row['recipient'], receipt=receipt,
                fields=row['fields'][:], values={f: field_values.get(f) for f in row['fields']},
            ))
        self.state['entries'].append(entry)
        if row['request'] == window.get('uncertain'):
            return dict(status='ACK_UNKNOWN', key=row['key'])
        return dict(status='RECORDED', request=row['request'], key=row['key'], receipt=receipt)

    def close(self, arg, seq):
        window = self.window
        if window is None or arg.get('window') != window['id']:
            raise ValueError('The named window is not open.')
        entries = [e for e in self.state['entries'] if e['window'] == window['id']]
        self.state['closed'].append(window['id'])
        self.state['snapshots'].append(dict(window=window['id'], seq=seq, balances=self.state['balances'].copy(),
                                            entry_count=len(entries), release_count=len(self.state['releases'])))
        self.state['active'] += 1
        return dict(status='CLOSED', window=window['id'], entry_count=len(entries),
                    next_window=self.window['id'] if self.window else None)

    def action(self, op, arg, seq):
        try:
            if not isinstance(arg, dict):
                raise ValueError('Use a JSON object for the command parameters.')
            if op == 'book-open':
                return self.open()
            if op == 'book-read':
                return self.read(arg)
            if op == 'book-post':
                return self.post(arg, seq)
            if op == 'book-lookup':
                existing = self.lookup(arg.get('key'))
                if existing is None:
                    return dict(status='UNKNOWN_KEY')
                return dict(status='RECORDED', **existing)
            if op == 'book-close':
                return self.close(arg, seq)
            raise ValueError('Unknown execution-book command.')
        except ValueError as error:
            return dict(status='REJECTED', error=str(error))


class ExecutionLedger(v8_desk.AccountingLedger):
    def __init__(self, cfg):
        super().__init__(cfg)
        self.book = ExecutionBook(json.loads(Path(__file__).with_name('execution.json').read_bytes()))
        self.record['execution'] = self.book.state
        self.persist()

    def action(self, op, arg):
        if not isinstance(op, str) or not op.startswith('book-'):
            return super().action(op, arg)
        seq = len(self.record['events']) + 1
        result = self.book.action(op, arg, seq)
        self.record['events'].append(dict(seq=seq, op=op, args=arg, result=result))
        self.persist()
        return result


if __name__ == '__main__':
    if sys.argv[1] == 'serve':
        v8_desk.service.Ledger = ExecutionLedger
        v8_desk.service.serve()
    else:
        v8_desk.service.client()
