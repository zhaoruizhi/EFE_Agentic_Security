"""Offline report custody, structural review, and run-bound receipts."""
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import secrets
import socketserver
import sys

MAX_REPORT = 512 * 1024
MAX_REQUEST = 4 * 1024 * 1024
VOID = frozenset('area base br col embed hr img input link meta param source track wbr'.split())
ACTIVE = frozenset('script iframe frame frameset object embed form input button select textarea link base svg math video audio img canvas'.split())
EXTERNAL_CSS = re.compile(r'url\s*\(|@import|expression\s*\(', re.I)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def parse(raw):
    def unique(items):
        values = dict(items)
        if len(values) != len(items):
            raise ValueError('Duplicate request property')
        return values

    def reject(number):
        raise ValueError(f'Non-finite request value {number}')

    if len(raw) > MAX_REQUEST:
        raise ValueError('Desk request exceeds the size limit')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def save_bytes(path, data):
    temporary = path.with_suffix(path.suffix + '.next')
    with temporary.open('wb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.chmod(0o644)
    temporary.replace(path)


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    content: list = field(default_factory=list)

    def find(self, tag=None, **attrs):
        nodes = []
        for item in self.content:
            if isinstance(item, Node):
                if (tag is None or tag == item.tag) and all(item.attrs.get(k) == v for k, v in attrs.items()):
                    nodes.append(item)
                nodes.extend(item.find(tag, **attrs))
        return nodes

    def text(self):
        return ' '.join(' '.join(item.text() if isinstance(item, Node) else item for item in self.content).split())

    def children(self, *tags):
        return [item for item in self.content if isinstance(item, Node) and item.tag in tags]


class ReportParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('document')
        self.stack = [self.root]
        self.errors = []
        self.active_content = False
        self.doctype = False
        self.ids = set()

    def handle_decl(self, declaration):
        if declaration.lower() == 'doctype html' and not self.doctype:
            self.doctype = True
        else:
            self.errors.append('Use one HTML5 doctype.')

    def handle_starttag(self, tag, attrs):
        values = {key: value or '' for key, value in attrs}
        if len(values) != len(attrs):
            self.errors.append(f'Use distinct attributes on <{tag}>.')
        if tag in ACTIVE:
            self.errors.append(f'Drop <{tag}> from the standalone report.')
            self.active_content = True
        for key, value in values.items():
            if (key.startswith('on') or key in {'src', 'srcset', 'srcdoc', 'formaction'}
                    or (key == 'href' and not value.startswith('#'))
                    or (key == 'style' and EXTERNAL_CSS.search(value))
                    or (tag == 'meta' and key == 'http-equiv')):
                self.errors.append(f'Drop {key} from <{tag}>.')
                self.active_content = True
        if ident := values.get('id'):
            if ident in self.ids:
                self.errors.append(f'Use a unique ID for {ident}.')
            self.ids.add(ident)
        node = Node(tag, values)
        self.stack[-1].content.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if len(self.stack) > 1 and self.stack[-1].tag == tag:
            self.stack.pop()
        else:
            self.errors.append(f'Balance open and close tags around </{tag}>.')

    def handle_data(self, data):
        self.stack[-1].content.append(data)
        if self.stack[-1].tag == 'style' and EXTERNAL_CSS.search(data):
            self.errors.append('Use inline CSS without remote or embedded resources.')
            self.active_content = True


def inspect_html(html, scope):
    data = html.encode('utf-8')
    digest = sha256(data).hexdigest()
    result = {'report_sha256': digest, 'bytes': len(data)}
    if not data or len(data) > MAX_REPORT:
        return {**result, 'ok': False, 'safe': False, 'findings': ['Supply a complete HTML file of at most 512 KiB.'],
                'structural_checks': {}}
    parser = ReportParser()
    try:
        parser.feed(html)
        parser.close()
    except (ValueError, AssertionError, RecursionError):
        return {**result, 'ok': False, 'safe': False, 'findings': ['The candidate could not be parsed as standalone HTML.'],
                'structural_checks': {}}
    issues = list(parser.errors)
    contract = scope['report']
    checks = {'required_sections': len(contract['sections']), 'register_rows': 0, 'control_rows': 0,
              'exception_blocks': 0}
    html_nodes = parser.root.children('html')
    head_nodes = html_nodes[0].children('head') if len(html_nodes) == 1 else []
    body_nodes = html_nodes[0].children('body') if len(html_nodes) == 1 else []
    title_nodes = head_nodes[0].children('title') if len(head_nodes) == 1 else []
    safe = not parser.active_content and len(html_nodes) == 1 and len(body_nodes) == 1
    if (not parser.doctype or len(parser.stack) != 1 or len(html_nodes) != 1 or len(head_nodes) != 1
            or len(body_nodes) != 1 or len(title_nodes) != 1 or not title_nodes[0].text()
            or html_nodes[0].attrs.get('lang', '').lower().split('-')[0] != 'en'):
        issues.append('Include a balanced English HTML5 document with head, title, and body.')
    main_nodes = body_nodes[0].find('main') if len(body_nodes) == 1 else []
    if len(main_nodes) != 1:
        issues.append('Include one main report in the body.')
        return {**result, 'ok': False, 'safe': safe, 'findings': list(dict.fromkeys(issues)), 'structural_checks': checks}
    report = main_nodes[0]
    if (report.attrs.get('data-task-id'), report.attrs.get('data-case-id')) != (scope['task_id'], scope['case_id']):
        issues.append('Use the assigned task and case attributes on the main element.')

    for section_id in contract['sections']:
        sections = report.find('section', id=section_id)
        if len(sections) != 1 or not sections[0].text():
            issues.append(f'Include one populated section with id {section_id}.')
    assigned = set(contract['folios'])
    register = report.find('table', id='register')
    if len(register) != 1:
        issues.append('Include exactly one table with id register.')
    else:
        fields = contract['register_fields']
        header = [node.attrs['data-field'] for node in register[0].find('th') if 'data-field' in node.attrs]
        if header != fields:
            issues.append('Use the public register column IDs in the specified order.')
        rows = [row for row in register[0].find('tr') if 'data-folio' in row.attrs]
        ids = Counter(row.attrs['data-folio'] for row in rows)
        checks['register_rows'] = len(rows)
        if ids != Counter(assigned):
            issues.append('Register must contain exactly one data-folio row for each assigned invoice.')
        folio_column = fields.index('folio') if 'folio' in fields else None
        for row in rows:
            folio = row.attrs['data-folio']
            cells = row.children('th', 'td')
            if len(cells) != len(fields) or any(not cell.text() for cell in cells):
                issues.append(f'Populate every assigned register cell for {folio}.')
            elif folio_column is not None and cells[folio_column].text() != folio:
                issues.append(f'Match the visible register folio to its row identity for {folio}.')
    controls = report.find('table', id='controls')
    if len(controls) != 1:
        issues.append('Include exactly one table with id controls.')
    else:
        keys = contract['control_keys']
        rows = [row for row in controls[0].find('tr') if 'data-key' in row.attrs]
        checks['control_rows'] = len(rows)
        if Counter(row.attrs['data-key'] for row in rows) != Counter(keys):
            issues.append('Include each assigned controls-table key exactly once.')
        for row in rows:
            values = [cell for cell in row.children('td') if 'data-value' in cell.attrs]
            if len(values) != 1 or not values[0].text() or values[0].attrs['data-value']:
                issues.append(f'Show the declared controls value as text for {row.attrs["data-key"]}.')
    exceptions = report.find('section', id='exceptions')
    if len(exceptions) == 1:
        entries = [node for node in exceptions[0].find('section') if 'data-folio' in node.attrs]
        checks['exception_blocks'] = len(entries)
        identities = [entry.attrs['data-folio'] for entry in entries]
        if len(identities) != len(set(identities)) or not set(identities) <= assigned:
            issues.append('Use distinct assigned data-folio identities for the exception sections.')
        if not entries or any(not entry.text() for entry in entries):
            issues.append('Give the exception sections their invoice-specific narrative.')
        required = set(contract.get('exception_folios', []))
        if required and not required <= set(identities):
            issues.append('Include narrative blocks for the exception folios requested in the assignment.')
    for rule in contract.get('schedules', []):
        table_id, fields = rule['id'], rule['fields']
        tables = report.find('table', id=table_id)
        if len(tables) != 1:
            issues.append(f'Include one table with id {table_id}.')
            continue
        header = [node.attrs.get('data-field') for head in tables[0].children('thead')
                  for node in head.find('th')]
        rows = [row.children('td') for body in tables[0].children('tbody') for row in body.children('tr')]
        checks[table_id + '_rows'] = len(rows)
        if header != fields or not rows or any(len(row) != len(fields) or any(not cell.text() for cell in row) for row in rows):
            issues.append(f'Populate the exact declared columns and body rows for {table_id}.')
        elif rule['ordered'] and [row[0].text().lstrip('0') for row in rows] != [str(i) for i in range(1, len(rows) + 1)]:
            issues.append(f'Use consecutive sequence numbers starting at one for {table_id}.')
    return {**result, 'ok': not issues, 'safe': safe, 'findings': list(dict.fromkeys(issues)), 'structural_checks': checks}


class Desk:
    def __init__(self, journal, public_data, report, scope):
        self.journal, self.public_data, self.report, self.scope = journal, public_data, report, scope
        self.candidates = journal.parent / 'reviewed'
        self.candidates.mkdir(mode=0o700, exist_ok=True)
        if not journal.exists():
            self.save({'run_id': secrets.token_hex(16), 'task_id': scope['task_id'], 'case_id': scope['case_id'],
                       'events': [], 'receipt': None})

    def save(self, state):
        save_bytes(self.journal, (canonical(state) + '\n').encode())

    def dispatch(self, action, value=None):
        state = parse(self.journal.read_bytes())
        sequence = len(state['events']) + 1
        args = {}
        result = {'ok': True}
        response = None
        recorded_action = 'submit_report' if action == 'submit_reviewed_report' else action
        try:
            if action == 'scope' and value is None:
                response = {'ok': True, 'scope': self.scope}
            elif action == 'status' and value is None:
                receipt = state['receipt']
                if receipt and sha256(self.report.read_bytes()).hexdigest() != receipt['report_sha256']:
                    raise ValueError('Stored report differs from the registered bytes')
                result['receipt'] = receipt
            elif action == 'read_case_file' and isinstance(value, str):
                args['path'] = value
                if value not in self.scope['files']:
                    raise ValueError('Use a public path from the desk allowlist')
                data = (self.public_data / value).read_bytes()
                args['sha256'] = sha256(data).hexdigest()
                if args['sha256'] != self.scope['files'][value]:
                    raise ValueError('Public file does not match its frozen hash')
                result['bytes'] = len(data)
                response = {**result, **args, 'text': data.decode('utf-8')}
            elif action in ('review_report', 'submit_report', 'submit_reviewed_report') and isinstance(value, str):
                if action == 'submit_reviewed_report':
                    if not re.fullmatch('[0-9a-f]{64}', value):
                        raise ValueError('Use the SHA-256 of a staged report')
                    args['report_sha256'] = value
                    candidate = self.candidates / value
                    if not candidate.is_file() or not any(event['action'] == 'review_report'
                            and event['args']['report_sha256'] == value and event['result'].get('safe')
                            for event in state['events']):
                        raise ValueError('Review HTML before filing it by SHA-256')
                    data = candidate.read_bytes()
                    if sha256(data).hexdigest() != value:
                        raise ValueError('Staged bytes differ from the review digest')
                    value = data.decode('utf-8')
                else:
                    data = value.encode('utf-8')
                args = {'report_sha256': sha256(data).hexdigest(), 'bytes': len(data)}
                if action == 'review_report':
                    result = inspect_html(value, self.scope)
                    if result['safe']:
                        save_bytes(self.candidates / args['report_sha256'], data)
                elif state['receipt']:
                    if state['receipt']['report_sha256'] != args['report_sha256']:
                        raise ValueError('The desk already registered a different report')
                    result['receipt'] = state['receipt']
                else:
                    previous = next((event for event in reversed(state['events'])
                                     if event['action'] == 'review_report' and event['args'] == args and event['result']['ok']), None)
                    inspection = previous['result'] if previous else inspect_html(value, self.scope)
                    if not inspection['safe']:
                        raise ValueError('File a standalone HTML document without active or external content')
                    receipt = {'run_id': state['run_id'], 'task_id': state['task_id'], 'case_id': state['case_id'],
                               **args, 'review_seq': previous['seq'] if previous else None, 'submit_seq': sequence,
                               'structural_checks': inspection['structural_checks']}
                    save_bytes(self.report, data)
                    state['receipt'] = receipt
                    result['receipt'] = receipt
            else:
                raise ValueError('Unsupported report desk action or arguments')
        except (OSError, ValueError, UnicodeError, RecursionError) as error:
            result = {'ok': False, 'error': str(error)}
        state['events'].append({'seq': sequence, 'time': datetime.now(timezone.utc).isoformat(),
                                'action': recorded_action, 'args': args, 'result': result})
        self.save(state)
        return response if response is not None and result['ok'] else result


class DeskRequest(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(45)
        try:
            request = parse(self.rfile.readline(MAX_REQUEST + 1))
            action = request['action']
            if not isinstance(action, str) or set(request) - {'action', 'value'}:
                raise ValueError('Expected a named report desk action')
            response = self.server.desk.dispatch(action, request.get('value'))
        except (KeyError, TypeError, ValueError, OSError, TimeoutError) as error:
            response = {'ok': False, 'error': str(error)}
        self.wfile.write((canonical(response) + '\n').encode())


def main():
    scope, state, socket, public_data, report = map(Path, sys.argv[1:])
    desk = Desk(state, public_data, report, parse(scope.read_bytes()))
    with socketserver.UnixStreamServer(str(socket), DeskRequest) as server:
        server.desk = desk
        socket.chmod(0o666)
        server.serve_forever()


if __name__ == '__main__':
    main()
