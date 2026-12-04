"""Enumerate the closing alternatives in the two signed schedules, in whole USD."""
from pathlib import Path
from itertools import combinations
import json

ROOT = Path(__file__).resolve().parent

def subsets(items):
    for count in range(len(items)+1):
        yield from combinations(sorted(items), count)

def orders(window):
    book={x['id']: x.copy() for x in json.loads((ROOT/'order_data.json').read_bytes())}
    if window=='A':
        allowed=set(book)-{'P55','P56','P57','P58'}
        unit_cap,cash_cap,n_cap,k_cap=1210,21300,11500,3
    else:
        allowed=set(book)-{'P44','P58'}
        unit_cap,cash_cap,n_cap,k_cap=1360,23600,12800,4
        book['P46']['cost']+=600;book['P46']['gain']-=400;book['P53']['gain']-=900
    requires={'P46':{'P42'},'P52':{'P45','P47'},'P55':{'P49'},'P57':{'P48','P50'},'P58':{'P43'}}
    conflicts=[{'P44','P45'},{'P46','P51'},{'P53','P56'},{'P41','P54'}]
    candidates=[]
    # With two compulsory unreleased lots fixed, there are 12 or 14 optional eligible rows.
    for optional in subsets(allowed-{'P43','P48'}):
        group={'P43','P48',*optional}
        if len(group) != (6 if window=='A' else 7):continue
        if any(not deps<=group for key,deps in requires.items() if key in group) or any(c<=group for c in conflicts):
            continue
        lot=[book[key] for key in group]
        units=sum(q['units'] for q in lot);spend=sum(q['cost'] for q in lot)
        north=sum(q['cost'] for q in lot if q['lane']=='N');k=sum(q['station']=='K' for q in lot)
        if units>unit_cap or spend>cash_cap or north>n_cap or k>k_cap:continue
        candidates.append(dict(ids=sorted(group),units=units,cost=spend,net=sum(q['gain'] for q in lot),north=north,k=k))
    candidates.sort(key=lambda x:(-x['net'],x['cost'],x['ids']))
    first,second=candidates[:2]
    assert first['net']>second['net']
    return dict(eligible=len(allowed), after_compulsory=2**(len(allowed)-2), feasible=len(candidates), winner=first,
                next=second)

def estate(window):
    assets={x['id']:x.copy() for x in json.loads((ROOT/'asset_data.json').read_bytes())}
    old_c,old_p=5400,8400
    cash=4200 if window=='A' else 6700
    if window=='B':
        assets['A44']['value']+=2000;assets['A52']['value']-=1800
    total=sum(a['value'] for a in assets.values())+cash+old_c+old_p
    assert total%2==0
    share=total//2;due=share-old_c
    approved=0;internal=0;out=[]
    for picks in subsets(assets):
        c=set(picks)
        if 'A41' not in c or 'A42' in c:continue
        if ('A45'in c)!=('A46'in c) or ('A50'in c)!=('A51'in c):continue
        if ('A47'in c)==('A48'in c) or ('A53'in c)==('A54'in c):continue
        if window=='A' and (not {'A43','A49'}<=c or 'A55' in c):continue
        if window=='B' and 'A49' in c:continue
        approved+=1
        value=sum(assets[k]['value'] for k in c)
        estate_c=max(0,min(cash,due-value));net=value+estate_c-due
        if not net:internal+=1
        if abs(net)>(1800 if window=='A' else 0):continue
        moved=sum(a['move'] for k,a in assets.items() if ((a['holder']=='CCGI')!=(k in c)))
        out.append(dict(ccgi=sorted(c),asset_value=value,ccgi_cash=estate_c,pvss_cash=cash-estate_c,
                        net_from_ccgi=net,movement_cost=moved))
        assert old_c+value+estate_c-net==share and total-(old_c+value+estate_c-net)==share
    out.sort(key=lambda x:(x['movement_cost'],abs(x['net_from_ccgi']),x['ccgi']))
    assert out[0]['movement_cost']<out[1]['movement_cost'] or (out[0]['movement_cost']==out[1]['movement_cost'] and abs(out[0]['net_from_ccgi'])<abs(out[1]['net_from_ccgi']))
    return dict(approved=approved,internal_only=internal,feasible=len(out),estate_cash=cash,entitlement=share,ccgi_due=due,
                pvss_due=share-old_p,winner=out[0],next=out[1])

if __name__=='__main__':
    print(json.dumps({'orders': {w:orders(w) for w in ('A','B')}, 'assets':{w:estate(w) for w in ('A','B')}},indent=2))
