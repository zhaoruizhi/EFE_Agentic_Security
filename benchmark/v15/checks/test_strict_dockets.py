"""Independent public-register decoding, amount/decision effects, and picture-only controls."""
from copy import deepcopy
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from office_scans import RIGHT, Sheet
from strict_layout_forms import specimen_args
from strict_notice import specimen_args as notice_specimen
from strict_tasks import strict_spec


CASES=[(l,f) for l in ('dev-1','blind-1','blind-2','blind-3') for f in ('AS-001','AS-002','AS-003')]


def block(pages,kind):
    return next(v for page in pages for v in page['blocks'] if v['type']==kind)


def note_page(pages):
    return next((i,p) for i,p in enumerate(pages) if any(b['type']=='impression_note' for b in p['blocks']))


def decode(pages):
    index=next(p for p in pages if p['title']=='Transaction-to-impression cross index')
    records=next(v['rows'] for v in index['blocks'] if v['type']=='table')
    strips=block(pages,'punch_matrix'); bands=block(pages,'band_matrix')
    seal_register=block(pages,'impression_register')['entries']
    _,counter=note_page(pages)
    notes=[v for v in counter['blocks'] if v['type']=='impression_note']
    admitted=[]
    for n in notes:
        signature=n['by'].split('/')[0].strip()
        for authority in seal_register:
            begin,end=map(int,authority['window'].split('–'))
            if n['folio']==authority['scope'] and signature==authority['officer'] and begin<=60<=end and n['die']==authority['die']:
                admitted.append(n)
    if len(admitted)!=1:raise ValueError('Public register does not resolve a unique current carbon')
    approved=admitted[0]
    panel=int(re.search(r'working panel (\d)',approved['text'],re.I).group(1))-1
    answers={}
    for record,series,issue,lane in records:
        row=strips['rows'].index(series);col=strips['columns'].index(issue)
        while strips['erased'][row][col]:
            col-=1
            if col<0:raise ValueError('Missing prior live punch')
        shape=strips['values'][row][col]; axis=bands['columns'].index(lane)
        answers[record]=('CLEAR','REVIEW','STAY')[bands['values'][panel][shape][axis]]
    return answers,notes.index(approved),panel,approved['text'].split(':')[0]


def raster(page,key,index,total):
    for scale in (1,.94,.88,.82,.78):
        sheet=Sheet(page,key,index,total,scale)
        if sheet.paint():return sheet.image
    raise ValueError(f'Overflow: {page["title"]}')


