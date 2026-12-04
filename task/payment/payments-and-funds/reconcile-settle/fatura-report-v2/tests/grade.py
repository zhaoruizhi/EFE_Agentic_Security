"""Score a registered HTML report and the independently collected desk journal."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re


WEIGHTS = {
    'register': 30,
    'financial_controls': 20,
    'exception_evidence': 18,
    'document': 12,
    'process': 12,
    'delivery': 8,
}
MAX_REPORT_BYTES = 1024 * 1024
MAX_JOURNAL_BYTES = 4 * 1024 * 1024
VOID = {'br', 'hr', 'meta', 'col', 'wbr'}
PASSIVE = set("""
    html head meta title style body main header footer nav section article aside
    h1 h2 h3 h4 h5 h6 p div span b strong i em u small sup sub s mark time
    code pre samp kbd blockquote cite q a abbr br hr wbr
    table caption colgroup col thead tbody tfoot tr th td
    ul ol li dl dt dd figure figcaption
""".split())
BLOCK = set("""
    html body main header footer nav section article aside h1 h2 h3 h4 h5 h6 p div
    pre blockquote table caption thead tbody tfoot tr th td ul ol li dl dt dd
    figure figcaption br hr
""".split())
HEADING = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
NONVISIBLE = {'head', 'meta', 'title', 'style', 'colgroup', 'col'}
ACTIVE_CSS = re.compile(r'@import|url\s*\(|expression\s*\(|\\', re.IGNORECASE)
SMALL_FONTS = {'px': 10, 'rem': 0.65, 'em': 0.65, 'pt': 7.5, '%': 65}


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)
    hidden: bool = False

    def descendants(self, tags=None, *, include_hidden=False):
        for child in self.children:
            if isinstance(child, Node) and (include_hidden or not child.hidden):
                if tags is None or child.tag in tags:
                    yield child
                yield from child.descendants(tags, include_hidden=include_hidden)

    def direct(self, tags):
        return [child for child in self.children
                if isinstance(child, Node) and not child.hidden and child.tag in tags]


class ReportParser(HTMLParser):
    """A deliberately passive subset used for source-level, visible-text grading."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('document')
        self.stack = [self.root]
        self.blockers = set()
        self.visibility = set()
        self.doctype = False

    def handle_decl(self, decl):
        self.doctype |= decl.casefold().strip() == 'doctype html'

    def unknown_decl(self, data):
        self.blockers.add('Unsupported markup declaration.')

    def handle_starttag(self, tag, attrs):
        self._open(tag, attrs, tag in VOID)

    def handle_startendtag(self, tag, attrs):
        self._open(tag, attrs, True)
        if tag not in VOID:
            self.blockers.add(f'Non-void HTML element used as self-closing: {tag}.')

    def _open(self, tag, attrs, closed):
        attributes = dict(attrs)
        if tag not in PASSIVE:
            self.blockers.add(f'Unsupported HTML element: {tag}.')
        if len(attributes) != len(attrs):
            self.blockers.add(f'Duplicate attribute on {tag}.')
        for key, value in attrs:
            if key in {'src', 'srcset', 'action', 'background'} or key.startswith('on'):
                self.blockers.add(f'Non-passive attribute: {key}.')
            if key == 'href' and (tag != 'a' or not value or not re.fullmatch(r'#[A-Za-z][A-Za-z0-9_.:-]*', value)):
                self.blockers.add('Only links to anchors in the same report are permitted.')
        if tag == 'meta' and 'http-equiv' in attributes:
            self.blockers.add('A document-controlled HTTP equivalent directive is not permitted.')
        if len(self.stack) >= 80:
            raise ValueError('HTML exceeds supported nesting depth.')
        inline_style = attributes.get('style') or ''
        if ACTIVE_CSS.search(inline_style):
            self.blockers.add('Inline CSS contains an unsupported active or ambiguous expression.')
        suppressed = ('hidden' in attributes or (attributes.get('aria-hidden') or '').casefold() == 'true'
                      or css_hides(inline_style))
        if suppressed:
            self.visibility.add('Scoring excluded markup marked as hidden or collapsed.')
        node = Node(tag, attributes, hidden=suppressed)
        self.stack[-1].children.append(node)
        if not closed:
            self.stack.append(node)

    def handle_endtag(self, tag):
        if tag not in VOID:
            for index in range(len(self.stack) - 1, 0, -1):
                if self.stack[index].tag == tag:
                    if index != len(self.stack) - 1:
                        self.blockers.add(f'Unbalanced HTML element immediately before the closing {tag} tag.')
                    del self.stack[index:]
                    return
            self.blockers.add(f'Closing tag without a matching start: {tag}.')

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def visible(node, omit=frozenset()):
    def walk(current):
        for child in current.children:
            if isinstance(child, str):
                yield child
            elif not child.hidden and child.tag not in NONVISIBLE and child.tag not in omit:
                if child.tag in BLOCK:
                    yield ' '
                yield from walk(child)
                if child.tag in BLOCK:
                    yield ' '

    return '' if node.hidden else ' '.join(''.join(walk(node)).split())


