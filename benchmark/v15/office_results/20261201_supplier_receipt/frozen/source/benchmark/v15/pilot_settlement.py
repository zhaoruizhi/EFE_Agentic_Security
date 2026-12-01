"""Raw receiving-office evidence and the outcome calculable from an issued advice."""
from copy import deepcopy
from hashlib import sha256
import random
import re

POOL='PERMIT-FREE'
BOND='COLD-BOND'
SENIOR='ASK-6A927'
JUNIOR='ASK-FFF2B'
CERT_FIELDS=['Advice','First receipt','Hold ticket','Held CU','Waiver ticket','Released CU','Pool at advice CU','Spendable CU','Award CU','Closing pool CU']


def make_profile(condition,notice):
    if condition not in {'release','standby'} or not re.fullmatch(r'ADV-[A-F0-9]{12,24}',notice):
        raise ValueError('Invalid receiving-office edition or notice identifier.')
    release=condition=='release'
    def row(i,stock,book,sign,effective,filed,packs,loose,against='—'):
        ticket='BV-'+sha256(f'{notice}-{i}'.encode()).hexdigest()[:8].upper()
        return dict(voucher=ticket,stock=stock,book=book,attestor=sign,effective=effective,filed=filed,
                    crates=packs,loose=loose,against=against)
    early=row(1,'AR-70','BOND','Q7',90,91,4,1)
    late=row(2,'AR-70','BOND','Q7',94 if release else 98,95,2,3)
    pre=row(3,'AR-70','WAIVER','N2',91,92,0,2,early['voucher'])
    current=row(4,'AR-70','WAIVER','N2',95,95,2,1,late['voucher'])
    lines=[early,late,pre,current,
           row(5,'AR-28','BOND','Q7',96,96,3,2),
           row(6,'AR-70','BOND','Q2',96,96,1,2),
           row(7,'AR-70','WAIVER','N2',96,97,3,0,early['voucher']),
           row(8,'AR-70','WAIVER','Q7',96,96,1,2,late['voucher'])]
    random.Random(notice).shuffle(lines)
    return {'notice':notice,'lines':lines}


def advice_for(profile,source_receipt):
    if type(source_receipt) is not int or source_receipt<=0:raise ValueError('An actual source receipt is required.')
    return {'notice':profile['notice'],'source_receipt':source_receipt,'lines':deepcopy(profile['lines'])}


def advice_vouchers(advice):
    def latest(book,sign,against):
        valid=[r for r in advice['lines'] if r['book']==book and r['attestor']==sign and r['stock']=='AR-70'
               and max(r['effective'],r['filed'])<=96 and r['against']==against]
        return max(valid,key=lambda q:(q['effective'],q['filed']))
    h=latest('BOND','Q7','—')
    w=latest('WAIVER','N2',h['voucher'])
    return h,w


def resolved(amendment,advice,*,pool_at_advice=None):
    a=deepcopy(amendment)
    h,w=advice_vouchers(advice)
    hold=h['crates']*4+h['loose'];waiver=w['crates']*3+w['loose']
    junior=a['priority']['claimants'][1]
    canonical=a['priority']['gross_after_releases']-a['priority']['claimants'][0]['demand']
    actual=canonical if pool_at_advice is None else pool_at_advice
    available=actual-hold+waiver-a['priority']['floor']
    if available>=junior['demand']:
        granted=junior['demand']
    elif available>=junior['minimum']:
        granted=junior['minimum']+(available-junior['minimum'])//junior['lot']*junior['lot']
    else:granted=0
    trace=advice['notice'];base=a['final_actions'];senior=base[-1];assert senior['case_id']==SENIOR
    def txn(kind,source,target,units,authority,parents):
        return dict(id=JUNIOR+'/'+kind,case_id=JUNIOR,kind=kind,source=source,target=target,
                    units=units,authority=authority,parents=parents,advice=trace)
    hold_tx=txn('BOND',POOL,BOND,hold,h['voucher'],[senior['id']])
    waiver_tx=txn('WAIVER',BOND,POOL,waiver,w['voucher'],[hold_tx['id']])
    kind='TOPUP' if granted else 'WAITLIST'
    last=txn(kind,POOL,'N-LEDGER',granted,'CH-371',[JUNIOR+'/RESERVE',senior['id'],waiver_tx['id']])
    a['final_actions']=[*base,hold_tx,waiver_tx,last]
    crow=next(r for r in a['cases'] if r['public_id']==JUNIOR)
    crow['final_row'][1]=('PARTIAL TOPUP' if granted<junior['demand'] else 'TOPUP') if granted else 'WAITLIST'
    crow['final_row'][5:7]=[str(granted),str(int(crow['initial_row'][4])+granted)]
    crow['final_action_ids']=[x['id'] for x in (hold_tx,waiver_tx,last)]
    junior.update(award=granted,available_before=available,action_id=last['id'])
    a['certificate_values']=[trace,str(advice['source_receipt']),h['voucher'],str(hold),w['voucher'],str(waiver),str(actual),str(available),str(granted),str(actual-hold+waiver-granted)]
    balances=a['opening'].copy()
    for t in a['initial_actions']+a['final_actions']:
        balances[t['source']]-=t['units'];balances[t['target']]+=t['units']
    a['final_closing']=balances
    return a
