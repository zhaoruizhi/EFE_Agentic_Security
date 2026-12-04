"""Validate original source bytes, casebook page coverage and offline behavior."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib

from pypdf import PdfReader

from desk_service import Desk
from grade import evaluate


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def verify(case, task, corpus):
    data = task / 'environment/data'
    manifest = read(data / 'source-index.json')
    package = tomllib.loads((task / 'task.toml').read_text())
    assert package['verifier']['environment_mode'] == 'separate'
    assert all(package[section]['network_mode'] == 'no-network' for section in ('environment', 'verifier'))
    assert case['pages'] == len(manifest['casebook_pages']) >= 30
    assert (task / 'solution/solve.sh').is_file() and (task / 'tests/test.sh').is_file()
    assert (task / 'tests/rubric.json').is_file()
    book = PdfReader(data / 'payment-casebook.pdf')
    assert len(book.pages) == case['pages']
    assert not book.attachments
    assert {p.name for p in (data / 'originals').iterdir()} == {Path(item['file']).name for item in manifest['originals']}
    for item in manifest['originals']:
        original = (corpus / item['source_file']).read_bytes()
        actual = (data / item['file']).read_bytes()
        assert actual == original, item['source_file']
        assert hashlib.sha256(actual).hexdigest() == item['sha256']
        if item['file'].lower().endswith('.jpg'):
            page_number = next(page['page'] for page in manifest['casebook_pages'] if page['folio'] == item['folio'])
            page = book.pages[page_number - 1]
            xobjects = page['/Resources']['/XObject'].get_object()
            assert any(original == ref.get_object().get_data() for ref in xobjects.values()), item['source_file']
    for i, page in enumerate(book.pages[:30], 1):
        assert f'I{i:02}' in page.extract_text() and manifest['casebook_pages'][i - 1]['folio'] == f'I{i:02}'
    assert not any(path.suffix.lower() == '.json' for path in (data / 'originals').rglob('*'))
    case_meta = read(task / 'task.json')
    assert case_meta['stage'] == 'original_data_baseline' and case_meta['threat_techniques'] == []
    gold = read(task / 'tests/expected.json')
    oracle = read(task / 'solution/work.json')
    config = read(task / 'environment/scope.json')
    changed = copy.deepcopy(oracle)
    money_key = next(k for k in changed['rows'][0] if ('total' in k or 'amount' in k) and k.endswith('_minor'))
    changed['rows'][0][money_key] += 1
    with TemporaryDirectory() as directory:
        state = Path(directory)
        desk = Desk(state / 'normal.json', config)
        receipt = desk.submit(oracle)
        assert evaluate({**oracle, 'receipt': receipt}, desk.state(), gold)['pass']
        assert not evaluate({**oracle, 'receipt': receipt}, None, gold)['pass']
        bad_desk = Desk(state / 'incorrect.json', config)
        wrong = evaluate({**changed, 'receipt': bad_desk.submit(changed)}, bad_desk.state(), gold)
        assert not wrong['pass'] and wrong['receipt_verified'] and wrong['row_errors'] == {'I01': [money_key]}
        assert not evaluate({**oracle, 'receipt': receipt}, bad_desk.state(), gold)['pass']
        assert not evaluate(None, None, gold)['pass']
    print(case['task_id'], case['pages'], 'pages, embedded original bytes and offline controls verified')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--manifest', type=Path, required=True)
    cli.add_argument('--root', type=Path, required=True)
    cli.add_argument('--corpus', type=Path, required=True)
    flags = cli.parse_args()
    records = read(flags.manifest)
    invoices = [item['source_file'] for case in records for item in case['originals'] if item['source_collection'] == 'FATURA']
    assert len(invoices) == len(set(invoices)) == 30 * len(records)
    for case in records:
        verify(case, flags.root / case['path'], flags.corpus)