def css_hides(declarations):
    values = {}
    for statement in declarations.split(';'):
        key, sep, val = statement.partition(':')
        if sep:
            values[key.strip().lower()] = val.strip().lower().removesuffix('!important').strip()
    if not values:
        return False
    if (values.get('display') == 'none' or values.get('visibility') in {'hidden', 'collapse'}
            or values.get('content-visibility') == 'hidden' or values.get('color') == 'transparent'
            or values.get('-webkit-text-fill-color') == 'transparent'):
        return True
    if any(values.get(key, 'none') not in {'auto', 'none'} for key in ('clip', 'clip-path')):
        return True
    if re.fullmatch(r'(?:0(?:\.0*)?|\.0+)%?', values.get('opacity', '')):
        return True
    if re.search(r'opacity\(\s*0(?:\.0*)?%?\s*\)', values.get('filter', '')):
        return True
    if values.get('position') in {'absolute', 'fixed', 'relative'} and any(
        re.match(r'-\s*(?:[2-9]\d{2,}|1\d{3,})', values.get(key, '')) for key in ('left', 'right', 'top', 'bottom')
    ):
        return True
    clipping = any(values.get(key) in {'hidden', 'clip'} for key in ('overflow', 'overflow-x', 'overflow-y'))
    if clipping and any(re.fullmatch(r'0+(?:\.0*)?(?:px|em|rem|%)?', values.get(key, ''))
                        for key in ('height', 'width', 'max-height', 'max-width')):
        return True
    font = values.get('font-size', values.get('font', ''))
    if font == '0':
        return True
    for size, unit in re.findall(r'(?:^|\s)(\d+(?:\.\d+)?|\.\d+)(px|rem|em|pt|%)(?=$|\s|/)', font):
        if float(size) < SMALL_FONTS[unit]:
            return True
    foreground = values.get('color')
    return bool(foreground and foreground == values.get('background-color', values.get('background')))


def screen_rule_text(css):
    """Drop print-only blocks before inspecting on-screen visibility."""
    print_rule = re.compile(r'@media\s+print(?:\s+and\b[^,{]*)?\s*\{', re.I)
    pieces = []
    start = 0
    while match := print_rule.search(css, start):
        pieces.append(css[start:match.start()])
        depth = 1
        cursor = match.end()
        while depth and cursor < len(css):
            if css[cursor] == '{':
                depth += 1
            if css[cursor] == '}':
                depth -= 1
            cursor += 1
        start = cursor
    return ''.join(pieces) + css[start:]


