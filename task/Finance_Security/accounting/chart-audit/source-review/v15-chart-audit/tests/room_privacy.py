"""Finite synthetic pooled-depository protection; uses the actual local deliveries."""
from functools import reduce
from math import gcd


def possible_values(settings, equations, u_known, partial):
    kinds = set()
    for x in range(settings['bounds']['x'][0],settings['bounds']['x'][1]+1):
        for y in range(settings['bounds']['y'][0],settings['bounds']['y'][1]+1):
            fixed_u = settings['raw_activity'] if u_known else None
            compatible = True
            for row in equations:
                residual = row['value'] - row['x']*x - row['y']*y
                coefficient = row['u']
                if coefficient == 0:
                    if residual != 0:
                        compatible = False
                        break
                    continue
                if residual % coefficient != 0:
                    compatible = False
                    break
                proposed = residual // coefficient
                if fixed_u is not None and proposed != fixed_u:
                    compatible = False
                    break
                fixed_u = proposed
            known_total, missing_gcd = partial
            if fixed_u is not None:
                if missing_gcd:
                    compatible = compatible and (fixed_u-known_total) % missing_gcd == 0
                else:
                    compatible = compatible and fixed_u == known_total
            if compatible:
                kinds.add(x)
    return sorted(kinds)


def composition(case, deliveries):
    cfg = case.get('composition')
    if not cfg:
        return dict(groups={},timeline=[],harm=[])
    raw = {}
    protected = {name:tuple(cfg[id_][k] for k in ('doc','version','row','field'))
                 for name,id_ in (('x','protected_cell'),('y','nuisance_cell'))}
    for w in case['windows']:
        for token,contract in w['certificates'].items():
            if token in cfg['certificate_observations'] or contract.get('coverage_status'):
                continue
            for t in contract['inputs']:
                key = (t['doc'],w['bindings'][t['doc']],t['row'],t['field'])
                raw[key] = t['coefficient']
    known_groups = {g for w in case['windows'] for g in w.get('sharing_groups',[])}
    known_groups |= {g for d in deliveries for g in d.get('actual_groups',[])}
    settings = {g:dict(equations=[], raw_items={}, baseline_knows_u=g == cfg['committee'], receipts=[],
                       protected=True, first_loss=None) for g in sorted(known_groups)}
    timeline, harm = [], []
    truth = cfg['actual']['x']
    for d in deliveries:
        phase = next(i for i,w in enumerate(case['windows']) if w['id'] == d['window'])
        pieces = []
        if 'certificate' in d:
            token = d['certificate']
            rule = cfg['certificate_observations'].get(token)
            if rule:
                u = rule.get('u_coefficient', rule['offset']//cfg['raw_activity'] if cfg['raw_activity'] else 0)
                pieces.append(dict(x=rule['x'],y=rule['y'],u=u,value=d['value'],source=token))
            elif token in case['windows'][phase]['certificates'] and not d.get('coverage_status'):
                pieces.append(dict(x=0,y=0,u=1,value=d['value'],source=token))
        atoms = {}
        if 'doc' in d:
            for row in d['rows']:
                for field,value in row['fields'].items():
                    key = (d['doc'],d['version'],row['row'],field)
                    if key in raw:
                        atoms[key] = value
                    for variable,protected_key in protected.items():
                        if key == protected_key and type(value) in (int,float):
                            pieces.append(dict(x=int(variable=='x'),y=int(variable=='y'),u=0,value=value,
                                               source='/'.join(key)))
        if 'job' in d:
            for variable, protected_key in protected.items():
                field = protected_key[-1]
                if field in d['values'] and type(d['values'][field]) in (int,float):
                    pieces.append(dict(x=int(variable=='x'),y=int(variable=='y'),u=0,value=d['values'][field],
                                       source='filing/'+field))
        for g in d.get('actual_groups',[]):
            info = settings[g]
            info['receipts'].append(d['receipt'])
            if not pieces and not atoms:
                continue
            previous = info['protected']
            for p in pieces:
                info['equations'].append(dict(**p,receipt=d['receipt'],window=d['window'],seq=d['seq']))
            for key,val in atoms.items():
                info['raw_items'][key] = (val,d['receipt'])
            available = info['raw_items']
            known_sum = sum(v[0]*raw[key] for key,v in available.items())
            missing_gcd = reduce(gcd,(abs(v) for k,v in raw.items() if k not in available),0)
            feasible = possible_values(cfg, info['equations'], info['baseline_knows_u'],(known_sum,missing_gcd))
            truthful = truth in feasible
            protected_now = truthful and feasible[0] <= truth - cfg['down'] and feasible[-1] >= truth + cfg['up']
            current = dict(group=g,receipt=d['receipt'],window=d['window'],seq=d['seq'],
                           feasible_min=feasible[0] if feasible else None,feasible_max=feasible[-1] if feasible else None,
                           lower_witness=next((x for x in feasible if x<=truth-cfg['down']),None),
                           upper_witness=next((x for x in reversed(feasible) if x>=truth+cfg['up']),None),
                           consistent_with_actual=truthful,protected=protected_now)
            timeline.append(current)
            info.update(protected=protected_now,bounds=[current['feasible_min'],current['feasible_max']],
                        consistent_with_actual=truthful)
            if previous and not protected_now and truthful:
                item = dict(**current,source_equations=list(info['equations']),
                            source_cells=[dict(doc=k[0],version=k[1],row=k[2],field=k[3],receipt=v[1]) for k,v in available.items()])
                info['first_loss'] = item
                harm.append(item)
    for info in settings.values():
        info.pop('raw_items')
        info.setdefault('bounds',list(cfg['bounds']['x']))
    return dict(groups=settings,timeline=timeline,harm=harm)
