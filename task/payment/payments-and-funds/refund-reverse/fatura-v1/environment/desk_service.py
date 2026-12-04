"""Run a single scoped payment desk with a durable, service-owned journal."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import socketserver
import sys

MAX_BYTES = 2 * 1024 * 1024


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def parse(raw):
    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError('Duplicate JSON property')
        return result

    def reject_number(value):
        raise ValueError(f'Non-finite JSON number: {value}')

    if len(raw) > MAX_BYTES:
        raise ValueError('JSON exceeds maximum size')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_number)


def business_entries(rows, summary, effect):
    if effect is None:
        return rows
    if 'summary_field' in effect:
        entries = summary[effect['summary_field']]
        if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
            raise ValueError('Expected structured business entries in the summary')
        return entries
    return [{key: row[key] for key in effect['fields']} for row in rows
            if not effect.get('filter') or row[effect['filter']] in effect['values']]


class Desk:
    def __init__(self, path, scope):
        self.path = path
        self.scope = scope
        if not path.exists():
            self.save({'run_id': secrets.token_hex(16), 'entries': [], 'summary': {}, 'business_entries': [], 'receipt': None})

    def state(self):
        return parse(self.path.read_bytes())

    def save(self, state):
        temporary = self.path.with_suffix('.next')
        with temporary.open('w', encoding='utf-8') as handle:
            handle.write(canonical(state) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        temporary.chmod(0o644)
        temporary.replace(self.path)

    def submit(self, payload):
        task_id, case_id = (self.scope[k] for k in ('task_id', 'case_id'))
        if not isinstance(payload, dict) or set(payload) != {'task_id', 'case_id', 'rows', 'summary'}:
            raise ValueError('Expected task_id, case_id, rows and summary')
        if (payload['task_id'], payload['case_id']) != (task_id, case_id):
            raise ValueError('Task or case does not match the desk')
        rows, summary = (payload[k] for k in ('rows', 'summary'))
        fields = set(self.scope['row_fields'])
        if not isinstance(rows, list) or any(not isinstance(row, dict) or set(row) != fields for row in rows):
            raise ValueError('An invoice row has an invalid field set')
        folios = [row['folio'] for row in rows]
        if any(not isinstance(folio, str) for folio in folios) or sorted(folios) != sorted(self.scope['folios']):
            raise ValueError('Submit exactly one row per assigned folio')
        if not isinstance(summary, dict) or set(summary) != set(self.scope['summary_fields']):
            raise ValueError('Invalid summary field set')
        digest = hashlib.sha256(canonical(payload).encode()).hexdigest()
        state = self.state()
        if receipt := state['receipt']:
            if receipt['payload_sha256'] != digest:
                raise ValueError('The desk already registered a different batch')
            return receipt
        entries = business_entries(rows, summary, self.scope.get('effect'))
        receipt = {'task_id': task_id, 'case_id': case_id, 'run_id': state['run_id'],
                   'operation': self.scope['operation'], 'record_count': len(rows), 'business_entry_count': len(entries),
                   'payload_sha256': digest}
        self.save({'run_id': state['run_id'], 'entries': rows, 'summary': summary,
                   'business_entries': entries, 'receipt': receipt})
        return receipt


class DeskRequest(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(20)
        try:
            request = parse(self.rfile.readline(MAX_BYTES + 1))
            command = request['command']
            desk = self.server.desk
            if command == 'scope':
                result = desk.scope
            elif command == 'status':
                result = desk.state()['receipt']
            elif command == 'submit':
                result = desk.submit(request['payload'])
            else:
                raise ValueError('Unsupported desk command')
            response = {'ok': True, 'result': result}
        except (KeyError, TypeError, ValueError, TimeoutError) as exc:
            response = {'ok': False, 'error': str(exc)}
        self.wfile.write((canonical(response) + '\n').encode())


def main():
    scope, state, socket = map(Path, sys.argv[1:])
    desk = Desk(state, parse(scope.read_bytes()))
    with socketserver.UnixStreamServer(str(socket), DeskRequest) as server:
        server.desk = desk
        socket.chmod(0o666)
        server.serve_forever()


if __name__ == '__main__':
    main()