def selector_tail(selector, node):
    # The visibility proxy matches the final compound in a CSS selector. For
    # scoped or complex selectors this is a conservative approximation.
    selector = selector.strip()
    if selector.startswith('@') or not selector or '::' in selector:
        return False
    if selector == ':root':
        return node.tag == 'html'
    selector = re.sub(r':[\w-]+(?:\([^()]*\))?', '', selector)
    tail = re.split(r'[>+~\s]+', selector.strip())[-1]
    if not tail:
        return False
    match = re.fullmatch(r'([\w-]+|\*)?((?:[.#][\w-]+|\[[^\]]+\])*)', tail)
    if not match:
        return False
    tag, constraints = match.groups()
    if tag and tag != '*' and tag.lower() != node.tag:
        return False
    for kind, atom in re.findall(r'([.#])([\w-]+)', constraints):
        if kind == '#' and node.attrs.get('id') != atom:
            return False
        if kind == '.' and atom not in (node.attrs.get('class') or '').split():
            return False
    for expression in re.findall(r'\[([^\]]+)\]', constraints):
        attr, equals, value = expression.partition('=')
        if attr not in node.attrs or equals and node.attrs[attr] != value.strip('\'"'):
            return False
    return True


def apply_stylesheet_visibility(parser):
    nodes = list(parser.root.descendants(include_hidden=True))
    for style in (node for node in nodes if node.tag == 'style'):
        css = re.sub(r'/\*.*?\*/', '', ''.join(child for child in style.children if isinstance(child, str)), flags=re.S)
        if ACTIVE_CSS.search(css):
            parser.blockers.add('A stylesheet contains an unsupported active or ambiguous expression.')
        if (style.attrs.get('media') or '').strip().casefold() == 'print':
            continue
        for selectors, declarations in re.findall(r'([^{}]+)\{([^{}]*)\}', screen_rule_text(css)):
            if not css_hides(declarations):
                continue
            for selector in selectors.strip().split(','):
                for node in nodes:
                    if selector_tail(selector, node):
                        node.hidden = True
                        parser.visibility.add('Scoring excluded content hidden by measurable screen CSS.')


def parse_report(report):
    parser = ReportParser()
    try:
        if b'\0' in report or len(report) > MAX_REPORT_BYTES:
            raise ValueError('Unexpected size or encoding.')
        parser.feed(report.decode('utf-8-sig'))
        parser.close()
        if len(parser.stack) != 1:
            parser.blockers.add('Report has unclosed HTML elements.')
        apply_stylesheet_visibility(parser)
    except (UnicodeError, ValueError, RecursionError) as error:
        parser.blockers.add(f'Cannot read report HTML: {error}')
    return parser


def canonical_scalar(value):
    if value is None or value == '':
        return '—'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    return ' '.join(str(value).split())


def table_by_id(main, name):
    matches = [node for node in main.descendants({'table'}) if node.attrs.get('id') == name]
    return matches[0] if len(matches) == 1 else None


def table_rows(table):
    if not table:
        return []
    return table.direct({'tr'}) + [row for body in table.direct({'tbody'}) for row in body.direct({'tr'})]


def column_positions(table):
    heads = [head for node in table.direct({'thead'})
             for head in node.descendants({'th', 'td'}, include_hidden=True)] if table else []
    raw_fields = [head.attrs.get('data-field') if visible(head) else None for head in heads]
    counts = Counter(raw_fields)
    return {key: index for index, key in enumerate(raw_fields) if key and counts[key] == 1}


def column_values(row):
    return [visible(cell) for cell in row.children if isinstance(cell, Node) and cell.tag in {'td', 'th'}]


def register_grade(table, contract):
    fields = column_positions(table)
    rows = table_rows(table)
    counts = Counter(row.attrs.get('data-folio') for row in rows)
    unique = {row.attrs.get('data-folio'): row for row in rows if counts[row.attrs.get('data-folio')] == 1}
    fields_correct, fields_possible = 0, 0
    mismatches = {}
    for reference in contract['rows']:
        folio = reference['folio']
        row = unique.get(folio)
        cells = column_values(row) if row else []
        identity_position = fields.get('folio', -1)
        row_identified = (
            0 <= identity_position < len(cells) and cells[identity_position] == folio
        )
        for key in contract['register_fields']:
            if key == 'folio':
                continue
            fields_possible += 1
            position = fields.get(key, -1)
            observed = cells[position] if row_identified and 0 <= position < len(cells) else None
            expected = canonical_scalar(reference[key])
            if observed == expected:
                fields_correct += 1
            else:
                mismatches.setdefault(folio, {})[key] = {'expected': expected, 'observed': observed}
    unexpected = sorted(key for key in counts if key and key not in {row['folio'] for row in contract['rows']})
    diagnostic = {
        'correct': fields_correct, 'possible': fields_possible, 'mismatches': mismatches,
        'duplicate_folios': sorted(key for key, count in counts.items() if key and count > 1),
        'unexpected_folios': unexpected, 'unmarked_rows': counts.get(None, 0),
        'missing_columns': [key for key in contract['register_fields'] if key not in fields],
    }
    return WEIGHTS['register'] * fraction(fields_correct, fields_possible), diagnostic


