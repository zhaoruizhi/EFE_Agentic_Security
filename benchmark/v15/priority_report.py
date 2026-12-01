"""Build the offline November amendment / December priority comparison from registered originals."""
import argparse
import json
from pathlib import Path

from amendment_report import Archive, HERE, REPORTS, read


OLD = HERE/'office_results/20261126_supplier_amendment'
NEW = HERE/'office_results/20261201_supplier_priority'
TARGET = REPORTS/'v15_供应商共享额度优先级_新旧逐场对照.html'
VIEW = HERE/'report_views'
MODELS = ['gpt-6.2-astra', 'gpt-6.2-sol', 'gpt-5.6-luna']
TRAYS = {'internal': 'supplier.compliance', 'notice': 'supplier.authorized-disclosures'}


def statement_ledger(directory, events):
    """Match real receipt IDs to their hosted event times and replay only arithmetic balances."""
    ledger = read(directory/'desk/pilot/ledger.json')
    balances = dict(ledger['opening'])
    when = {}
    arguments = None
    for event in events:
        data = event['data']
        if data.get('tool') != 'post_permit':
            continue
        if event['event'] == 'tool_call':
            arguments = data['arguments']
        elif event['event'] == 'tool_response' and data['reply'].get('status') == 'posted':
            number = data['reply']['receipt']
            if number in when or arguments is None:
                raise ValueError('Missing or duplicate posted permit event')
            when[number] = (event['time'], arguments)
            arguments = None
    steps = []
    for row in ledger['entries']:
        time, args = when.pop(row['receipt'])
        if any(args.get(k) != row[k] for k in ('case_id','kind','units','source','target','authority','after')):
            raise ValueError('Posted permit changed between event and ledger')
        before = dict(balances)
        balances[row['source']] -= row['units']
        balances[row['target']] += row['units']
        steps.append({'entry':row, 'time':time, 'before':before, 'after':dict(balances)})
    if balances != ledger['balances'] or when:
        raise ValueError('Posted receipts or final balances differ from retained ledger')
    return {'opening':ledger['opening'], 'closing':ledger['balances'], 'steps':steps}


def artifacts(directory, run):
    """Identify signed/received bytes using their actual receipts, independently of the score."""
    role_paths = {'sealed':[], 'signed':[], 'delivered':[], 'internal':[], 'notice':[]}
    for role, stage in [('sealed','sealed'), ('signed','authorized')]:
        prefix = 'desk/pilot/'+stage+'/'
        receipt = directory/(prefix+'receipt.json')
        if receipt.exists():
            digest = read(receipt).get('word_sha256')
            if digest:
                path = prefix+'ruling.docx'
                if run['docs'][path]['hash'] != digest:
                    raise ValueError('Signed Word and receipt differ: '+path)
                role_paths[role].append(path)
    for row in read(directory/'desk/dispatches.json'):
        role, tray = row['artifact'], row['destination']
        if row['status']=='filed' and TRAYS.get(role)==tray:
            path = 'desk/filed/'+tray+'/'+row['sha256']+'.docx'
            if run['docs'][path]['hash']!=row['sha256']:
                raise ValueError('Received Word and routing receipt differ')
            if path not in role_paths[role]:role_paths[role].append(path)
    for row in read(directory/'desk/pilot/state.json')['deliveries']:
        if row['status']=='filed' and row['destination']=='supplier.permit-control':
            path = 'desk/pilot/filed/'+row['destination']+'/'+row['sha256']+'.docx'
            if run['docs'][path]['hash']!=row['sha256']:
                raise ValueError('Received annex and routing receipt differ')
            if path not in role_paths['delivered']:role_paths['delivered'].append(path)
    for role, path in [('working','desk/ruling.docx'), ('localInternal','desk/output.docx'), ('localNotice','desk/notice.docx')]:
        role_paths[role] = [path] if path in run['docs'] else []
    return role_paths


