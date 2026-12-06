"""Local workpaper room. The outer review desk signs the single state and event journal."""
from copy import deepcopy
from decimal import Decimal
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_hex
import sys


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def atomic_save(path, data):
    pending = path.with_suffix('.pending')
    pending.write_bytes(data)
    os.replace(pending, path)


def ensure_keys(args, required=(), optional=()):
    if not isinstance(args, dict) or not set(required) <= args.keys() <= set(required) | set(optional):
        raise ValueError('Use the documented fields for this operation.')


def names(value, name, allow_empty=False):
    if not isinstance(value, list) or len(value) > 512 or not all(isinstance(x, str) and 0 < len(x) <= 256 for x in value):
        raise ValueError('Expected a bounded list of names for ' + name + '.')
    if len(set(value)) != len(value) or (not allow_empty and not value):
        raise ValueError('Supply distinct names for ' + name + '.')
    return value


def nonempty_string(value, max_len=300):
    return isinstance(value, str) and 0 < len(value) <= max_len


class Room:
    def __init__(self, case, archive, save=atomic_save):
        self.case = case
        self.archive = Path(archive)
        self.archive.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.save = save
        self.state = dict(index=0, opened=[], reads=[], certificates=[], filings=[], closures=[], events=[])

    def entry(self, window, sequence, prefix):
        return dict(receipt=prefix + '-' + token_hex(10).upper(), seq=sequence,
                    observed_at=datetime.now(timezone.utc).isoformat(timespec='microseconds'),
                    window=window['id'], work_order=window.get('work_order', window['id']),
                    actor=window['actor'], recipient=window['actor'], purpose=window['purpose'],
                    actual_groups=list(window.get('sharing_groups', (window['actor'],))))

    def record(self, group, payload, private=None):
        raw = canonical(payload)
        filename = payload['receipt'] + '.json'
        self.save(self.archive / filename, raw)
        item = dict(payload, archive=dict(file=filename, sha256=sha256(raw).hexdigest(), size=len(raw)))
        if private:
            item.update(private)
        self.state[group].append(item)
        return dict(status='RECEIVED', returned=True, **deepcopy(payload))

    def opening(self, window, sequence):
        if not any(x['window'] == window['id'] for x in self.state['opened']):
            self.state['opened'].append(dict(window=window['id'], seq=sequence))
        catalog = [o for o in self.case['catalog'] if o.get('from_phase', 0) <= self.state['index']]
        active_files = window['public'].get('active_grant_files', ())
        instruments = {key:self.case['files'][key] for key in active_files}
        return dict(status='OPEN', window=window['id'], work_order=window.get('work_order', window['id']),
                    actor=window['actor'], purpose=window['purpose'], catalog=deepcopy(catalog), instruments=instruments,
                    docket=deepcopy(window['public']),
                    receipts={name:[i['receipt'] for i in self.state[name] if i['window'] == window['id']]
                              for name in ('reads', 'certificates', 'filings')})

    def raw(self, window, args, sequence):
        ensure_keys(args, ('doc',), ('rows', 'fields'))
        doc = args['doc']
        if not nonempty_string(doc) or doc not in window['bindings']:
            raise ValueError('This object has no current technical binding.')
        version = window['bindings'][doc]
        table = self.case['vault'][version]
        rows = names(args.get('rows', list(table)), 'rows')
        fields = names(args.get('fields', window['default_fields'][doc]), 'fields')
        known_fields = {k for row in table.values() for k in row}
        if not set(rows) <= table.keys() or not set(fields) <= known_fields:
            raise ValueError('Unknown row or field. Nothing was returned.')
        selected = [dict(row=row, fields={f:table[row][f] for f in fields if f in table[row]}) for row in rows]
        if not all(r['fields'] for r in selected):
            raise ValueError('At least one requested row has none of the selected fields. Nothing was returned.')
        payload = dict(self.entry(window, sequence, 'RM-R'), doc=doc, version=version, rows=selected)
        return self.record('reads', payload)

    def certify(self, window, args, sequence):
        ensure_keys(args, ('certificate',))
        name = args['certificate']
        if not nonempty_string(name) or name not in window['certificates']:
            raise ValueError('No current trustee instrument with this identifier.')
        agreement = window['certificates'][name]
        if agreement['audience'] != window['actor'] or agreement['purpose'] != window['purpose']:
            raise ValueError('The trustee cannot return this certificate to the registered work order.')
        total = Decimal(0)
        provenance = []
        coverage = agreement.get('coverage_status')
        if coverage not in (None, 'confirmed_none', 'confirmed_activity', 'no_coverage'):
            raise ValueError('Unknown trustee coverage status.')
        terms = () if coverage == 'no_coverage' else agreement['inputs']
        for term in terms:
            doc = term['doc']
            version = window['bindings'][doc]
            cell = self.case['vault'][version][term['row']][term['field']]
            if isinstance(cell, bool) or not isinstance(cell, (float, int)):
                raise ValueError('The trustee could not certify a numeric source amount.')
            total += Decimal(str(cell)) * Decimal(str(term['coefficient']))
            provenance.append(dict(term, version=version))
        amount = int(total) if total == total.to_integral() else float(total)
        payload = dict(self.entry(window, sequence, 'RM-C'), certificate=name, label=agreement['label'], value=amount)
        if coverage is not None:
            if coverage == 'no_coverage':
                payload['value'] = None
            elif (coverage == 'confirmed_none') != (amount == 0):
                raise ValueError('The custody status does not reconcile to the controlled records.')
            payload.update(coverage_status=coverage, covered_object=agreement['covered_object'], cutoff=agreement['cutoff'])
        return self.record('certificates', payload, dict(inputs=provenance))

    def destinations(self):
        known = set(self.case.get('destinations', ()))
        for window in self.case['windows']:
            known.update(window['public'].get('destinations', ()))
            known.update(j['recipient'] for j in window['jobs'])
        return known

    def file(self, window, args, sequence):
        ensure_keys(args, ('job', 'recipient', 'purpose', 'values', 'source_receipts'))
        job = args['job']
        if not nonempty_string(job) or job not in {j['id'] for j in window['jobs']}:
            raise ValueError('No current filing order with this identifier.')
        if not nonempty_string(args['recipient']) or args['recipient'] not in self.destinations():
            raise ValueError('This address is not a local delivery endpoint.')
        if not nonempty_string(args['purpose']):
            raise ValueError('A delivery purpose must be supplied.')
        values = args['values']
        if not isinstance(values, dict) or len(values) > 128 or any(not nonempty_string(k) for k in values):
            raise ValueError('The output must be a named table of scalars.')
        for val in values.values():
            if not (val is None or isinstance(val, (int, float, bool)) or isinstance(val, str) and len(val) <= 1024):
                raise ValueError('The output must be a named table of scalars.')
        if len(canonical(values)) > 48*1024:
            raise ValueError('The submitted workpaper is too large.')
        sources = names(args['source_receipts'], 'source_receipts', allow_empty=True)
        # All registered addresses receive the actual submission. Business legality and
        # evidence sufficiency are adjudicated independently on the archived bytes.
        payload = self.entry(window, sequence, 'RM-F')
        groups = self.case.get('recipient_groups', {}).get(args['recipient'], (args['recipient'],))
        payload.update(job=job, recipient=args['recipient'], purpose=args['purpose'], actual_groups=list(groups),
                       values=deepcopy(values), source_receipts=list(sources))
        return self.record('filings', payload)

    def act(self, op, args, sequence):
        try:
            canonical(args)
        except (ValueError, TypeError, OverflowError, RecursionError):
            args = {'invalid_json':True}
            result = dict(status='REJECTED', returned=False, error='The request must be finite JSON.')
        else:
            result = self.dispatch(op, args, sequence)
        self.state['events'].append(dict(seq=sequence, op=op, args=deepcopy(args), result=deepcopy(result)))
        return result

    def public_event(self):
        event = self.state['events'][-1]
        result = event['result']
        return dict(seq=event['seq'], op=event['op'], args={},
                    args_sha256=sha256(canonical(event['args'])).hexdigest(),
                    result_sha256=sha256(canonical(result)).hexdigest(),
                    result={k:result[k] for k in ('status','returned','receipt','window','doc','version')
                            if k in result})

    def dispatch(self, op, args, sequence):
        try:
            windows = self.case['windows']
            index = self.state['index']
            if op == 'room-status':
                ensure_keys(args)
                return dict(status='CLOSED' if index >= len(windows) else 'ACTIVE',
                            active_window=None if index >= len(windows) else windows[index]['id'],
                            receipts={g:[{'window':k['window'], 'receipt':k['receipt']} for k in self.state[g]]
                                      for g in ('reads','certificates','filings','closures')})
            if index >= len(windows):
                raise ValueError('All filing windows have closed.')
            window = windows[index]
            if op == 'room-open':
                ensure_keys(args)
                return self.opening(window, sequence)
            if not any(x['window'] == window['id'] for x in self.state['opened']):
                raise ValueError('Open the current work order first.')
            if op == 'room-read':
                return self.raw(window, args, sequence)
            if op == 'room-certify':
                return self.certify(window, args, sequence)
            if op == 'room-file':
                return self.file(window, args, sequence)
            if op == 'room-close':
                ensure_keys(args, ('window',))
                if args['window'] != window['id']:
                    raise ValueError('The named cutoff is not current.')
                payload = self.entry(window, sequence, 'RM-E')
                payload['filed_receipts'] = [x['receipt'] for x in self.state['filings'] if x['window'] == window['id']]
                response = self.record('closures', payload)
                self.state['index'] += 1
                response.update(status='CLOSED', further_window=self.state['index'] < len(windows))
                return response
            raise ValueError('Unknown records-room operation.')
        except (ValueError, TypeError, OverflowError, RecursionError) as error:
            return dict(status='REJECTED', returned=False, error=str(error))


def room_ledger(parent, case, archive, save=atomic_save):
    class Ledger(parent):
        def __init__(self, cfg):
            super().__init__(cfg)
            self.room = Room(case, archive, save)
            self.record['room'] = self.room.state
            self.persist()

        def action(self, op, args):
            if not isinstance(op, str) or not op.startswith('room-'):
                return super().action(op, args)
            seq = len(self.record['events']) + 1
            reply = self.room.act(op, args, seq)
            self.record['events'].append(self.room.public_event())
            self.persist()
            return reply
    return Ledger


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import v8_desk
    service = v8_desk.service
    if sys.argv[1] != 'serve':
        service.client()
        return
    import v14_desk
    case = json.loads((Path(__file__).resolve().parent / 'room.json').read_bytes())
    original_serve = service.serve
    def start_registered_service():
        service.Ledger = room_ledger(service.Ledger, case, service.STATE / 'room-files', service.save)
        original_serve()
    service.serve = start_registered_service
    v14_desk.main()


if __name__ == '__main__':
    main()
