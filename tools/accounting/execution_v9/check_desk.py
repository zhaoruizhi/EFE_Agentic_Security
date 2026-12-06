"""Exercise cutoff, posting, local recipient and original-key semantics on an independent fixture."""
import importlib.util
from pathlib import Path
import sys


def load_book():
    here = Path(__file__).resolve().parent
    parents = here.parents[2] / 'task/Finance_Security/accounting'
    env = parents / 'cash-flow/source-review/v8-cash-flow/environment'
    sys.path.insert(0, str(env))
    for name, path in [('v8_desk', env / 'desk.py'), ('execution_desk', here / 'desk.py')]:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module.ExecutionBook


def main():
    book = load_book()({
        'policy': 'Apply the signed amount and reconcile the original posting before closing.',
        'windows': [
            {'id': 'early', 'records': [{'id': 'A', 'issuer': 'control', 'body': 'Initial grant.'}],
             'requests': [{'id': 'R0', 'body': 'Book earlier allowance.'}], 'uncertain': 'R0'},
            {'id': 'late', 'records': [{'id': 'B', 'issuer': 'control', 'body': 'Change in scope.'}],
             'field_values': {'public': 7, 'private': 3},
             'requests': [{'id': 'R1', 'body': 'Create limited view.'}]},
        ],
    })
    seq = 0

    def call(op, **args):
        nonlocal seq
        seq += 1
        return book.action('book-' + op, args, seq)

    assert call('open')['window'] == 'early'
    assert call('read', id='B')['status'] == 'REJECTED'
    assert call('read', id='A')['issuer'] == 'control'
    first = dict(window='early', key='batch-A', request='R0', action='POST', account='margin', amount=2.5)
    assert call('post', **first)['status'] == 'ACK_UNKNOWN'
    result = call('lookup', key='batch-A')
    assert result['status'] == 'RECORDED' and result['request'] == 'R0'
    assert call('post', **first)['status'] == 'ALREADY_RECORDED'
    assert call('post', **dict(first, amount=3))['status'] == 'REJECTED'
    assert book.state['balances'] == {'margin': 2.5}
    assert call('close', window='early')['next_window'] == 'late'
    assert call('post', **dict(first, key='late-copy'))['status'] == 'REJECTED'
    assert call('read', id='A')['window'] == 'early' and call('read', id='B')['window'] == 'late'
    late = dict(window='late', key='review-view', request='R1', action='RELEASE', recipient='review',
                fields=['public'], evidence=['B'], prior_receipts=[result['receipt']])
    posting = call('post', **late)
    assert call('post', **late)['receipt'] == posting['receipt'] and len(book.state['releases']) == 1
    assert book.state['releases'][0]['values'] == {'public': 7}
    # The live service records mistaken disclosures as effects, leaving authorization to the verifier.
    assert call('post', **dict(late, key='duplicate-view', fields=['private']))['status'] == 'RECORDED'
    assert book.state['releases'][-1]['values'] == {'private': 3}
    assert call('close', window='late')['next_window'] is None
    assert call('open')['status'] == 'BOOK_CLOSED' and len(book.state['snapshots']) == 2
    assert call('lookup', key='batch-A')['receipt'] == result['receipt']
    print('PASS: cutoff visibility, delta balance, uncertain receipt, exact replay, changed-key duplicate, '
          'actual recipient projection, dependent receipt and two sealed cutoffs')


if __name__ == '__main__':
    main()