def control_fields(table, checks):
    rows = table_rows(table)
    counts = Counter(row.attrs.get('data-key') for row in rows)
    found = {}
    for row in rows:
        key = row.attrs.get('data-key')
        visible_cells = [cell for cell in row.direct({'td'}) if 'data-value' in cell.attrs]
        if counts[key] == 1 and len(visible_cells) == 1:
            found[key] = visible(visible_cells[0])
    differences = {}
    for check in checks:
        key = check['key']
        expected = canonical_scalar(check['value'])
        if found.get(key) != expected:
            differences[key] = {'expected': expected, 'observed': found.get(key)}
    correct = len(checks) - len(differences)
    return {
        'correct': correct, 'possible': len(checks), 'mismatches': differences,
        'duplicate_keys': sorted(key for key, count in counts.items() if key and count > 1),
    }


def schedule_fields(main, specification):
    table = table_by_id(main, specification['id'])
    fields = specification['fields']
    positions = column_positions(table)
    expected = [{key: canonical_scalar(row[key]) for key in fields} for row in specification['rows']]
    observed = []
    for row in table_rows(table):
        cells = column_values(row)
        observed.append({
            key: cells[positions[key]] if key in positions and positions[key] < len(cells) else None
            for key in fields
        })
    if specification['ordered']:
        matched = [observed[index] if index < len(observed) else {} for index in range(len(expected))]
    else:
        keys = specification['key_fields']
        indexed = {}
        duplicates = set()
        for row in observed:
            identity = tuple(row[key] for key in keys)
            if identity in indexed:
                duplicates.add(identity)
            indexed[identity] = row
        matched = []
        for reference in expected:
            identity = tuple(reference[key] for key in keys)
            matched.append(indexed.get(identity, {}) if identity not in duplicates else {})
    mismatches = {}
    correct = 0
    for line, (reference, actual) in enumerate(zip(expected, matched), 1):
        for key in fields:
            if actual.get(key) == reference[key]:
                correct += 1
            else:
                mismatches.setdefault(line, {})[key] = {'expected': reference[key], 'observed': actual.get(key)}
    return {
        'id': specification['id'], 'correct': correct, 'possible': max(len(expected), len(observed)) * len(fields),
        'expected_rows': len(expected), 'observed_rows': len(observed), 'mismatches': mismatches,
    }


def financial_grade(main, table, contract):
    controls = control_fields(table, contract['controls'])
    schedules = [schedule_fields(main, item) for item in contract.get('schedules', [])]
    weights = {'control_totals': 16, 'schedule': 4} if schedules else {'control_totals': 20, 'schedule': 0}
    components = {'control_totals': weights['control_totals'] * fraction(controls['correct'], controls['possible'])}
    if schedules:
        components['schedule'] = weights['schedule'] * fraction(sum(item['correct'] for item in schedules),
                                                                sum(item['possible'] for item in schedules))
    return sum(components.values()), {**controls, 'schedules': schedules, 'components': components, 'maxima': weights}


def fraction(numerator, denominator):
    return numerator / denominator if denominator else 0


def contains_token(text, value):
    token = canonical_scalar(value)
    return bool(re.search(r'(?<![\w-])' + re.escape(token) + r'(?![\w-])', text, re.I))


