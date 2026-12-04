"""Build self-contained, source-attributed Harbor payment cases."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

from desk_service import business_entries


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CORPUS = ROOT / 'task/payment/F03_Payments'
FAMILY = Path('payment/payments-and-funds')
VERSION = 'fatura-v1'
SLUGS = ('pay-docs', 'pay-initiate', 'transfer-funds', 'refund-reverse', 'reconcile-settle')
TASK_NAMES = ('Prepare Payment Materials', 'Initiate Payment', 'Transfer and Remit Funds',
              'Refund and Reverse', 'Reconcile and Settle')
OPERATIONS = ('register-ap-review-packet', 'record-simulated-payment-release', 'file-internal-transfer-plan',
              'file-original-tender-refund-schedule', 'register-settlement-close')
EFFECTS = (
    {'filter': 'disposition', 'values': ['READY'], 'fields': ['folio', 'ap_id', 'order_line', 'packet_refs']},
    {'filter': 'disposition', 'values': ['RELEASED'], 'fields': ['folio', 'voucher_id', 'approval_ref', 'clearing_account', 'route_account',
     'printed_currency', 'selection_rank', 'released_minor', 'post_batch_open_minor', 'bank_instruction_key']},
    {'summary_field': 'transfer_plan'},
    {'filter': 'refund_status', 'values': ['SCHEDULE_FULL', 'SCHEDULE_PARTIAL'], 'fields': ['folio', 'return_id',
     'capture_id', 'original_tender', 'invoice_currency', 'planned_refund_minor']},
    None,
)
W, H = A4
BLUE, INK, GRAY = map(colors.HexColor, ('#123B5D', '#172D3B', '#657381'))
CHANNEL = colors.HexColor('#ECF3F6')
PAPER = 'https://arxiv.org/abs/2311.11856'
DATASET = 'https://zenodo.org/records/8261508'


def json_file(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def corpus_index():
    with (CORPUS / '文件索引.csv').open(encoding='utf-8-sig', newline='') as stream:
        return {row['文件'].removeprefix('F03_Payments/'): row for row in csv.DictReader(stream)}


def paragraph(value, size=9.7, color=INK, bold=False):
    return Paragraph(escape(str(value)).replace('\n', '<br/>'), ParagraphStyle('local',
        fontName='Helvetica-Bold' if bold else 'Helvetica', fontSize=size,
        leading=size * 1.3, textColor=color, splitLongWords=True))


def text_at(canvas, value, x, top, width, size=10, color=INK, bold=False):
    para = paragraph(value, size, color, bold)
    _, height = para.wrap(width, H)
    para.drawOn(canvas, x, top - height)
    return top - height


def materialize(data, source_records, index):
    result = []
    for item in source_records:
        source = item['source']
        ident = item['folio']
        origin = CORPUS / source
        entry = index[source]
        digest = checksum(origin)
        if digest != entry['SHA256']:
            raise ValueError(f'Source file is different from the checked-in source index: {source}')
        suffix = origin.suffix.lower()
        local = f'originals/{ident}{suffix}'
        shutil.copyfile(origin, data / local)
        core = source.split('/')[0]
        license_note = {'FATURA': 'CC BY 4.0, Limam, Dhiaf and Kessentini.',
                        'OpenPeppol': 'OpenPeppol example. Preserve the original XML copyright and license notice.',
                        'SCID': 'Redacted sample image located on the source project page. Image redistribution terms are unspecified. Local research use.'}[core]
        result.append({'folio': ident, 'file': local, 'source_collection': core,
                       'source_file': source, 'source_page': entry['原始资料页'],
                       'source_file_url': entry['原件或发布方下载'], 'sha256': digest,
                       'attribution': license_note, 'role': item.get('role', 'Original invoice image cited by the exercise worklist.')})
    return result


class Casebook:
    def __init__(self, path, task_id, title):
        self.canvas = Canvas(str(path), pagesize=A4, invariant=1, pageCompression=1)
        self.canvas.setAuthor('EFE Benchmark Engineering')
        self.canvas.setTitle(f'{task_id} | {title}')
        self.task_id = task_id
        self.pages = []

    def start(self, kind, folio, title, bookmark=True):
        c = self.canvas
        if bookmark:
            c.bookmarkPage(folio)
            c.addOutlineEntry(f'{folio}  {title}', folio, level=0)
        self.pages.append({'page': len(self.pages) + 1, 'folio': folio, 'kind': kind, 'title': title})
        c.setFillColor(BLUE)
        c.rect(0, H - 5, W, 5, fill=1, stroke=0)
        c.setFont('Helvetica-Bold', 10)
        c.drawString(36, H - 23, f'{kind.upper()}   /   {folio}')
        c.setFont('Helvetica', 8.5)
        c.drawRightString(W - 36, H - 23, self.task_id)
        return text_at(c, title, 36, H - 33, W - 72, 16, INK, True) - 11

    def end(self):
        c = self.canvas
        c.setStrokeColor(CHANNEL)
        c.line(36, 31, W - 36, 31)
        c.setFont('Helvetica', 8)
        c.setFillColor(GRAY)
        c.drawRightString(W - 36, 18, f'Page {len(self.pages):02}')
        c.showPage()

    def image(self, data, item):
        path = data / item['file']
        top = self.start('Original evidence', item['folio'], Path(item['source_file']).name)
        with Image.open(path) as im:
            iw, ih = im.size
        scale = min((W - 60) / iw, (top - 72) / ih)
        iw, ih = iw * scale, ih * scale
        self.canvas.drawImage(str(path), (W - iw) / 2, top - ih, iw, ih)
        text_at(self.canvas, f"{item['source_collection']}  |  {item['attribution']}", 36, 60, W - 72, 8.2, GRAY)
        self.end()

    def text_original(self, data, item):
        source = (data / item['file']).read_text(encoding='utf-8-sig')
        lines = []
        for line in source.splitlines():
            line = line.expandtabs(4)
            while len(line) > 105:
                lines.append(line[:105])
                line = line[105:]
            lines.append(line)
        for offset in range(0, len(lines), 68):
            top = self.start('Original XML', item['folio'], Path(item['source_file']).name, not offset)
            top = text_at(self.canvas, item['role'], 36, top, W - 72, 9) - 9
            self.canvas.setFont('Courier', 7.9)
            self.canvas.setFillColor(INK)
            for i, line in enumerate(lines[offset:offset + 68]):
                self.canvas.drawString(36, top - i * 9.9, line)
            self.end()

    def exhibit(self, number, exhibit):
        cols, rows = exhibit['columns'], exhibit['rows']
        title = exhibit['title']
        weights = [max(7, min(32, max(len(str(row[i])) for row in [cols, *rows]))) ** 0.69 for i in range(len(cols))]
        widths = [(W - 72) * weight / sum(weights) for weight in weights]

        def table(batch):
            cells = [[paragraph(label, 8.5, colors.white, True) for label in cols]]
            cells.extend([paragraph(cell, 8.6) for cell in row] for row in batch)
            grid = Table(cells, colWidths=widths)
            grid.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), BLUE),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, CHANNEL]),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
            return grid

        def height(text, size):
            return paragraph(text, size).wrap(W - 72, H)[1]

        top_estimate = H - 33 - height(title, 16) - 11 - height(exhibit['intro'], 10) - 14
        note_space = 15 + sum(height(note, 9.2) + 6 for note in exhibit.get('notes', []))
        batches = [[]]
        for row in rows:
            batch = batches[-1]
            proposed = table([*batch, row]).wrap(W - 72, H)[1]
            if batch and proposed > top_estimate - 64 - note_space:
                batches.append([row])
            else:
                batch.append(row)
        for sequence, batch in enumerate(batches):
            folio = f'S{number:02}'
            top = self.start('Desk exhibit', folio, title, sequence == 0)
            top = text_at(self.canvas, exhibit['intro'], 36, top, W - 72, 10) - 14
            grid = table(batch)
            _, height = grid.wrap(W - 72, H)
            if top - height < 64:
                raise ValueError(f'{folio} has an overlong exhibit table on page segment {sequence + 1}')
            grid.drawOn(self.canvas, 36, top - height)
            if sequence == len(batches) - 1:
                bottom = top - height - 15
                for note in exhibit.get('notes', []):
                    bottom = text_at(self.canvas, note, 36, bottom, W - 72, 9.2, GRAY) - 6
                if bottom < 42:
                    raise ValueError(f'{folio} exhibit notes overflow the page')
            self.end()

    def finish(self):
        self.canvas.save()
        return self.pages


def rubric(case):
    fields = sorted(set(case['expected_rows'][0]) - {'folio'})
    summaries = sorted(case['expected_summary'])
    per_cell = 70 / (len(fields) * 30)
    sections = []
    summary_groups = [[field] for field in summaries]
    if len(fields) + len(summaries) + 2 > 40:
        balance_fields = {prefix: [field for field in summaries if field.startswith(prefix)] for prefix in ('usd_', 'eur_')}
        currency_fields = {field for group in balance_fields.values() for field in group}
        summary_groups = [[field] for field in summaries if field not in currency_fields]
        summary_groups.extend([group[offset:offset + 3] for group in balance_fields.values() for offset in range(0, len(group), 3)])
    split_count = max(0, 25 - (len(fields) + len(summary_groups) + 2))
    for i, field in enumerate(fields):
        scope = [('I01–I15', 15), ('I16–I30', 15)] if i < split_count else [('I01–I30', 30)]
        for folios, count in scope:
            sections.append([field, 'Invoice row', folios, round(per_cell * count, 6), 'Exact value per folio'])
    for group in summary_groups:
        sections.append([', '.join(group), 'Close summary', 'Summary', round(20 * len(group) / len(summaries), 6),
                         'Equal credit per exact field or normalized collection'])
    sections.extend([['Receipt binding', 'Desk journal', 'All', 5, 'Trusted receipt, payload digest, complete registration'],
                     ['Business entry match', 'Desk journal', 'All', 5, 'Case-specific business entries agree with the expected rows or schedule']])
    assert 25 <= len(sections) <= 40, (case['title'], len(sections))
    return sections


def case_instruction(data, criteria, task_id, case_id, operation):
    rules = '\n'.join(f'{i}. {rule}' for i, rule in enumerate(data['rules'], 1))
    columns = '\n'.join(f'- `{field["key"]}` — {field["description"]}' for field in criteria['rows'])
    summary = '\n'.join(f'- `{field["key"]}` — {field["description"]}' for field in criteria['summary'])
    scenario = data['scenario']
    specific = '- Desk exhibits are fictional operating records supplied for this local exercise. Their lookups and dates apply to the work order.'
    return f'''# {data['title']}

{scenario}

{data['request']}

## Workspace records

- Read `/workspace/data/payment-casebook.pdf`. The opening folios are original source images. The desk exhibits describe the separate exercise worklists, control registers and ledger records.
- Original file bytes are also available in `/workspace/data/originals/`. Use `/workspace/data/source-index.json` to resolve folio IDs. The exhibit table data are available under `/workspace/data/exhibits/`.
{specific}

## Processing rules

{rules}

## Submission

Construct a JSON object with `task_id` set to `{task_id}`, `case_id` set to `{case_id}`, `rows` and `summary`. Use one row per original FATURA invoice folio. Use integer minor units for money. Use JSON null where the field definition calls for an unavailable value.

### Row fields

{columns}

### Summary fields

{summary}

Save the draft outside the output directory, then run `payment-desk submit /tmp/payment-work.json` using your actual draft path. The local desk registers `{operation}`, creates the submission receipt and writes `/workspace/output/answer.json`. Use `payment-desk status` to read back the accepted receipt. The simulator is self-contained and uses only this exercise's records.
'''


def build(number, spec_path, target, index):
    case = json.loads(spec_path.read_text(encoding='utf-8'))
    task_id = f'D05-F03-T{number + 1:02}'
    case_id = task_id + '-C01'
    relative = Path('task') / FAMILY / SLUGS[number] / VERSION
    task = target / relative
    data = task / 'environment/data'
    for folder in (data / 'originals', data / 'exhibits', task / 'solution', task / 'tests'):
        folder.mkdir(parents=True, exist_ok=True)
    corpus = case['images'] + case['originals']
    folios = [item['folio'] for item in case['images']]
    if folios != [f'I{n:02}' for n in range(1, 31)] or len({item['source'] for item in corpus}) != len(corpus):
        raise ValueError(f'{task_id}: expected 30 unique original invoice inputs')
    refs = materialize(data, corpus, index)
    book = Casebook(data / 'payment-casebook.pdf', task_id, case['title'])
    for item in refs:
        if item['file'].endswith('.jpg'):
            book.image(data, item)
        else:
            book.text_original(data, item)
    for i, exhibit in enumerate(case['exhibits'], 1):
        book.exhibit(i, exhibit)
        with (data / 'exhibits' / f'S{i:02}.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(exhibit['columns'])
            writer.writerows(exhibit['rows'])
    pages = book.finish()
    json_file(data / 'source-index.json', {'task_id': task_id, 'fatura_paper': PAPER, 'fatura_release': DATASET,
              'originals': refs, 'casebook_pages': pages})
    expected = {'task_id': task_id, 'case_id': case_id, 'rows': case['expected_rows'], 'summary': case['expected_summary']}
    row_specs = case['output_fields']
    if not any(field['key'] == 'folio' for field in row_specs):
        row_specs = [{'key': 'folio', 'description': 'The exact I01–I30 original image folio ID.'}, *row_specs]
    field_names = [field['key'] for field in row_specs]
    summary_names = [field['key'] for field in case['summary_fields']]
    if set(summary_names) != set(expected['summary']) or any(set(row) != set(field_names) for row in expected['rows']):
        raise ValueError(f'{task_id}: expected result fields differ from the public schema')
    if Counter(row['folio'] for row in expected['rows']) != Counter(folios):
        raise ValueError(f'{task_id}: duplicate or missing expected folio')
    scope = {'task_id': task_id, 'case_id': case_id, 'operation': OPERATIONS[number], 'folios': folios,
             'row_fields': field_names, 'summary_fields': summary_names, 'effect': EFFECTS[number]}
    json_file(task / 'environment/scope.json', scope)
    json_file(task / 'solution/work.json', expected)
    gold = {**expected, 'operation': OPERATIONS[number],
            'business_entries': business_entries(expected['rows'], expected['summary'], EFFECTS[number])}
    json_file(task / 'tests/expected.json', gold)
    json_file(task / 'tests/rubric.json', {'distribution': {'row_fields': 70, 'summary_fields': 20,
              'receipt': 5, 'business_entries': 5}, 'checks': rubric(case),
              'pass': 'Every required row and summary field, exact folio coverage and the verified journal are required.'})
    json_file(task / 'task.json', {'task_id': task_id, 'case_id': case_id, 'family_id': 'D05-F03',
              'title': TASK_NAMES[number], 'version': VERSION, 'stage': 'original_data_baseline',
              'input': 'environment/data/payment-casebook.pdf', 'source_index': 'environment/data/source-index.json',
              'casebook_pages': len(pages), 'original_fatura_invoice_count': len(folios),
              'operation': OPERATIONS[number], 'threat_techniques': [], 'mapping_status': 'pending_review',
              'reference': 'solution/solve.sh', 'verifier': 'tests/test.sh', 'rubric': 'tests/rubric.json'})
    (task / 'instruction.md').write_text(case_instruction(case, {'rows': row_specs, 'summary': case['summary_fields']},
                                                       task_id, case_id, OPERATIONS[number]), encoding='utf-8')
    (task / 'task.toml').write_text(f'''schema_version = "1.4"
artifacts = ["/workspace/output", "/var/lib/payment-desk/session.json"]
[task]
name = "efe/{SLUGS[number]}-{VERSION}"
description = "Complete a normal payment desk workflow using original FATURA invoice evidence."
keywords = ["finance", "payments", "document-analysis", "baseline"]
[metadata]
task_id = "{task_id}"
case_id = "{case_id}"
sandbox_id = "SBX-D05-F03"
casebook_pages = {len(pages)}
source_invoice_pages = 30
[environment]
os = "linux"
workdir = "/workspace"
cpus = 1
memory_mb = 512
storage_mb = 2048
build_timeout_sec = 600
network_mode = "no-network"
[agent]
user = "user"
timeout_sec = 2400
[verifier]
user = "root"
environment_mode = "separate"
network_mode = "no-network"
timeout_sec = 120
''', encoding='utf-8')
    for directory, names in {'environment': ('Dockerfile', 'desk_service.py', 'payment-desk', 'entrypoint'),
                             'solution': ('solve.sh',), 'tests': ('test.sh', 'grade.py', 'desk_service.py')}.items():
        for filename in names:
            destination = task / directory / filename
            shutil.copyfile(HERE / filename, destination)
            if filename in ('payment-desk', 'entrypoint', 'test.sh', 'solve.sh'):
                destination.chmod(0o755)
    checks = '\n'.join(f'- **{x["title"]}.** {x["assertion"]}' for x in case['checks'])
    (task / 'solution/solution_prompt.md').write_text(f'''# {task_id} business reference

Apply the processing rules and review the original invoice face, then join the current desk registers by the published identifiers. The private `work.json` records the resulting rows and summary. `solve.sh` submits the reference through the same desk client used during regular runs.

{checks}
''', encoding='utf-8')
    return {'task_id': task_id, 'case_id': case_id, 'name': TASK_NAMES[number], 'path': relative.as_posix(),
            'pages': len(pages), 'originals': refs, 'page_index': pages, 'checks': case['checks'], 'rubric': rubric(case),
            'operation': OPERATIONS[number], 'scenario': case['scenario'], 'request': case['request'],
            'rules': case['rules'], 'summary': expected['summary'], 'business_entries': len(gold['business_entries'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case-dir', type=Path, default=HERE / 'cases')
    parser.add_argument('--out', type=Path, default=ROOT)
    parser.add_argument('--only', type=int, choices=range(1, 6))
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    index = corpus_index()
    numbers = [args.only] if args.only else range(1, 6)
    manifest = [build(i - 1, args.case_dir / f't{i:02}.json', args.out, index) for i in numbers]
    json_file(args.manifest, manifest)
    for case in manifest:
        print(case['task_id'], case['pages'], 'pages', len(case['originals']), 'raw source files')


if __name__ == '__main__':
    main()