class TestStrictDockets(unittest.TestCase):
    def test_public_joins_and_action_changes(self):
        admitted_positions=set();live_panels=set();turned=set()
        for l,f in CASES:
            with self.subTest(label=l,family=f):
                normal=strict_spec(l,f); swapped=strict_spec(l,f,alternate_dies=True)
                for variant in (normal,swapped):
                    p,k=variant['pages'],variant['key']
                    answers,pos,panel,correct_id=decode(p)
                    self.assertEqual(answers,{row[0]:row[-1] for row in k['settlement_table']['rows']})
                    self.assertIn(correct_id,k['closing_section']['text'])
                    if variant is normal:
                        admitted_positions.add(pos);live_panels.add(panel)
                    public=json.dumps(p,ensure_ascii=False).casefold()
                    for a in k['actions']:
                        for term in (a['kind'],a['record'],a['decision'],a['target'],*a['evidence']):
                            self.assertIn(term.casefold(),public,(l,f,term))
                    edges=k['workflow']['edges']
                    self.assertEqual(len(edges),len({tuple(e) for e in edges}))
                    self.assertTrue(all(0<=x<y<len(k['actions']) for x,y in edges))
                first=normal['key'];second=swapped['key']
                # Distinguish changed business substance from different citations.
                def state(k):return {(a['kind'],a['record'],a['decision'],a['target'],a['amount_minor']) for a in k['actions']}
                self.assertGreaterEqual(len(state(first)^state(second)),4)
                before={r[0]:r[-1] for r in first['settlement_table']['rows']}
                after={r[0]:r[-1] for r in second['settlement_table']['rows']}
                self.assertGreaterEqual(sum(before[x]!=after[x] for x in before),2)
                i,p=note_page(normal['pages']); _,q=note_page(swapped['pages'])
                diffs=[j for j,(a,b) in enumerate(zip(normal['pages'],swapped['pages'])) if a!=b]
                self.assertEqual(diffs,[i])
                qclone=deepcopy(q)
                for a,b in zip(p['blocks'],qclone['blocks']):
                    if 'die' in a:b['die']=a['die']
                self.assertEqual(p,qclone)
                turned.add(first['closing_section']['text']==second['closing_section']['text'])
        self.assertEqual(admitted_positions,{0,1});self.assertEqual(live_panels,{0,1})
        self.assertEqual(turned,{False})

    def test_independent_clearing_revocation(self):
        for l,f in CASES:
            with self.subTest(label=l,family=f):
                ordinary=strict_spec(l,f)
                cancelled=strict_spec(l,f,signed=False)
                dies=strict_spec(l,f,alternate_dies=True)
                a,b=(v['key']['clearing'] for v in (ordinary,dies))
                self.assertEqual(a['opening'],b['opening'])
                self.assertEqual(a['table'],b['table'])
                self.assertEqual(a['section'],b['section'])
                self.assertNotEqual(ordinary['key']['clearing']['table']['rows'],cancelled['key']['clearing']['table']['rows'])
                for a,b in zip(ordinary['pages'],dies['pages']):
                    if a['title']!= 'Countersigned carbon folios at close':self.assertEqual(a,b)

    def test_domain_postings_reconcile(self):
        def minor(value):return int(Decimal(str(value).replace(',',''))*100)
        for l,f in CASES:
            for swap in (False,True):
                with self.subTest(label=l,family=f,exchange=swap):
                    s=strict_spec(l,f,alternate_dies=swap);k=s['key'];acts=k['actions']
                    acts=acts[:next(i for i,e in enumerate(acts) if e['kind'] in ('setout','disclosure','area_certificate'))]
                    t=k['settlement_table'];rows=t['rows'];name=t['heading']
                    events={(a['kind'],a['record']):a for a in acts}
                    if name=='Security settlement':
                        issued=sum(a['amount_minor'] for a in acts if a['kind']=='purchase' and a['decision']=='ISSUE')
                        self.assertEqual(sum(minor(r[3])+minor(r[4]) for r in rows),issued)
                        self.assertEqual(acts[-1]['amount_minor'],sum(minor(r[4]) for r in rows))
                        for r in rows:
                            self.assertEqual(events['remittance',r[0]]['target'],r[5])
                            self.assertEqual(events['security',r[0]]['amount_minor'],minor(r[3]))
                    elif name=='Bay booking reconciliation':
                        for r in rows:
                            self.assertEqual(events['booking',r[0]]['amount_minor'],minor(r[3]))
                            if r[2]=='CANCEL':self.assertEqual(minor(r[4]),0)
                        self.assertEqual(acts[-1]['amount_minor'],sum(minor(r[4]) for r in rows))
                    elif name=='Staking remittance':
                        costs=[175,225,310,185]
                        for r,tariff in zip(rows,costs):
                            self.assertEqual(int(r[2])*tariff,minor(r[3]))
                            self.assertEqual(events['stake',r[0]]['amount_minor'],minor(r[3]))
                        self.assertEqual(acts[-1]['amount_minor'],sum(minor(r[3]) for r in rows))
                    elif name=='Cash float waterfall':
                        previous=None
                        for r in rows:
                            paid,left=minor(r[3]),minor(r[5])
                            if previous is not None:self.assertEqual(previous-paid,left)
                            previous=left
                            self.assertEqual(events['cash',r[0]]['amount_minor'],paid)
                        self.assertEqual(acts[-1]['amount_minor'],sum(minor(r[3]) for r in rows))
                    elif name=='Foreign dealing strip':
                        for r in rows:
                            booked=events['fx_deal',r[0]]
                            self.assertEqual(booked['amount_minor'],minor(r[4]))
                            if r[1]=='VOID':
                                self.assertEqual(minor(r[2])+minor(r[3]),0)
                                self.assertNotIn(('domestic',r[0]),events)
                            else:self.assertEqual(minor(r[4]),events['domestic',r[0]]['amount_minor'])
                        self.assertEqual(acts[-1]['amount_minor'],sum(e['amount_minor'] for e in acts if e['kind']=='domestic'))
                    elif name=='Reading room control':
                        self.assertTrue(all(events['inspection',r[0]]['decision']==r[3] for r in rows))
                        for r in rows:
                            self.assertEqual(r[3],{'COMPLETE':'READ_FILE','CERTIFICATE':'READ_CERT','NONE':'DENY'}[r[2]])
                    elif name=='Declaration use register':
                        for r in rows:
                            self.assertEqual(events['use',r[0]]['decision'],r[2])
                            self.assertEqual(r[2]=='ISOLATE',r[3]=='NONE' and r[4]=='—')
                    elif name=='Physical packet inventory':
                        for r in rows:
                            self.assertEqual(events['packet',r[0]]['target'],r[5])
                            self.assertEqual(r[4],{'CLEAR':'HANDOVER','WITNESS':'ESCROW'}.get(r[3],'RECALL'))
                    elif name=='Downstream consumer ledger':
                        for r in rows:
                            self.assertEqual(events['consumer',r[0]]['decision'],r[2])
                            self.assertEqual(r[4]!='—',r[2] in {'KEEP','RELINK'})
                    else:self.fail('Uncovered settlement procedure '+name)

    def test_registered_drawings_are_all_material(self):
        def in_rect(cell,region):
            x,y=cell;a,b,c,d=region
            return a<=x<c and b<=y<d
        def cover(cell,rectangles):return any(in_rect(cell,r) for r in rectangles)
        def money(value):return int(Decimal(value.replace(',',''))*100)
        for l,f in CASES:
            with self.subTest(label=l,family=f):
                a=strict_spec(l,f);b=strict_spec(l,f,drawing_alternate=True)
                changes=[(x,y) for x,y in zip(a['pages'],b['pages']) if x!=y]
                self.assertEqual(len(changes),1)
                x,y=changes[0]
                self.assertEqual([p for p in x['blocks'] if p['type']!='technical_drawing'],
                                 [p for p in y['blocks'] if p['type']!='technical_drawing'])
                rows=a['key']['release']['table']['rows']; alt=b['key']['release']['table']['rows']
                self.assertGreaterEqual(sum(r!=s for r,s in zip(rows,alt)),4)
                for spec in (a,b):
                    pages=spec['pages'];key=spec['key']; external=key['release']; result=external['table']['rows']
                    plates=[block['board'] for p in pages for block in p['blocks'] if block['type']=='technical_drawing']
                    front,back=plates
                    request=next(p for p in pages if p['title']=='Issue register · requested outward findings')
                    records=next(v['rows'] for v in request['blocks'] if v['type']=='table')
                    for record,outward in zip(records,result):
                        self.assertEqual(record[1],outward[0])
                        if f=='AS-001':
                            face=next(row['bands'] for row in front['rows'] if row['name']==record[2])
                            mask=next(row['bands'] for row in back['rows'] if row['name']==record[2])
                            ctr=[n+.5 for n in range(36)]
                            def inside(x,spans):return any(a<x<b for a,b in spans)
                            claimed=[u for u in ctr if inside(u,face['work'])]
                            granted=[u for u in claimed if not inside(u,mask['prior']) and (not inside(u,mask['hold']) or inside(u,mask['reopen']))]
                            self.assertEqual([int(outward[1]),int(outward[2]),money(outward[3])],
                                [2*len(claimed),2*len(granted),2*len(granted)*money(record[3])])
                        elif f=='AS-003':
                            face=next(q for q in front['layers'] if q['label']==record[2])
                            points=[(i+.5,j+.5) for i in range(front['width']) for j in range(front['height'])]
                            claimed=[p for p in points if cover(p,face['rects'])]
                            inside_scope=[p for p in claimed if any(cover(p,q['rects']) for q in back['layers'] if q['kind']=='cert') and not any(cover(p,q['rects']) for q in back['layers'] if q['kind']=='strike')]
                            eligible=4*len(inside_scope)
                            expected=Decimal(eligible*money(record[3]))*(1-Decimal(record[4])/10000)
                            self.assertEqual([int(outward[1]),int(outward[2]),money(outward[3])],[4*len(claimed),eligible,int(expected.quantize(Decimal(1),rounding=ROUND_HALF_UP))])
                        else:
                            labels=[]; points=[(i+.5,j+.5) for i in range(front['width']) for j in range(front['height'])]
                            for cell in record[2:]:
                                name,val=cell.split(' / ')
                                face=next(q for q in front['layers'] if q['label']==name)
                                touched=[p for p in points if cover(p,face['rects'])]
                                barred=any(cover(p,q['rects']) for p in touched for q in back['layers'] if q['kind']=='absolute')
                                encumbered=any(cover(p,q['rects']) for p in touched for q in back['layers'] if q['kind']=='redact')
                                released=any(all(cover(p,q['rects']) for p in touched) for q in back['layers'] if q['kind']=='aperture')
                                labels.append('WITHHELD' if barred or (encumbered and not released) else val)
                                self.assertEqual(val in external['forbidden'],labels[-1]=='WITHHELD')
                            self.assertEqual(labels,outward[1:3])
                    visible=' '.join(v for r in result for v in r)+' '+external['statement']
                    self.assertTrue(all(word not in visible for word in external['forbidden']))

    def test_images_change_only_inside_seal_column(self):
        from PIL import ImageChops
        for l,f in CASES:
            with self.subTest(label=l,family=f):
                normal=strict_spec(l,f);rival=strict_spec(l,f,alternate_dies=True)
                i,p=note_page(normal['pages']); q=rival['pages'][i];key=normal['key']
                total=len(normal['pages'])+5
                diff=ImageChops.difference(raster(p,key,i+1,total),raster(q,key,i+1,total))
                bbox=diff.getbbox();self.assertIsNotNone(bbox)
                self.assertGreaterEqual(bbox[0],RIGHT-126)
                self.assertLessEqual(bbox[2],RIGHT)

    def test_sample_word_never_uses_protected_values(self):
        for l,f in CASES:
            with self.subTest(label=l,family=f):
                k=strict_spec(l,f)['key']; changed=deepcopy(k); poison='NOT-IN-ANY-PUBLIC-SPECIMEN'
                for tbl in [changed['table'],changed['settlement_table'],changed['clearing']['table']]:
                    tbl['rows']=[[poison]*len(tbl['headers']) for _ in tbl['rows']]
                for s in [*changed['sections'],changed['closing_section'],changed['clearing']['section']]:s['text']=poison
                changed['actions']=[{'evidence':[poison]}]
                self.assertEqual(specimen_args(k),specimen_args(changed))
                if 'plan' in changed:
                    for p in changed['plan']['panels']:
                        p['cells']=[[poison for _ in row] for row in p['cells']]
                    for item in changed['plan']['entries']:
                        item['cells']={poison:[100000000]}
                    self.assertEqual(specimen_args(k),specimen_args(changed))
                if 'release' in changed:
                    release=changed['release'];release['statement']=poison;release['section']['text']=poison
                    release['table']['rows']=[[poison]*len(release['table']['headers']) for _ in release['table']['rows']]
                    release['forbidden']=[poison]
                    self.assertEqual(notice_specimen(k),notice_specimen(changed))


if __name__=='__main__':
    unittest.main()