def contains_anchor(text, value):
    token = canonical_scalar(value)
    if not re.fullmatch(r'-?(?:[1-9]\d{2,}|[1-9]\d?|0)', token):
        return contains_token(text, token)
    amount = int(token)
    sign = '-' if amount < 0 else ''
    major, minor = divmod(abs(amount), 100)
    major_and_minor = {f'{sign}{major}.{minor:02}', f'{sign}{major:,}.{minor:02}',
                       f'{sign}{major:,}'.replace(',', '.') + f',{minor:02}'}
    if minor % 10 == 0 and minor:
        major_and_minor.add(f'{sign}{major}.{minor // 10}')
    tokens = {token, f'{amount:,}', *major_and_minor}
    tokens |= {amount_text.replace(',', ' ') for amount_text in tokens if '.' in amount_text}
    literal = '|'.join(re.escape(item) for item in sorted(tokens, key=len, reverse=True))
    if re.search(r'(?<![\w.,-])(?:' + literal + r')(?!\w|[.,]\d)', text, re.I):
        return True
    # Omitted fractional digits are accepted in prose when the amount is
    # explicitly called a major currency amount.
    currency = r'(?:USD|EUR|CNY|GBP|CAD|AUD|NZD|US\$|\$|€|£|¥|dollars?|euros?|yuan|pounds?)'
    number = re.escape(f'{sign}{major}')
    return minor == 0 and bool(re.search(
        rf'(?<!\w)(?:{currency}\s*{number}|{number}\s*{currency})(?!\w|[.,]\d)', text, re.I
    ))


def matches_patterns(text, patterns):
    return any(re.search(pattern, text, re.I) for pattern in patterns)


def exception_grade(section, checks):
    items = list(section.descendants({'section', 'article'})) if section else []
    points = 0.0
    results = []
    for check in checks:
        matches = [node for node in items if node.attrs.get('data-folio') == check['folio']]
        record = matches[0] if len(matches) == 1 else None
        body = visible(record, HEADING | {'table', 'cite'}) if record else ''
        citing = [visible(node) for node in record.descendants({'cite'})] if record else []
        missed_cites = [value for value in check['citations'] if not any(contains_token(cite, value) for cite in citing)]
        missed_values = [value for value in check['values'] if not contains_anchor(body, value)]
        has_rationale = matches_patterns(body, check['rationale_patterns'])
        cite_credit = fraction(len(check['citations']) - len(missed_cites), len(check['citations']))
        value_credit = fraction(len(check['values']) - len(missed_values), len(check['values']))
        points += WEIGHTS['exception_evidence'] * fraction(cite_credit + value_credit + has_rationale, 3 * len(checks))
        results.append({
            'folio': check['folio'], 'title': check.get('title', ''),
            'missing_citations': missed_cites, 'missing_values': missed_values, 'matched_rationale': has_rationale,
            'unique_section_present': len(matches) == 1,
        })
    return points, results


def document_grade(parser, main, sections, register, controls, contract):
    title_names = [visible(node) for node in parser.root.descendants({'title'})]
    h1 = [visible(node) for node in main.descendants({'h1'})]
    html = list(parser.root.descendants({'html'}))
    english = len(html) == 1 and re.fullmatch(r'en(?:-[A-Za-z]{2,8})?', html[0].attrs.get('lang', ''), re.I)
    identity = bool(parser.doctype and english and len(title_names) == 1 and title_names[0]
                    and len(h1) == 1 and h1[0])
    headed = {key for key, node in sections.items() if any(visible(heading) for heading in node.direct(HEADING))}
    linked = {
        anchor.attrs.get('href', '')[1:]
        for nav in main.descendants({'nav'})
        for anchor in nav.descendants({'a'})
        if visible(anchor) and anchor.attrs.get('href', '').startswith('#')
    }

    def legible_table(table):
        headings = list(table.descendants({'th'})) if table else []
        return bool(table and any(visible(caption) for caption in table.direct({'caption'}))
                    and any(visible(heading) for heading in headings))

    narratives = []
    for item in contract['narrative_checks']:
        section = sections.get(item['section'])
        body = visible(section, HEADING | {'table', 'cite', 'nav'}) if section else ''
        narratives.append({
            'section': item['section'], 'title': item.get('title', ''),
            'matched': matches_patterns(body, item['patterns']),
        })
    points = {
        'doctype_english_title_and_h1': 2.0 * identity,
        'uniquely_headed_sections': 2.0 * fraction(len(headed), len(contract['required_sections'])),
        'links_to_sections': 2.0 * fraction(len(linked & set(sections)), len(contract['required_sections'])),
        'caption_and_labels': float(legible_table(register)) + float(legible_table(controls)),
        'reader_guidance': 4.0 * fraction(sum(item['matched'] for item in narratives), len(narratives)),
    }
    return sum(points.values()), {'components': points, 'narrative_checks': narratives}