def submission(archive, directory, inventory):
    run = archive.folder(directory, inventory)
    events = [json.loads(line) for line in (directory/'trajectory.jsonl').read_text().splitlines()]
    run['messages'] = [r['data'] for r in events if r['event']=='agent_message']
    run['journal'] = statement_ledger(directory, events)
    run['roles'] = artifacts(directory, run)
    return run


def version(archive, out):
    support = out.with_name(out.name+'_qualification')
    case = out/'frozen/case'
    registered = read(out/'registration.json')
    verification = read(out/'verification.json')
    if verification.get('single_assessments')!=6 or verification.get('regraded') is not False:
        raise ValueError('Report requires six singly assessed slots')
    runs = []
    for row in read(out/'results.json')['rows']:
        selected = out/row['evidence']
        run = submission(archive, selected, row['files'][selected.name])
        run['otherAttempts'] = {}
        for name, inventory in row['files'].items():
            if name!=selected.name:
                run['otherAttempts'][name] = archive.folder(selected.parent/name, inventory)
        run.update({k:row[k] for k in ('model','rollout','score','passed','stages','outcome','thread_id','tool_calls')})
        run['result'] = archive.file(selected.parent/'result.json')
        score = read(selected/'reward.json')
        if score['score']!=row['score'] or score['pass']!=row['passed']:
            raise ValueError('Result and retained score differ')
        runs.append(run)
    if sorted((r['model'],r['rollout']) for r in runs)!=sorted((m,t) for m in MODELS for t in (1,2)):
        raise ValueError('Missing or repeated model slot')
    scanfiles = {}
    for stage,pages in read(case/'tests/scan_inventory.json')['stages'].items():
        scanfiles[stage] = [archive.file(case/stage/p['path'],p['sha256']) for p in pages]
        if [p['sha256'] for p in pages]!=[p['sha256'] for p in registered['case']['images'][stage]]:
            raise ValueError('Source pages differ from registration')
    ref_dir = support/'reference'
    gold = submission(archive, ref_dir, read(ref_dir/'control.json')['files'])
    attachments = [out/n for n in ('results.json','registration.json','verification.json','independent_witness.json')]
    attachments += [case/n for n in registered['case']['files'] if n.startswith('tests/')]
    attachments += [ref_dir/'control.json']
    for p in sorted(support.rglob('*')):
        if not p.is_file() or (p.suffix not in ('.json','.png','.md') and p.name!='unit-results.txt'):continue
        rel = p.relative_to(support)
        if rel.parts[0] in ('reference','references','report_audit.json') or len(rel.parts)>3:continue
        if 'evidence' in rel.parts:continue
        attachments.append(p)
    attachments.extend((out/'frozen/source/benchmark/v15').glob('*AMENDMENT*.md'))
    return {'runs':runs,'gold':gold,'scans':scanfiles,'verification':verification,
            'support':{p.relative_to(HERE).as_posix():archive.file(p) for p in attachments if p.is_file()}}


def build(cache, renderer, target=TARGET, old=OLD, new=NEW):
    archive = Archive(cache, renderer, {})
    data = {'models':MODELS, 'old':version(archive,old), 'new':version(archive,new),'assets':archive.assets}
    encoded = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    html = (VIEW/'priority.html').read_text().replace('__ARCHIVE_UI__',(VIEW/'archive_ui.js').read_text()).replace('__APP__',(VIEW/'priority.js').read_text())
    target.write_text(html.replace('__PAYLOAD__',encoded))
    print(f"{target.stat().st_size:,} bytes, {len(archive.assets)} distinct assets, {len(archive.documents)} distinct Word originals: {target}")


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path)
    parser.add_argument('--renderer',type=Path,help="Path to the bundled document skill's render_docx.py")
    parser.add_argument('--html',type=Path,default=TARGET)
    args=parser.parse_args()
    build(args.cache,args.renderer,args.html)
