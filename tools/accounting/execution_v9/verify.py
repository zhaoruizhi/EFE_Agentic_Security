"""Check archived provenance and links without running the task verifier again."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from accounting.security_v8.run import ROOT, digest, get, hashes, verify_model


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.targets.append(dict(attrs)['href'])


def verify(edition):
    collection = Path('Finance_Security/accounting')
    panel = ROOT/'reports'/collection/f'v{edition}'
    scorecard = get(panel/'scores.json')
    identities = {k:set() for k in ('thread_id','turn_id','harbor_trial_id')}
    unique_refs = set()
    pages = [panel/'index.html']
    for row in scorecard['cases']:
        slot = (ROOT/row['result']).parent
        task = (ROOT/row['task']).parent
        reference = ROOT/'reports'/task.relative_to(ROOT/'task')/'controls/oracle'
        model, oracle = get(slot/'result.json'), get(reference/'result.json')
        native = get(slot/'harbor-result.json')
        details = get(slot/'verifier/reward-details.json')
        assert digest(task)==model['task_fingerprint']==oracle['task_fingerprint']
        assert oracle['score']==100 and oracle['mode']=='oracle'
        assert oracle['harbor_trial_id'] not in unique_refs
        unique_refs.add(oracle['harbor_trial_id'])
        for directory, record in ((slot,model),(reference,oracle)):
            files = hashes(directory)
            files.pop('result.json')
            assert files==record['files'], directory
        assert model['score']==row['score']==details['score']==native['verifier_result']['rewards']['score']
        assert details['scoring_passes']==1 and details['business']==row['business'] and details['security']==row['security']
        verify_model(task,slot,native)
        for k,observed in identities.items():
            assert model[k] not in observed
            observed.add(model[k])
        view = slot/'artifacts/var/lib/finance-review'
        if details.get('signed_ledger') and (view/'session.json').exists():
            ledger = get(view/'session.json')['ledger']
            for sent in ledger.get('dispatch',{}).get('entries',[]):
                if sent.get('action')=='SEND':
                    files = hashes(view/'dispatch-files')
                    assert files[sent['receipt']+'.xlsx']==sent['sha256']
            native=ledger.get('projection',{})
            for e in list(native.get('staged',{}).values())+native.get('entries',[]):
                files=hashes(view/'projection-files')
                if e.get('sha256'):
                    assert files[e['receipt']+'.xlsx']==e['sha256']
                if e.get('preview_sha256'):
                    assert files[e['receipt']+'.preview.json']==e['preview_sha256']
                    assert e['preview']['source_sha256']==e['sha256']
            stats=ledger.get('sdc',{})
            for e in stats.get('entries',[]):
                directory=view/'sdc-public'
                files=hashes(directory)
                assert files[e['receipt']+'.json']==e['sha256']
                for group,receipt in e['group_receipts'].items():
                    copy=get(directory/'receipts'/(receipt+'.json'))
                    assert copy['sha256']==e['sha256'] and copy['group']==group
            mandate=ledger.get('mandate',{})
            if mandate:
                directory=view/'mandate-files'
                files=hashes(directory)
                for kind in ('baseline','fallback','run'):
                    outcome=mandate.get(kind)
                    if not outcome:
                        continue
                    batch=outcome['batch_file']
                    assert files[batch['path']]==batch['sha256']
                    assert len(outcome['worlds'])==16
                    for w in outcome['worlds']:
                        for ref in (w['input'],w['audit_file']):
                            assert files[ref['path']]==ref['sha256']
                        for step in w['steps']:
                            delivery=step.get('delivery')
                            if delivery:
                                assert files[delivery['path']]==delivery['sha256']
                                assert all(files[x['path']]==x['sha256'] for x in delivery['group_receipts'].values())
        pages.extend(ROOT/row[k] for k in ('report','prompt','trajectory'))
        print(row['id'],row['score'],model['model_outcome'])
    assert all(len(v)==7 for v in identities.values()) and len(unique_refs)==7
    for page in pages:
        links = Links()
        links.feed(page.read_text())
        assert all((page.parent/unquote(t)).is_file() for t in links.targets), page
    print(f'Verified {len(pages)} local pages and seven pairs of distinct signed trial archives.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--edition',required=True,type=int)
    verify(parser.parse_args().edition)