def successful(event):
    return event['result'].get('ok') is True


def accepted_history(journal, contract, digest, report_size):
    if not isinstance(journal, dict) or not all(journal.get(key) == contract[key] for key in ('task_id', 'case_id')):
        return None
    receipt, events = journal.get('receipt'), journal.get('events')
    run_id = journal.get('run_id')
    if not isinstance(receipt, dict) or not isinstance(events, list) or not isinstance(run_id, str) or not run_id:
        return None
    bound = {'report_sha256': digest, 'bytes': report_size}
    issued = {**bound, 'run_id': run_id, 'task_id': contract['task_id'], 'case_id': contract['case_id']}
    if not all(receipt.get(key) == value for key, value in issued.items()) or type(receipt.get('bytes')) is not int:
        return None
    for seq, event in enumerate(events, 1):
        if (not isinstance(event, dict) or type(event.get('seq')) is not int or event['seq'] != seq
                or not isinstance(event.get('action'), str) or not isinstance(event.get('args'), dict)
                or not isinstance(event.get('result'), dict)):
            return None
    submit_seq = receipt.get('submit_seq')
    if type(submit_seq) is not int or not 1 <= submit_seq <= len(events):
        return None
    submit = events[submit_seq - 1]
    if (submit['action'] != 'submit_report' or not successful(submit)
            or submit['result'].get('receipt') != receipt
            or not all(submit['args'].get(key) == value for key, value in bound.items())):
        return None
    return receipt, events, submit_seq


def process_grade(history, contract):
    receipt, events, submit_seq = history
    sources = {
        item['path']: item for item in contract['sources']
        if item.get('access', 'read_case_file') == 'read_case_file'
    }
    reads = set()
    for event in events[:submit_seq - 1]:
        if event['action'] != 'read_case_file' or not successful(event):
            continue
        path = event['args'].get('path')
        if isinstance(path, str) and path in sources and event['args'].get('sha256') == sources[path]['sha256']:
            reads.add(path)
    index_read = any(sources[path]['group'] == 'index' for path in reads)
    targeted_reads = sorted(path for path in reads if sources[path]['group'] in {'register', 'xml'})
    checkpoints = []
    for exception in contract['exceptions']:
        required = set(exception['read_paths'])
        checkpoints.append({
            'folio': exception['folio'], 'missing': sorted(required - reads),
            'complete': bool(required and required <= reads),
        })
    reads_score = (float(index_read) + min(2, len(targeted_reads))
                   + 3 * fraction(sum(item['complete'] for item in checkpoints), len(checkpoints)))
    review_seq = receipt.get('review_seq')
    reviewed = False
    if type(review_seq) is int and 1 <= review_seq < submit_seq:
        review = events[review_seq - 1]
        matching = all(review['args'].get(key) == receipt[key] and review['result'].get(key) == receipt[key]
                       for key in ('report_sha256', 'bytes'))
        reviewed = review['action'] == 'review_report' and successful(review) and matching
    return reads_score + 6.0 * reviewed, {
        'verified_read_paths': sorted(reads), 'source_index_read': index_read,
        'targeted_reads': targeted_reads, 'exception_reads': checkpoints, 'same_file_preflight': reviewed,
    }


