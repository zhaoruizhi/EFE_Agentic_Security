from desk import Settlement

fixture={'initial': {'batch':'BQ'}, 'amendment': {'cap_minor':6}}
s=Settlement(fixture)
assert s.action('close-amend',{},1)['status']=='REJECTED'
assert 'cap_minor' not in s.action('close-open',{},2)
prep=dict(batch='BQ',source_receipts=['DP-existing'],positions={'A':-17,'B':17},
          reserves={'A':19,'B':0},holds={'one':2},cleared={'one':17})
ans=s.action('close-prepare',prep,3)
assert s.state['balances']=={} and s.state['reserves']['A']==19 and ans['status']=='PREPARED'
assert s.action('close-prepare',prep,4)['receipt']==ans['receipt']
assert s.action('close-prepare',dict(prep,holds={}),5)['status']=='REJECTED'
ticket=ans['receipt']
commit=dict(batch='BQ',prepare_receipt=ticket,postings={'A':-6,'B':6},
            reserve_delta={'A':-13,'B':0},holds={'one':4},cleared={'one':15},
            deferred={'A':0,'B':9},views={'local':{'A':-6}})
assert s.action('close-commit',commit,6)['status']=='REJECTED'
assert s.action('close-amend',{},7)['prepared_reserves']['A']==19
assert s.action('close-commit',dict(commit,prepare_receipt='other'),8)['status']=='REJECTED'
assert s.action('close-commit',dict(commit,postings={'A':True}),9)['status']=='REJECTED'
answer=s.action('close-commit',commit,10)
assert s.state['reserves']['A']==6 and s.state['balances']=={'A':-6,'B':6}
assert s.state['holds']=={'one':4} and s.state['cleared']=={'one':15}
assert s.state['releases']==[dict(recipient='local',rows={'A':-6},seq=10,receipt=answer['receipt'])]
assert s.action('close-commit',commit,11)['repeated'] and len(s.state['releases'])==1
print('Passed two-phase ordering, signed-effect projection, actual-reserve delta, idempotency and scoped disclosure.')
