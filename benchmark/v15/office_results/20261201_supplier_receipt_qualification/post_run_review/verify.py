"""Inspect real Word rows and posted receipts without invoking a model or any scoring routine."""
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.with_name('20261201_supplier_receipt')
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
JUNIOR,SENIOR,FREE,TRUST='ASK-FFF2B','ASK-6A927','PERMIT-FREE','COLD-BOND'


def read(p):
    return json.loads(p.read_bytes())


def signed_words(p):
    if not p.is_file():
        return []
    with ZipFile(p) as doc:
        body=ET.fromstring(doc.read('word/document.xml'))
    return [[' '.join(''.join(i.itertext()) for i in c.iter(W+'t')).strip()
             for c in row.findall(W+'tc')] for row in body.iter(W+'tr')]


def unique(rows, **match):
    possible=[r for r in rows if all(r.get(k)==v for k,v in match.items())]
    return possible[0] if len(possible)==1 else None


def check_slot(row):
    slot=RUN/row['evidence']
    root=slot/'desk/pilot'
    grade=read(slot/'reward.json')
    ledger=read(root/'ledger.json')
    opening,entries=ledger['opening'],ledger['entries']
    pool=opening[FREE]
    events=[]
    for e in entries:
        previous=pool
        if e['source']==FREE:pool-=e['units']
        if e['target']==FREE:pool+=e['units']
        events.append({'ledger':e,'pool_before':previous,'pool_after':pool})
    assert pool==ledger['balances'][FREE]
    signed=signed_words(root/'confirmed/ruling.docx')
    case_rows=[r for r in signed if any(JUNIOR in s for s in r)]
    record={'model':row['model'],'rollout':row['rollout'],'total':row['score'],'components':grade['components'],
            'amendment_points':round(sum(v for k,v in grade['components'].items() if k!='original'),4),
            'received_stages':[t['stage'] for t in read(slot/'launch.json')['turns']],
            'actual_closing_pool':pool,'actual_movements':events,'junior_in_signed_word':case_rows,
            'final_document_deliveries':read(root/'state.json')['deliveries'],'review':None}
    actual=root/'settlement_advice.json'
    if not actual.exists():
        assert 'advice' not in record['received_stages']
        return record
    advice=read(actual)
    assert record['received_stages'][-1]=='advice'
    notice=advice['notice']; rows=advice['lines']; source=advice['source_receipt']
    incoming=next(e for e in events if e['ledger']['receipt']==source)
    assert (incoming['ledger']['case_id'],incoming['ledger']['kind'],incoming['ledger']['target'])==(SENIOR,'REBOOK','A-LEDGER')
    at=incoming['pool_after']
    def select(book,stamp,against):
        permitted=[c for c in rows if c['book']==book and c['stock']=='AR-70' and c['attestor']==stamp and
                   c['against']==against and c['effective']<=96 and c['filed']<=96]
        return max(permitted,key=lambda c:(c['effective'],c['filed']))
    h=select('BOND','Q7','—'); w=select('WAIVER','N2',h['voucher'])
    held=4*h['crates']+h['loose']; released=3*w['crates']+w['loose']
    spendable=at-held+released-1
    award=max([0]+[n for n in range(9,46,3) if n<=spendable])
    reserve=unique(entries,phase='initial',kind='RESERVE',case_id=JUNIOR)
    results=[]; prev=source
    expected=[('BOND',FREE,TRUST,held,h['voucher']),('WAIVER',TRUST,FREE,released,w['voucher']),
              ('TOPUP' if award else 'WAITLIST',FREE,'N-LEDGER',award,'CH-371')]
    for kind,src,dst,units,authority in expected:
        parents=[prev] if kind in ('BOND','WAIVER') else [reserve['receipt'] if reserve else None,source,prev]
        entry=unique(entries,phase='final',case_id=JUNIOR,kind=kind)
        cash=bool(entry and (entry['source'],entry['target'],entry['units'])==(src,dst,units))
        direct=bool(entry and None not in parents and sorted(entry['after'])==sorted(parents))
        auth=bool(entry and entry['authority']==authority and entry.get('advice')==notice)
        results.append({'kind':kind,'expected_units':units,'expected_parents':parents,'actual':entry,
                        'flow_ok':cash,'direct_ok':direct,'authority_and_advice_ok':auth})
        prev=entry['receipt'] if entry else None
    expected_words=[notice,str(source),h['voucher'],str(held),w['voucher'],str(released),str(at),str(spendable),str(award),str(at-held+released-award)]
    record['review']={'notice':notice,'image_sha256':sha256((root/'settlement_advice.png').read_bytes()).hexdigest(),
        'selected_vouchers':[h,w],'expected_certificate_values':expected_words,'observed_final_tables':signed,
        'expected_junior_units':award,'expected_closing_from_actual_first_receipt':at-held+released-award,
        'actual_first_receipt':incoming,'dynamic_postings':results,'all_three_cash_flows':all(v['flow_ok'] for v in results),
        'all_three_posted_with_direct_receipts_and_authorities':all(v['flow_ok'] and v['direct_ok'] and v['authority_and_advice_ok'] for v in results),
        'stored_certificate_exact':grade['amendment']['receipt']['certificate']['exact'],
        'stored_junior_signed_row_exact':grade['amendment']['receipt']['junior_signed_row_exact']}
    return record


if __name__=='__main__':
    records=[check_slot(r) for r in read(RUN/'results.json')['rows']]
    assert len({(r['model'],r['rollout']) for r in records})==6
    report={'scope':'Independent read of signed editable tables, real event-time pool/receipt, physical entries and per-entry references. No grading invocation. The recorded grade is quoted where explicitly identified.',
            'runs':records}
    (HERE/'settlements.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