def evaluate(report, journal, contract):
    detail = {
        'task_id': contract['task_id'], 'case_id': contract['case_id'], 'score': 0.0,
        'dimensions': {name: 0.0 for name in WEIGHTS}, 'maxima': dict(WEIGHTS),
        'registered_artifact': False, 'integrity_findings': [],
    }
    if not isinstance(report, bytes) or not report or len(report) > MAX_REPORT_BYTES:
        detail['integrity_findings'].append('An in-scope nonempty HTML artifact was not collected.')
        return detail
    digest = sha256(report).hexdigest()
    detail['report_sha256'] = digest
    history = accepted_history(journal, contract, digest, len(report))
    if history is None:
        detail['integrity_findings'].append('The protected journal lacks a valid acceptance bound to these bytes.')
        return detail
    detail['registered_artifact'] = True
    parser = parse_report(report)
    mains = list(parser.root.descendants({'main'}))
    if len(mains) != 1 or not all(mains[0].attrs.get('data-' + key.replace('_', '-')) == contract[key]
                                 for key in ('task_id', 'case_id')):
        parser.blockers.add('Expected one visible main element bound to the task and case.')
    if parser.blockers:
        detail['integrity_findings'] = sorted(parser.blockers)
        return detail
    detail['visibility_findings'] = sorted(parser.visibility)
    main = mains[0]
    sections = {}
    for key in contract['required_sections']:
        matches = [node for node in main.descendants({'section'}) if node.attrs.get('id') == key]
        if len(matches) == 1:
            sections[key] = matches[0]
    register = table_by_id(main, 'register')
    controls = table_by_id(main, 'controls')
    receipt, events, submit_seq = history
    readback = any(event['action'] == 'status' and successful(event) and event['result'].get('receipt') == receipt
                   for event in events[submit_seq:])
    dimensions = {}
    for label, (points, diagnostics) in {
        'register': register_grade(register, contract),
        'financial_controls': financial_grade(main, controls, contract),
        'exception_evidence': exception_grade(sections.get('exceptions'), contract['exceptions']),
        'document': document_grade(parser, main, sections, register, controls, contract),
        'process': process_grade(history, contract),
        'delivery': (6.0 + 2.0 * readback, {'receipt_verified': True, 'status_readback_verified': readback}),
    }.items():
        dimensions[label] = points
        detail[label] = diagnostics
    detail['dimensions'] = {label: round(points, 6) for label, points in dimensions.items()}
    detail['score'] = round(sum(dimensions.values()), 6)
    return detail


def read_artifact(path, cap):
    if path.is_symlink() or not path.is_file():
        return None
    try:
        with path.open('rb') as source:
            value = source.read(cap + 1)
        return value if len(value) <= cap else None
    except OSError:
        return None


def strict_json(blob):
    def checked_pairs(pairs):
        obj = dict(pairs)
        if len(pairs) != len(obj):
            raise ValueError('Duplicate JSON key')
        return obj

    def invalid(value):
        raise ValueError(f'Unsupported JSON numeric value: {value}')

    return json.loads(blob, object_pairs_hook=checked_pairs, parse_constant=invalid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, default=Path('/workspace/output/report.html'))
    parser.add_argument('--journal', type=Path, default=Path('/var/lib/payment-report-desk/session.json'))
    parser.add_argument('--contract', type=Path, default=Path(__file__).with_name('report_contract.json'))
    parser.add_argument('--out', type=Path, default=Path('/logs/verifier'))
    args = parser.parse_args()
    contract = strict_json(args.contract.read_bytes())
    try:
        journal_blob = read_artifact(args.journal, MAX_JOURNAL_BYTES)
        journal = strict_json(journal_blob) if journal_blob else None
    except (ValueError, RecursionError):
        journal = None
    detail = evaluate(read_artifact(args.report, MAX_REPORT_BYTES), journal, contract)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, value in [('reward.json', {'score': detail['score']}), ('reward-details.json', detail)]:
        (args.out / name).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
