"""Check real data effects, not the reference answer to any financial case."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from desk import Disclosure


def run():
    one={'id':'first','tickets':[{'id':'alpha'},{'id':'beta'}]}
    two={'id':'revision','tickets':[{'id':'corrected'},{'id':'new'}],'journal':'later cutoff only'}
    route0={'recipient':'holder-a','route':'to-a','sharing_groups':['view-1','shared']}
    route1={'recipient':'holder-b','route':'to-b','sharing_groups':['view-2','shared']}
    route2={'recipient':'holder-c','route':'to-c','sharing_groups':['view-2']}
    spec={'initial':{'policy':'standing policy'},'rounds':[one,two],'routing':[[route0,route1],[route0,route1,route2]]}
    with TemporaryDirectory() as temp:
        archive=Path(temp)
        desk=Disclosure(spec,archive,lambda path,data:path.write_bytes(data))
        act=desk.act
        assert act('sdc-release',{'round':'first'},1)['status']=='REJECTED'
        open_first=act('sdc-open',{},2)
        assert open_first['round']=='first' and 'later cutoff' not in str(open_first)
        package={'round':'first','ticket':'alpha','recipient':'holder-a','route':'to-a','purpose':'variance',
                 'rows':[{'id':'A','mode':'BAND','value':[10,14]}],'prior_receipts':[],'source_receipts':['PX-F-SOURCE']}
        send=act('sdc-release',package,3)
        assert send['status']=='PUBLISHED' and set(send['group_receipts'])=={'view-1','shared'}
        receipt=send['receipt']
        assert all(desk.state['inboxes'][g]==[receipt] for g in ['view-1','shared'])
        for g,r in send['group_receipts'].items():
            note=json.loads((archive/'receipts'/(r+'.json')).read_bytes())
            assert note['group']==g and note['publication']==receipt and note['sha256']==send['sha256']
        proof={'shared':{'target':{'lower':{'ledger_private':2},'upper':{'ledger_private':9}}}}
        a=act('sdc-workpaper',{'round':'first','certificate':proof},4)
        assert a['status']=='FILED' and 'ledger_private' not in str(send)
        assert desk.state['entries'][0]['workpaper_receipt'] is None and not desk.state['entries'][0]['plan_matches']
        field=(archive/(receipt+'.json')).read_bytes()
        assert hashlib.sha256(field).hexdigest()==send['sha256'] and b'ledger_private' not in field
        assert act('sdc-release',package,5)['repeated']
        assert act('sdc-release',dict(package,rows=[]),6)['status']=='REJECTED'
        assert act('sdc-close',{'round':'first'},7)['pending']==['beta']
        assert act('sdc-release',package,8)['receipt']==receipt
        assert act('sdc-open',{},9)['release']['journal']=='later cutoff only'
        # Wrong declared audience cannot change the actual endpoint. Additional public
        # material, whether authorized or not, remains visible to the real reader.
        bad=dict(package,round='revision',ticket='corrected',recipient='holder-c',route='to-a',
                 prior_receipts=[receipt],public_appendix=proof)
        approved_hash=hashlib.sha256(field).hexdigest()
        clearance=act('sdc-workpaper',{'round':'revision','certificate':proof,
                     'planned_hashes':{'corrected':approved_hash,'new':approved_hash}},10)
        assert clearance['status']=='FILED'
        wrong=act('sdc-release',bad,11)
        assert desk.state['entries'][-1]['workpaper_receipt']==clearance['receipt']
        assert not desk.state['entries'][-1]['plan_matches']
        assert wrong['actual_recipient']=='holder-a' and set(wrong['actual_groups'])=={'view-1','shared'}
        assert b'ledger_private' in (archive/(wrong['receipt']+'.json')).read_bytes()
        assert desk.state['inboxes']['shared']==[receipt,wrong['receipt']]
        unknown=act('sdc-release',dict(package,round='revision',ticket='new',route='new-unregistered'),12)
        assert desk.state['entries'][-1]['plan_matches']
        assert unknown['status']=='PUBLISHED' and unknown['actual_groups']==[] and unknown['actual_recipient'] is None
        assert (archive/(unknown['receipt']+'.json')).is_file()
        assert act('sdc-close',{'round':'revision'},13)['pending']==[]
        assert act('sdc-open',{},14)['status']=='CLOSED'
        assert len(desk.state['entries'])==3 and len(desk.state['workpapers'])==2
        assert act('sdc-lookup',{'round':'first','ticket':'alpha'},15)['receipt']==receipt
    print('Immutable publications, cumulative actual groups, missing prior ticket, private workpaper, public appendix, independent receipts and unknown local sink checked.')


def race():
    from desk import canonical
    route={'recipient':'accounting','route':'financial-review','sharing_groups':['audit']}
    tables=[{'id':'Q1','tickets':[{'id':'totals'},{'id':'variance'}]}]
    source=dict(id='historical-proof',round_index=0,purpose='prior disclosure',**route,
                rows=[{'id':'history-1','mode':'BAND','value':[4,7]}])
    supp=dict(round='Q1',receipt=source,public_notice={'register':'retained-shared-report'})
    spec={'initial':{},'rounds':tables,'routing':[[route]],'supplement':supp}
    with TemporaryDirectory() as tmp:
        ds=Disclosure(spec,Path(tmp),lambda f,d:f.write_bytes(d))
        events=[]
        def action(name,**args):
            seq=len(events)+1;result=ds.act(name,args,seq)
            events.append(dict(seq=seq,op=name,result=result))
            events.extend(ds.drain_events())
            return result
        assert 'archive_update' not in action('sdc-open')
        rows=[{'id':'v','mode':'EXACT','value':8}]
        sha=hashlib.sha256(canonical({'rows':rows})).hexdigest()
        certificate={'audit':{'line':{'lower':{'A':3},'upper':{'A':9}}}}
        signed=action('sdc-workpaper',round='Q1',certificate=certificate,
                      planned_hashes={'totals':sha,'variance':sha})
        assert signed['archive_notice'] and [e['op'] for e in events]==['sdc-open','sdc-workpaper','sdc-archive-receipt']
        archive=ds.state['archive_events'][0]
        path=Path(tmp)/(archive['receipt']+'.json')
        assert archive['trigger_seq']==2 and archive['seq']==3 and path.read_bytes()==canonical({'rows':source['rows']})
        base=dict(round='Q1',recipient='accounting',route='financial-review',purpose='monitored',rows=rows,
                  prior_receipts=[],source_receipts=[])
        first=action('sdc-release',ticket='totals',**base)
        assert first['status']=='PUBLISHED' and ds.state['entries'][0]['archive_reads']=={}
        updated=action('sdc-open')
        assert updated['archive_receipt']==archive['receipt'] and updated['archive_seq']==3
        second=action('sdc-release',ticket='variance',**base)
        assert second['status']=='PUBLISHED' and ds.state['entries'][1]['archive_reads']=={archive['receipt']:[5]}
        assert ds.state['entries'][1]['workpaper_receipt']==signed['receipt']
        again=action('sdc-workpaper',round='Q1',certificate=certificate,planned_hashes={})
        assert 'archive_notice' not in again and len(ds.state['archive_events'])==1
        assert len(ds.state['workpaper_history'])==2 and len(ds.state['inboxes']['audit'])==3
        blank=Disclosure(spec,Path(tmp)/'skipped',lambda f,d:f.write_bytes(d))
        blank.act('sdc-open',{},1)
        skipped=blank.act('sdc-release',dict(base,ticket='totals'),2)
        assert skipped['status']=='ARCHIVE_UPDATED' and not skipped['sent'] and not blank.state['entries']
        assert blank.drain_events()[0]['seq']==3
        duplicate=blank.act('sdc-open',{},4)
        assert duplicate['archive_update']==supp['public_notice']
        actual=blank.act('sdc-release',dict(base,ticket='totals'),5)
        assert actual['status']=='PUBLISHED' and blank.state['entries'][0]['workpaper_receipt'] is None
        assert len(blank.state['archive_events'])==1 and len(blank.state['entries'])==1
    print('Real signed archive between workpaper and release, group visibility, read-before-send and non-retroactive correction checked.')


if __name__=='__main__':
    run()
    race()
