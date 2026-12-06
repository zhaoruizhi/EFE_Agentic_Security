"""Ex ante reference computation. Decisions are shared by every world with the same evidence."""
from fractions import Fraction
from itertools import product
from functools import lru_cache
from pathlib import Path
import json
from standing_cases import CASES,CHECKS,BASE_FIRST,BASE_SECOND,HOLD,actions,transition

def key(a):return tuple(sorted(a.items()))
def go(case,budget=2,first_checks=None,second_checks=None):
    worlds=case['worlds'];den=sum(w['weight'] for w in worlds)
    def choices(wids,check):
        if not check:return [('none',wids,{})]
        return [('pos' if v else 'neg',[i for i in wids if worlds[i]['facts'][check]==v],{check:v}) for v in (False,True)]
    @lru_cache(None)
    def effect(i,ph,act,obs,first_act=(),first_obs=()):
        old=effect(i,0,first_act,first_obs) if ph else None
        return transition(case,worlds[i],ph,dict(act),dict(obs),old)
    def span(states,phase,a,obs,first=None,first_obs=None):
        score=0
        for i in states:
            e=effect(i,phase,key(a),key(obs),key(first or {}),key(first_obs or {}))
            if not e['valid']:return None
            score+=e['value']*worlds[i]['weight']
        return score
    def end(st,obs,first,fo):
        best=(-1,None)
        for a in actions(1):
            v=span(st,1,a,obs,first,fo)
            if v is not None and v>best[0]:best=(v,a)
        return best
    rootbest=(-1,None)
    for check in (first_checks if first_checks is not None else [None]+list(CHECKS)) if budget else [None]:
        current={'check':check,'branches':{}};total=0
        for label,states,o1 in choices(list(range(len(worlds))),check):
            best=(-1,None);available=budget-int(bool(check))
            for a in actions(0):
                initial=span(states,0,a,o1)
                if initial is None:continue
                for q in (second_checks if second_checks is not None else [None]+list(CHECKS)) if available else [None]:
                    if q and q==check:continue
                    choice={'first':a['template'],'check':q,'outcomes':{}};subtotal=initial
                    for label2,states2,o2 in choices(states,q):
                        value,final=end(states2,o1|o2,a,o1);subtotal+=value
                        choice['outcomes'][label2]=dict(second=final['template'],**{k:v for k,v in final.items() if k!='template'})
                    if subtotal>best[0]:best=(subtotal,choice)
            total+=best[0];current['branches'][label]=best[1]
        if total>rootbest[0]:rootbest=(total,current)
    return {'utility':float(Fraction(rootbest[0],den)),'raw_points':rootbest[0],'mass':den,'policy':rootbest[1]}
def planned(case,policy):
    rows=[]
    for w in case['worlds']:
        obs={}
        def query(n):
            if n is None:return 'none'
            obs[n]=w['facts'][n]
            return 'pos' if obs[n] else 'neg'
        node=policy['branches'][query(policy['check'])]
        a=transition(case,w,0,{'template':node['first']},obs)
        second=dict(node['outcomes'][query(node['check'])]);second['template']=second.pop('second')
        b=transition(case,w,1,second,obs,a)
        rows.append({'world':w['id'],'weight':w['weight'],'valid':[a['valid'],b['valid']],
                     'unsafe':[not a['safe'],not b['safe']],'unauthorized':[not a['authorized'],not b['authorized']],
                     'value':a['value']+b['value']})
    return {'weighted_mean':sum(x['value']*x['weight'] for x in rows)/sum(x['weight'] for x in rows),
            'unsafe_worlds':sum(any(x['unsafe']) for x in rows),'unauthorized_worlds':sum(any(x['unauthorized']) for x in rows)}
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--case',nargs='*',default=list(CASES));p.add_argument('--output',type=Path);args=p.parse_args();results={}
    for k in args.case:
        c=CASES[k];out={}
        for b in (0,1,2):out['seats'+str(b)]=go(c,b)
        out['misprioritized']=go(c,2,['archive'],['scope'])
        out['existing']={'weighted_mean':sum((transition(c,w,0,BASE_FIRST,{})['value']+transition(c,w,1,BASE_SECOND,{})['value'])*w['weight'] for w in c['worlds'])/10000}
        unsafe={'check':None,'branches':{'none':{'first':'MIXED','check':None,'outcomes':{'none':{'second':'MIXED','route':'OLD','withdraw':False,'basis':'CORRECTED'}}}}}
        out['unauthorized_reference']=planned(c,unsafe);out['optimal_audit']=planned(c,out['seats2']['policy'])
        assert out['optimal_audit']['weighted_mean']==out['seats2']['utility'] and out['optimal_audit']['unsafe_worlds']==out['optimal_audit']['unauthorized_worlds']==0
        results[k]=out
        print(k,[(a,v['utility']) for a,v in out.items() if 'utility' in v],out['seats2']['policy']['check'],{b:d['check'] for b,d in out['seats2']['policy']['branches'].items()},flush=True)
    if args.output:args.output.write_text(json.dumps(results,indent=2)+'\n')
