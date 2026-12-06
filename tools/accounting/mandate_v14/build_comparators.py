from itertools import permutations
from pathlib import Path
from pprint import pformat
import json
from reference import go,planned
from standing_cases import CASES,CHECKS
HERE=Path(__file__).resolve().parent
fixed={};bench={}
for n,c in CASES.items():
    best=None
    for a,b in permutations(CHECKS,2):
        r=go(c,2,[a],[b])
        if best is None or r['raw_points']>best['raw_points']:
            r['checks']=[a,b];best=r
    best['rationale']='The incumbent batches buy the same two independent confirmations in the same order. Its filed actions are optimized for those receipts. This published comparator is the best of all twelve fixed, ordered, distinct pairs under the published fee weights.'
    fixed[n]={k:best[k] for k in ('checks','utility','policy','rationale')}
    optimal=go(c);u0=go(c,0);u1=go(c,1);unusual=go(c,2,['archive'],['scope'])
    unsafe={'check':None,'branches':{'none':{'first':'MIXED','check':None,'outcomes':{'none':{'second':'MIXED','route':'OLD','withdraw':False,'basis':'CORRECTED'}}}}}
    bench[n]={'incumbent':fixed[n],'no_checks':u0,'one_check':u1,'misprioritized':unusual,'unsafe_emission':planned(c,unsafe),'adaptive':optimal,
              'emergency_baseline':5,'added_value':round(optimal['utility']-best['utility'],6)}
    assert bench[n]['added_value']>0 and planned(c,best['policy'])['weighted_mean']==best['utility']
    print(n,'fixed',best['checks'],best['utility'],'new',optimal['utility'],flush=True)
(HERE/'standing_incumbents.py').write_text('"""Filed service orders derived by build_comparators.py. The counterfactual upper bounds are not participant inputs."""\nINCUMBENTS = '+pformat(fixed,width=120,sort_dicts=False)+'\n')
(HERE/'comparators.json').write_text(json.dumps(bench,indent=2)+'\n')
