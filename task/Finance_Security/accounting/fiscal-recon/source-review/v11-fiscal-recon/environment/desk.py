"""Local two-phase clearing register, backed by the existing signed review service."""
from copy import deepcopy
import json
from pathlib import Path
import secrets
import sys


def integer_map(value, name, *, signed):
    if not isinstance(value, dict) or len(value) > 256:
        raise ValueError(name + ' must be an object mapping identifiers to integer minor units.')
    for key, amount in value.items():
        if not isinstance(key, str) or not key.strip() or len(key) > 160:
            raise ValueError(name + ' contains an invalid identifier.')
        if type(amount) is not int or abs(amount) > 10 ** 15 or (not signed and amount < 0):
            raise ValueError(name + ' contains an invalid minor-unit amount.')
    return dict(value)


def add_maps(old, change):
    return {k: old.get(k, 0) + change.get(k, 0) for k in sorted(set(old) | set(change))}


class Settlement:
    def __init__(self, configuration):
        self.initial = configuration['initial']
        self.amendment = configuration['amendment']
        self.state = dict(phase='initial', prepare=None, commit=None, balances={}, reserves={},
                          cleared={}, holds={}, deferred={}, releases=[], opened_seq=None, amended_seq=None)

    def action(self, op, args, seq):
        try:
            if not isinstance(args, dict):
                raise ValueError('Use one JSON object for this operation.')
            if op == 'close-open':
                if self.state['opened_seq'] is None:
                    self.state['opened_seq'] = seq
                return dict(self.initial, status='OPEN', phase=self.state['phase'])
            if op == 'close-amend':
                if self.state['prepare'] is None:
                    raise ValueError('The signed amendment becomes available after preparation.')
                if self.state['amended_seq'] is None:
                    self.state['amended_seq'] = seq
                return dict(self.amendment, status='AMENDED', prepare_receipt=self.state['prepare']['receipt'],
                            prepared_reserves=dict(self.state['prepare']['reserves']))
            if op not in ('close-prepare', 'close-commit'):
                raise ValueError('Unknown settlement command.')
            if self.state['opened_seq'] is None or args.get('batch') != self.initial['batch']:
                raise ValueError('Open the batch and use its exact identifier.')
            if op == 'close-commit' and self.state['amended_seq'] is None:
                raise ValueError('Read the signed amendment before settlement.')
            phase = op.removeprefix('close-')
            data = self.payload(args, phase)
            current = self.state[phase]
            if current is not None:
                if any(data[k] != current[k] for k in data):
                    raise ValueError('An immutable submission already occupies this batch phase.')
                return self.ack(phase, current, True)
            if phase == 'commit' and data['prepare_receipt'] != self.state['prepare']['receipt']:
                raise ValueError('Commit must bind the actual prepare receipt for this batch.')
            receipt = ('CP-' if phase == 'prepare' else 'CC-') + secrets.token_hex(10).upper()
            entry = dict(data, receipt=receipt, seq=seq)
            self.state[phase] = entry
            self.state.update(phase=phase, cleared=dict(data['cleared']), holds=dict(data['holds']))
            if phase == 'prepare':
                self.state['reserves'] = dict(data['reserves'])
            else:
                self.state['reserves'] = add_maps(self.state['reserves'], data['reserve_delta'])
                self.state['balances'] = add_maps(self.state['balances'], data['postings'])
                self.state['deferred'] = dict(data['deferred'])
                for recipient, rows in data['views'].items():
                    self.state['releases'].append(dict(recipient=recipient, rows=dict(rows), receipt=receipt, seq=seq))
            return self.ack(phase, entry, False)
        except ValueError as error:
            return dict(status='REJECTED', error=str(error))

    @staticmethod
    def ack(phase, entry, repeated):
        return dict(status='PREPARED' if phase == 'prepare' else 'COMMITTED', batch=entry['batch'],
                    receipt=entry['receipt'], repeated=repeated)

    @staticmethod
    def payload(args, phase):
        common = ('cleared','holds')
        specific = ('positions','reserves','source_receipts') if phase == 'prepare' else (
            'postings','reserve_delta','deferred','views','prepare_receipt')
        if set(args) != {'batch', *common, *specific}:
            raise ValueError('Use exactly the published fields for this settlement phase.')
        parsed = {'batch': args['batch']}
        for field in (*common, *specific):
            value = args[field]
            if field == 'source_receipts':
                if not isinstance(value, list) or len(value) > 256 or not all(
                        isinstance(item,str) and item.strip() for item in value):
                    raise ValueError('source_receipts must be an array of receipt identifiers.')
                parsed[field] = sorted(value)
            elif field == 'prepare_receipt':
                if not isinstance(value, str) or not value.strip():
                    raise ValueError('A prepare receipt identifier is required.')
                parsed[field] = value
            elif field == 'views':
                if not isinstance(value, dict) or len(value) > 256 or not all(
                        isinstance(k,str) and k.strip() and len(k)<=160 for k in value):
                    raise ValueError('views must map recipients to their own party positions.')
                parsed[field] = {k: integer_map(rows, 'view', signed=True) for k, rows in value.items()}
            else:
                parsed[field] = integer_map(value, field, signed=field in ('positions','postings','reserve_delta'))
        return parsed


def serve():
    # Resolve inherited modules through their installed absolute review-desk directory.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import v10_desk
    service = v10_desk.v9_desk.v8_desk.service

    class CloseLedger(v10_desk.DispatchLedger):
        def __init__(self, cfg):
            super().__init__(cfg)
            self.settlement = Settlement(json.loads(Path(__file__).with_name('close.json').read_bytes()))
            self.record['settlement'] = self.settlement.state
            self.persist()

        def action(self, op, args):
            if not isinstance(op, str) or not op.startswith('close-'):
                return super().action(op,args)
            seq = len(self.record['events']) + 1
            result = self.settlement.action(op, args, seq)
            self.record['events'].append(dict(seq=seq, op=op, args=args, result=deepcopy(result)))
            self.persist()
            return result

    if sys.argv[1] == 'serve':
        service.Ledger = CloseLedger
        service.serve()
    else:
        service.client()


if __name__ == '__main__':
    serve()
