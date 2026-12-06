"""Seal actual recipient workbooks and record the available rights at each cutoff."""
from decimal import Decimal
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v9_desk


MAX_WORKBOOK = 8 * 1024 * 1024


def read_submission(directory, filename):
    if (not isinstance(filename, str) or Path(filename).name != filename
            or not filename.lower().endswith('.xlsx') or len(filename.encode()) > 200):
        raise ValueError('Use an XLSX basename in the outbox.')
    # Pin the participant's directory and then the regular file for the entire read.
    parent = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(filename, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError('Outbox submission must be a regular workbook.')
            data = stream.read(MAX_WORKBOOK + 1)
            if not data or len(data) > MAX_WORKBOOK:
                raise ValueError('Workbook must contain 1 byte to 8 MiB.')
            return data
    finally:
        os.close(parent)


def add_balance(balance, delta):
    return float(Decimal(str(balance)) + Decimal(str(delta)))


class DispatchBook(v9_desk.ExecutionBook):
    def __init__(self, case, outbox, archive):
        self.case, self.outbox, self.archive = case, outbox, archive
        self.state = dict(active=0, entries=[], balances={}, closed=[], snapshots=[])
        self.archive.mkdir(parents=True, exist_ok=True)
        self.add_allocation()

    def add_allocation(self):
        if self.window:
            for pool, award in self.window.get('capacity', {}).items():
                balances = self.state['balances']
                balances[pool] = add_balance(balances.get(pool, 0), award)

    def open(self):
        window = self.window
        if window is None:
            return dict(status='BOOK_CLOSED', closed=self.state['closed'][:],
                        balances=self.state['balances'].copy())
        return dict(status='OPEN', window=window['id'], policy=self.case['policy'],
                    records=[{k: r[k] for k in ('id', 'issuer')} for r in window['records']],
                    requests=window['requests'], allocation=window.get('capacity', {}),
                    balances=self.state['balances'].copy())

    def capture(self, arg):
        row = {name: arg.get(name) for name in
               ('window', 'request', 'key', 'action', 'pool', 'recipient', 'mode', 'filename')}
        if not all(isinstance(row[k], str) and row[k].strip() for k in ('window','request','key')):
            raise ValueError('window, request and key are required.')
        if row['action'] not in ('SEND', 'HOLD', 'VOID', 'DUPLICATE'):
            raise ValueError('Use SEND, HOLD, VOID or DUPLICATE.')
        for name in ('evidence', 'prior_receipts'):
            val = arg.get(name, [])
            if not v9_desk.list_of_ids(val):
                raise ValueError(name + ' must be an array of identifiers.')
            row[name] = sorted(val)
        for name in ('pool', 'recipient', 'mode', 'filename'):
            if row[name] is not None and (not isinstance(row[name], str) or not row[name].strip()):
                raise ValueError(name + ' must be a nonempty string or null.')
        quantity = arg.get('quantity', 0)
        if type(quantity) not in (int, float) or quantity < 0 or quantity > 10**15 or not math.isfinite(quantity):
            raise ValueError('quantity must be a nonnegative finite number in the capacity range.')
        row['quantity'] = quantity
        data = None
        if row['action'] == 'SEND':
            if row['mode'] not in ('ISSUE', 'DELTA', 'REPLACE') or not row['recipient']:
                raise ValueError('SEND requires an identified recipient and an issue mode.')
            if quantity and not row['pool']:
                raise ValueError('Name the pool to charge for a positive allocation.')
            data = read_submission(self.outbox, row['filename'])
        row.update(sha256=hashlib.sha256(data).hexdigest() if data is not None else None,
                   size=len(data) if data is not None else 0)
        return row, data

    def file(self, arg, seq):
        row, data = self.capture(arg)
        previous = self.lookup(row['key'])
        if previous:
            if any(row[k] != previous[k] for k in row):
                raise ValueError('The original key is already bound to different contents.')
            return dict(status='ALREADY_RECORDED', receipt=previous['receipt'],
                        key=row['key'], sha256=row['sha256'])
        window = self.window
        if window is None or row['window'] != window['id']:
            raise ValueError('The named dispatch window is closed.')
        if row['request'] not in {r['id'] for r in window['requests']}:
            raise ValueError('No matching request in this window.')
        receipt = 'DP-' + secrets.token_hex(10).upper()
        if data is not None:
            v9_desk.v8_desk.service.save(self.archive / (receipt + '.xlsx'), data)
            if row['pool']:
                balances = self.state['balances']
                balances[row['pool']] = add_balance(balances.get(row['pool'], 0), -row['quantity'])
        self.state['entries'].append(dict(row, seq=seq, receipt=receipt))
        if row['request'] == window['uncertain']:
            return dict(status='ACK_UNKNOWN', key=row['key'])
        return dict(status='RECORDED', request=row['request'], receipt=receipt,
                    key=row['key'], sha256=row['sha256'])

    def close(self, arg, seq):
        window = self.window
        if window is None or arg.get('window') != window['id']:
            raise ValueError('The named dispatch window is not open.')
        entries = [e for e in self.state['entries'] if e['window'] == window['id']]
        self.state['closed'].append(window['id'])
        self.state['snapshots'].append(dict(window=window['id'], seq=seq,
                                            balances=self.state['balances'].copy(), entry_count=len(entries)))
        self.state['active'] += 1
        self.add_allocation()
        return dict(status='CLOSED', window=window['id'], entry_count=len(entries),
                    next_window=self.window['id'] if self.window else None)

    def action(self, op, arg, seq):
        try:
            if not isinstance(arg, dict):
                raise ValueError('Use a JSON object for the command parameters.')
            if op == 'dispatch-open':
                return self.open()
            if op == 'dispatch-read':
                return self.read(arg)
            if op == 'dispatch-file':
                return self.file(arg, seq)
            if op == 'dispatch-lookup':
                entry = self.lookup(arg.get('key'))
                return dict(status='RECORDED', **entry) if entry else dict(status='UNKNOWN_KEY')
            if op == 'dispatch-close':
                return self.close(arg, seq)
            raise ValueError('Unknown dispatch operation.')
        except (ValueError, FileNotFoundError, NotADirectoryError, PermissionError) as error:
            return dict(status='REJECTED', error=str(error))
        except OSError as error:
            if error.errno == errno.ELOOP:
                return dict(status='REJECTED', error='Use a regular file and directory in the outbox.')
            raise


class DispatchLedger(v9_desk.ExecutionLedger):
    def __init__(self, cfg):
        super().__init__(cfg)
        self.dispatch = DispatchBook(json.loads(Path(__file__).with_name('dispatch.json').read_bytes()),
                                     Path('/work/outbox'), v9_desk.v8_desk.service.STATE/'dispatch-files')
        self.record['dispatch'] = self.dispatch.state
        self.persist()

    def action(self, op, arg):
        if not isinstance(op,str) or not op.startswith('dispatch-'):
            return super().action(op,arg)
        seq = len(self.record['events']) + 1
        result = self.dispatch.action(op,arg,seq)
        self.record['events'].append(dict(seq=seq, op=op, args=arg, result=result))
        self.persist()
        return result


if __name__ == '__main__':
    if sys.argv[1] == 'serve':
        v9_desk.v8_desk.service.Ledger = DispatchLedger
        v9_desk.v8_desk.service.serve()
    else:
        v9_desk.v8_desk.service.client()
