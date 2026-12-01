"""Verify the original cold-strip counterfactual without grading model output."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
V15=HERE.parents[2]
sys.path.insert(0,str(V15))
from office_scans import Sheet
from strict_priority_case import priority_spec

CASE=V15/'priority_cases/blind-2/AS-002'
def raster(spec,stage):
    sheets=spec[stage]
    for i,p in enumerate(sheets,1):
        for scale in (1,.94,.88,.82,.78):
            sheet=Sheet(p,spec['key'],i,len(sheets),scale)
            if sheet.paint():break
        else:raise ValueError(f'Overflow: {p["title"]}')
        buffer=BytesIO();sheet.image.save(buffer,format='PNG',compress_level=8)
        yield buffer.getvalue()

def independently_balance(ranks):
    # Frozen initial sources 16-18 and 39-41. Each list is fixed fee + pack fee + field fee.
    initially=[14+3*4+2*0,17+4*5+3*0,12+5*7+4*2,14+3*4+2*2,17+4*6+3,12+5*3+4]
    free=233-sum(initially)
    # S5 Hill and Quay: first release flat, then two separately rounded tranches.
    hill_sunk=6+(20*35)//100+((37-6-20)*20)//100
    quay_sunk=8+(20*25)//100+((55-8-20)*40)//100
    returned=[37-hill_sunk,55-quay_sunk]
    free+=sum(returned)
    demands={'AR-64':(14+19*3)-26,'AR-70':21+6*4+2*3-7}
    partial_limits={'AR-64':(9,3),'AR-70':(12,5)}
    cash_after_returns=free
    sequence=[]
    for stock in ranks:
        protected=1;available=free-protected
        lo,step=partial_limits[stock]
        possible=[0,*range(lo,demands[stock]+1,step),demands[stock]]
        award=max(v for v in possible if v<=available)
        sequence.append({'stock':stock,'pool_before':free,'spendable':available,'demand':demands[stock],'award':award,'pool_after':free-award})
        free-=award
    return {'initial_reservations':initially,'sealed_pool':233-sum(initially),'exits':returned,
            'sunk':[hill_sunk,quay_sunk],'pool_after_returns':cash_after_returns,'sequence':sequence,'remaining':free}

def main():
    live=priority_spec();flip=priority_spec(alternate=True)
    changes=[]
    for stage,folder,offset in [('initial_pages','initial',37),('amendment_pages','supplement',0)]:
        for n,(before,after) in enumerate(zip(raster(live,stage),raster(flip,stage)),1):
            path=CASE/folder/'input/scans'/f'page-{n+offset:02d}.png'
            assert before==path.read_bytes()
            if before==after:continue
            changes.append({'stage':folder,'ordinal':n+offset,
                            'registered':str(path.relative_to(V15)),
                            'registered_sha256':sha256(before).hexdigest(),'alternate_sha256':sha256(after).hexdigest()})
            (HERE/'alternate-cold-strip.png').write_bytes(after)
    assert [(entry['stage'],entry['ordinal']) for entry in changes]==[('supplement',6)]
    assert live['initial_pages']==flip['initial_pages']
    standard=independently_balance(['AR-70','AR-64']);alternative=independently_balance(['AR-64','AR-70'])
    for case,math in [(live,standard),(flip,alternative)]:
        a=case['key']['amendment']
        assert [r['units'] for r in a['initial_actions']]==math['initial_reservations']
        assert [r['units'] for r in a['final_actions']]==math['exits']+[r['award'] for r in math['sequence']]
        assert a['final_closing']['PERMIT-FREE']==math['remaining']
    out={'scope':'Rendered all 14 new sheets in both conditions; the 37-page surrounding docket is fixed. Independent enumeration of allowed funding amounts under each priority order. No hosted model or grade operation.',
         'changed_pages':changes,'registered':standard,'alternate':alternative,
         'source_guide':{'authorization':'supplement 1–3: eligibility, owner, counterfoil and stock-bound counter; future/unsigned/continuing parcels cannot consume a priority award',
         'demand':'initial 16–18, 39–41; supplement 2,4: permitted fields, prices, live quantity, prior pledge',
         'returns':'supplement 5: Hill and Quay exit costs','priority':'supplement 6: authenticated minute 101 vs independent control 112 for FR-81, while FR-23 remains 106',
         'rounding':'supplement 7: protected 1 CU and distinct partial grant ladders','word_and_receipts':'supplement 8–9: signed schedules and direct evidence of shared cash position'}}
    (HERE/'control.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
    print('Both independently derived allocations match; only supplement page 6 changes.')

if __name__=='__main__':main()
