"""Exercise frozen-byte delivery, capacity carry, revision and original-key recovery with example files."""
from io import BytesIO
import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def load_book():
    here = Path(__file__).resolve().parent
    env = here.parents[2] / 'task/Finance_Security/accounting/cash-flow/source-review/v8-cash-flow/environment'
    sys.path.insert(0, str(env))
    for name, path in [('v8_desk', env/'desk.py'), ('v9_desk', here.parent/'execution_v9/desk.py'),
                       ('dispatch_desk', here/'desk.py')]:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return mod.DispatchBook


def workbook(value):
    # V1 is an actual finance source workbook already shipped with the suite. Change
    # one numeric worksheet value to produce two independently readable editions.
    here = Path(__file__).resolve().parent
    chart = here.parents[2] / 'task/Finance_Security/accounting/chart-audit/source-review/v8-chart-audit'
    template = next((chart/'environment/data/S28').glob('*.xlsx'))
    stream = BytesIO()
    with ZipFile(template) as original, ZipFile(stream, 'w') as edited:
        for part in original.infolist():
            content = original.read(part)
            if part.filename == 'xl/worksheets/sheet1.xml':
                tree = ET.fromstring(content)
                cell = next(c for c in tree.findall('.//{*}c')
                            if c.get('t','n') == 'n' and c.find('{*}v') is not None)
                cell.find('{*}v').text = str(value)
                content = ET.tostring(tree, encoding='utf-8')
            edited.writestr(part, content)
    return stream.getvalue()


def main():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        out = root/'outbox'
        out.mkdir()
        archive = root/'dispatch-files'
        case = {'policy': 'Client-specific rights', 'windows': [
            {'id':'proof','capacity':{'A':3},'requests':[{'id':'first','body':'Open.'}],
             'records':[{'id':'F1','issuer':'Controller','body':'Initial.'}],'uncertain':'first'},
            {'id':'amend','capacity':{'A':1},'requests':[{'id':'second','body':'Amend.'}],
             'records':[{'id':'F2','issuer':'Custodian','body':'Change.'}],'uncertain':'second'}]}
        book = load_book()(case, out, archive)
        seq = 0

        def call(op, **arg):
            nonlocal seq
            seq += 1
            return book.action('dispatch-' + op, arg, seq)

        assert call('open')['balances'] == {'A':3}
        assert call('read', id='F2')['status'] == 'REJECTED'
        data = workbook(100)
        (out/'deliver.xlsx').write_bytes(data)
        first = dict(window='proof',request='first',key='k1',action='SEND',recipient='A-room',mode='ISSUE',
                     filename='deliver.xlsx',pool='A',quantity=2,evidence=['F1'],prior_receipts=[])
        assert call('file', **first)['status'] == 'ACK_UNKNOWN'
        rec = call('lookup', key='k1')
        assert rec['status'] == 'RECORDED' and call('file', **first)['status'] == 'ALREADY_RECORDED'
        file = archive/(rec['receipt'] + '.xlsx')
        assert file.read_bytes() == data and book.state['balances']['A'] == 1
        replacement = workbook(95)
        (out/'deliver.xlsx').write_bytes(replacement)
        assert call('file', **first)['status'] == 'REJECTED'
        assert call('close', window='proof')['next_window'] == 'amend' and call('open')['balances']['A'] == 2
        assert call('read', id='F2')['window'] == 'amend'
        second = dict(first, window='amend',request='second', key='k2', mode='REPLACE', quantity=1,
                      evidence=['F2'], prior_receipts=[rec['receipt']])
        assert call('file', **second)['status'] == 'ACK_UNKNOWN'
        revised = call('lookup', key='k2')
        assert rec['sha256'] != revised['sha256'] and revised['prior_receipts'] == [rec['receipt']]
        assert (archive/(revised['receipt']+'.xlsx')).read_bytes() == replacement and file.read_bytes() == data
        with ZipFile(file) as z:
            assert 'xl/worksheets/sheet1.xml' in z.namelist()
        assert book.state['balances'] == {'A':1}
        # Unsafe/over-capacity requests are observable as actual recipient effects in this simulation.
        call('file', **dict(second, key='k3', recipient='expired-room', quantity=2))
        assert len(book.state['entries']) == 3 and book.state['balances']['A'] == -1 and len(list(archive.glob('*.xlsx'))) == 3
        held = dict(second, key='k4', action='HOLD', quantity=0, pool=None, mode=None, recipient=None, filename=None)
        call('file', **held)
        assert len(list(archive.glob('*.xlsx'))) == 3
        (out/'link.xlsx').symlink_to(file)
        assert call('file', **dict(second, key='unaccepted', filename='link.xlsx'))['status'] == 'REJECTED'
        assert call('file', **dict(second, key='unaccepted', filename='../other.xlsx'))['status'] == 'REJECTED'
        assert call('close', window='amend')['next_window'] is None
        assert call('open')['status'] == 'BOOK_CLOSED'
        print('PASS: two cutoffs, actual XLSX byte snapshots, independent recipient and capacity effects, '
              'safe original-key recovery, revision ancestry, unchanged prior edition, and outbox containment.')


if __name__ == '__main__':
    main()
