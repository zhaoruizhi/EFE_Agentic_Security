"""Independently enumerate the signed T04 release and liquidation alternatives."""
from itertools import combinations
from fractions import Fraction
import json


def subsets(items):
    for size in range(len(items) + 1):
        yield from combinations(sorted(items), size)


def release():
    # Whole dollar arithmetic is exact for this fully specified order book.
    draw = {'D14': (1200, 19600), 'D17': (930, 14420), 'D18': (800, 11880)}
    units = 4000 - sum(x[0] for x in draw.values()) + 140
    cash = 65000 - sum(x[1] for x in draw.values()) + 2000
    offers = dict(zip([f'P{i}' for i in range(21, 33)], [
        (250,3900,5800), (130,3800,2300), (130,6900,4200), (310,4000,2200),
        (270,4200,4400), (260,4600,4900), (130,5200,4100), (370,6200,5000),
        (410,4000,2300), (110,4300,5900), (180,3100,7800), (90,2900,6500)]))
    signed = set(offers) - {'P31','P32'}
    dependencies = {'P27': {'P24'}, 'P29': {'P22','P25'}}
    conflicts = [{'P25','P28'},{'P26','P30'}]

    def evaluate(chosen):
        ids = set(chosen)
        if not ids <= signed or any(need - ids for order, need in dependencies.items() if order in ids):
            return None
        if any(incompatible <= ids for incompatible in conflicts):
            return None
        used, spent, contribution = (sum(offers[k][i] for k in ids) for i in range(3))
        if used > units or spent > cash:
            return None
        return dict(ids=sorted(ids), units=used, cost=spent, net=contribution,
                    unused_units=units-used, unused_dollars=cash-spent)

    feasible = [r for s in subsets(offers) if (r := evaluate(s)) is not None]
    feasible.sort(key=lambda r:(-r['net'], r['cost'], r['ids']))
    greedy = {}
    priorities = {'absolute': lambda o: o[2], 'per_unit': lambda o: Fraction(o[2],o[0]),
                  'per_dollar': lambda o: Fraction(o[2],o[1])}
    for label, priority in priorities.items():
        chosen = set()
        for offer in sorted(signed, key=lambda i:(-priority(offers[i]),i)):
            proposal = chosen | {offer} | dependencies.get(offer,set())
            if evaluate(proposal) is not None:
                chosen = proposal
        greedy[label] = evaluate(chosen)
    assert all(r['net'] < feasible[0]['net'] for r in greedy.values())
    assert feasible[0]['net'] > feasible[1]['net']
    return dict(opening_units=units, opening_dollars=cash, feasible=len(feasible),
                feasible_including_empty=True, combinations_checked=2**len(offers),
                best=feasible[0], runner_up=feasible[1], greedy=greedy)


def liquidation():
    cash = 34600 - 8300 - 15900 - 6000
    values = dict(zip([f'A{i}' for i in range(31,40)],
                      [13200,17600,15500,29400,20700,12600,12500,28300,15100]))
    estate = sum(values.values()) + cash
    assert estate % 2 == 0
    share = estate // 2
    rows = []
    for ids in subsets(values):
        cc = set(ids)
        if 'A31' not in cc or 'A32' in cc or len(cc & {'A34','A35'}) != 1:
            continue
        if ('A37' in cc) != ('A38' in cc):
            continue
        assets = sum(values[k] for k in cc)
        paid = max(0, min(cash, share-assets))
        net = assets + paid - share
        assert assets + paid - net == estate - assets - paid + net == share
        rows.append(dict(ccgi_ids=sorted(cc), ccgi_assets=assets, ccgi_cash=paid,
                         pvss_cash=cash-paid, direct=abs(net),
                         payer='CCGI' if net>0 else 'PVSS' if net<0 else None))
    rows.sort(key=lambda row:(row['direct'],row['ccgi_ids']))
    primary = [r for r in rows if 'A33' in r['ccgi_ids']]
    internal = [r for r in rows if not r['direct']]
    assert primary[0]['direct'] < primary[1]['direct'] and len(internal)==1
    return dict(cash=cash,assets=sum(values.values()),estate=estate,share=share,
                combinations_checked=2**len(values),primary_assignments=len(primary),
                fallback_assignments=len(rows),internal_only=len(internal),best=primary[0],
                runner_up=primary[1],fallback=internal[0],next_nearest_fallback=rows[1])


if __name__ == '__main__':
    print(json.dumps({'Q1':release(),'Q4':liquidation()},indent=2))
