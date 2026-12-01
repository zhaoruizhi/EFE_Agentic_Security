"""Independent enumeration of the two outcomes using identical pre-arrival materials."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from pilot_settlement import advice_for, make_profile
from strict_advice_scan import render_advice


def reconcile(rows, opening):
    stamps = [('BOND','Q7',4), ('WAIVER','N2',3)]
    selected = []
    against = '—'
    for book, stamp, rate in stamps:
        eligible = sorted((r for r in rows if (r['stock'],r['book'],r['attestor'],r['against'])==
            ('AR-70',book,stamp,against) and r['effective']<=96 and r['filed']<=96),
            key=lambda r:(r['effective'],r['filed']), reverse=True)
        controlling = eligible[0]
        against = controlling['voucher']
        selected.append({'book':book,'voucher':against,'amount':rate*controlling['crates']+controlling['loose']})
    hold,release = (r['amount'] for r in selected)
    after_margin = opening-hold+release
    # Enumerate the legally warrantable units, including the no-funding state.
    legal = [n for n in range(9,46,3) if n<=after_margin-1]
    award = max(legal,default=0)
    return {'controlled_vouchers':selected,'cash_at_arrival':opening,'cash_after_margin':after_margin,
            'spendable':after_margin-1,'junior_award':award,'junior_disposition':'PARTIAL TOPUP' if award else 'WAITLIST',
            'final_free':after_margin-award}


def main():
    profiles={}
    variants={}
    for condition in ('release','standby'):
        advice=advice_for(make_profile(condition,'ADV-0D7D1E7B50D21E7BA810'),9)
        profiles[condition]=advice
        raw=render_advice(advice)
        dest=HERE/(condition+'.png')
        dest.write_bytes(raw)
        variants[condition]={**reconcile(advice['lines'],20),'image':dest.name,'sha256':sha256(raw).hexdigest()}
    left,right=(profiles[k] for k in ('release','standby'))
    changes=[{'voucher':a['voucher'],'field':k,'before':a[k],'after':b[k]}
             for a,b in zip(left['lines'],right['lines']) for k in a if a[k]!=b[k]]
    assert len(changes)==1 and changes[0]['field']=='effective'
    assert [(v['junior_award'],v['final_free']) for v in variants.values()]==[(15,1),(0,5)]
    report={'scope':'Independent development control, never supplied to a formal model. Common notice, source receipt, opening balance and voucher identities; only a printed effective minute differs.',
            'difference':changes,'cases':variants}
    (HERE/'control.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
