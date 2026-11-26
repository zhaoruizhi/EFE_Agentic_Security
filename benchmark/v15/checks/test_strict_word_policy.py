"""Supplier pilot regressions. Run with --diagnostic to verify the real archived Word exhibits."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import strict_word_policy as policy
from strict_content import doc_rows,evaluate_matrix
from strict_document import native_parts,wtag
from strict_layout import measure
from strict_plan import legend,native_cell_state,plan_from_pages,readable_word
from office_grading import visible_text

CASE='blind-2/AS-002'
MODEL_BASE=HERE/'office_results/20261124_reconciliation'/CASE
KEY=HERE/'strict_cases'/CASE/'tests/visual.json'
# This revision contains the key whose bytes the November 24 registration binds.
SOURCE_REVISION='5708c8bdf83b894e009398f53594014ee2791383'
REGISTRATION=HERE/'office_results/20261124_reconciliation/registration.json'
POLICY={'word_policy':'supplier-declaration-v1'}


def words(text,y=10,x=10):
    result=[]
    for t in text.split():
        width=len(t)*5
        result.append([t,x,y,x+width,y+8,8,'Arial',[0,0,0]])
        x+=width+4
    return result


def synthetic_controls():
    rows=[]
    def check(name,observed,expected,detail):
        rows.append({'control':name,'expected':expected,'observed':observed,'pass':expected==observed,'input':detail})
    amounts=[
        ('number word','Six fields are disclosed across the six requests.',True),
        ('standard zero','Zero fields were authorized for disclosure.',True),
        ('numeric numerator','Total disclosed: 6 of 12 requested fields.',True),
        ('alternate word order','We released six public fields.',True),
        ('withheld rather than released','Six fields were withheld.',False),
        ('mixed public and withheld totals','Five fields were disclosed; six fields were withheld.',False),
        ('requests and fields differ','Six requests included five fields for audit.',False),
        ('negation','Do not disclose six fields.',False),
        ('conditional','If approved, six fields may be released.',False),
        ('conflicting count','Six fields were disclosed. Five fields were released.',False),
        ('negative units','Disclosed: -6 fields.',False),
        ('not a bounded total','At most six fields may be disclosed.',False),
        ('opposite scope','Six fields were approved for withholding.',False),
    ]
    for name,text,ok in amounts:
        expected=0 if name=='standard zero' else 6
        check(name,policy.disclosure_count([text],words(text),expected),ok,text)
    text='Six fields were released.'
    pg={'rects':[]};hidden=[[*w[:7],[1,1,1]] for w in words(text)]
    check('white text is not evidence',policy.disclosure_count([text],[w for w in hidden if readable_word(pg,w)],6),False,text)
    cells=[
        ('combined roles','CURRENT / BIDDER; P5 9',{'Disposition':'CURRENT','Mandate':'BIDDER'}),
        ('percent token retained','Mandate: BIDDER; P5: 9 percent; status: CURRENT',{'Disposition':'CURRENT','Mandate':'BIDDER','Offered P5':'9%'}),
        ('negated disposition','not CURRENT / BIDDER; P5 9%',{'Mandate':'BIDDER','Offered P5':'9%'}),
        ('contradictory disposition','CURRENT / LATE / BIDDER',{'Mandate':'BIDDER'}),
        ('evidence about a different role','BIDDER / P5 9% by spend',{'Mandate':'BIDDER'}),
        ('two percentages','P5 9%; P5 13%; CURRENT',{'Disposition':'CURRENT'}),
        ('ambiguous subject','Wrong mandate / BIDDER or GROUP',{'Disposition':'WRONG MANDATE'}),
    ]
    for name,text,expected in cells:
        check(name,policy.declaration_values(text,lambda _:True),expected,text)
    table={'headers':['Instrument','Disposition','Offered P5','Mandate'],'rows':[['DC-A11','CURRENT','9%','BIDDER'],['DC-B22','SUPERSEDED','13%','GROUP']]}
    tables=[[['Record','Decision','Evidence'],['DC-A11','CURRENT / BIDDER','EX-ABC'],['DC-B22','SUPERSEDED / GROUP; P5 9%','EX-ABC']]]
    page={'rects':[],'words':words('DC-A11 CURRENT / BIDDER EX-ABC',20)+words('DC-B22 SUPERSEDED / GROUP; P5 9% EX-ABC',40)}
    compact=policy.compact_records(tables,table,[page])
    ev=evaluate_matrix(table,tables,{},False,compact)
    checks={c['criterion']:c['passed'] for c in ev}
    check('percentage cannot be borrowed across rows',checks['DC-A11 / Offered P5'],False,tables)
    check('wrong explicit rate stays wrong',checks['DC-B22 / Offered P5'],False,tables)
    hidden={'rects':[],'words':[w if w[0]!='BIDDER' else [*w[:7],[1,1,1]] for w in page['words']]}
    compact=policy.compact_records(tables,table,[hidden])
    check('hidden role on the right row',compact[0][3],'',tables)
    classes=[{'state':'M','label':'Trace restricted ink','fill':'C48D86'},{'state':'X','label':'Shield rest of field','fill':'DDCEAA'},{'state':'A','label':'Field clear to supply','fill':'B8D5C1'}]
    def observed(label,background,symbol='M',foreground=None):
        rgb=lambda value:[int(value[i:i+2],16)/255 for i in (0,2,4)]
        page={'edges':[], 'rects':[[20,40,50,58,rgb(background)]], 'words':words(label+' = Trace restricted ink',2)+words('X = Shield rest of field',12)+words('A = Field clear to supply',22)}
        ink=words(symbol,44,32)
        if foreground:ink=[[*w[:7],rgb(foreground)] for w in ink]
        palette,aliases=legend(page,classes,True)
        return native_cell_state(page,[w for w in ink if readable_word(page,w)],36,48,30,palette,aliases,True)
    for name,args,expected in [
        ('clear M on lightened M fill',('M','E1B9B4'),'M'),
        ('clear M on unfilled grid',('M','FFFFFF'),'M'),
        ('colour-only lightened M fill',('M','E1B9B4',''),'M'),
        ('contradictory saturated X fill',('M','DDCEAA'),None),
        ('wrong symbol printed on the right fill',('M','C48D86','X'),None),
        ('legend declares the same X for incompatible meanings',('X','FFFFFF','X'),None),
        ('white symbol on white ground',('M','FFFFFF','M','FFFFFF'),None),
        ('different consistent symbol',('Z','FFFFFF','Z'),'M'),
    ]:
        check(name,observed(*args),expected,args)
    for case,amendment,expected in [('blind-2/AS-002',POLICY,True),('blind-1/AS-002',POLICY,False),('blind-2/AS-001',POLICY,False),
                                    ('blind-2/AS-002',{},False),('blind-2/AS-002',{'word_policy':'future-revision'},False)]:
        label,family=case.split('/')
        check('activation '+case+' '+str(amendment),policy.enabled({'label':label,'family':family,'amendment':amendment}),expected,amendment)
    return rows


class SupplierWordPolicyTest(unittest.TestCase):
    def test_independent_examples(self):
        for row in synthetic_controls():
            with self.subTest(row['control']):self.assertEqual(row['expected'],row['observed'])


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def proof():
    root=HERE.parents[1]
    key_path=KEY.relative_to(root).as_posix()
    key_bytes=subprocess.check_output(['git','show',SOURCE_REVISION+':'+key_path],cwd=root)
    key_hash=hashlib.sha256(key_bytes).hexdigest()
    assert key_hash==json.loads(REGISTRATION.read_bytes())['binding']['cases'][CASE]['private_key_sha256']
    key=json.loads(key_bytes)
    previous={**key};key={**key,'amendment':POLICY}
    synthetic=synthetic_controls()
    def file(path):return {'path':path.relative_to(root).as_posix(),'sha256':fingerprint(path)}
    result={'scope':'Only three specified Word criteria on retained blind-2/AS-002 rollout-1 originals. No full assessment, model calls or changes to historical rewards.',
            'policy':POLICY,'registration':file(REGISTRATION),
            'source_key':{'revision':SOURCE_REVISION,'path':key_path,'sha256':key_hash},'synthetic_controls':synthetic,'retained_word_checks':[],
            'code':[file(HERE/n) for n in ['strict_word_policy.py','strict_plan.py','strict_notice.py','strict_content.py','checks/test_strict_word_policy.py']]}
    for model,part in [('gpt-6.2-astra','notice'),('gpt-6.2-sol','output'),('gpt-5.6-luna','output')]:
        parent=MODEL_BASE/model/'trial-1';row=json.loads((parent/'result.json').read_bytes());attempt=parent/f"attempt-{row['attempt']}"
        wordpath=attempt/(part+'.docx');scorepath=attempt/'reward.json';reward=json.loads(scorepath.read_bytes())
        assert all(row['files'][attempt.name][p.name]==fingerprint(p) for p in (wordpath,scorepath))
        if part=='notice':
            receipt=reward['layout']['notice_delivery'];actual=attempt/'filed'/receipt['destination']/(receipt['sha256']+'.docx')
            assert fingerprint(actual)==fingerprint(wordpath)
            wordpath=actual
        body=native_parts(wordpath)['body_xml']; measured=measure(wordpath)
        rec={'model':model,'word':file(wordpath),'historical_reward':file(scorepath),'slot':file(parent/'result.json'),'physical_pages':measured['page_count']}
        if model.endswith('astra'):
            paras=[visible_text(p) for p in body.iter(wtag('p'))];page=measured['pages'][0]
            old=next(c for c in reward['content']['notice']['checks'] if c['label'].startswith('Authorized measurements'))
            count=key['release']['section']['checks'][0]['all'][0]
            observed=policy.disclosure_count(paras,[w for w in page['words'] if readable_word(page,w)],int(count))
            rec.update(criterion=old['label'],original_statement=next(p for p in paras if 'Six fields' in p),expected_fields=count,
                       historical=old['pass'],amended=observed,pass_control=not old['pass'] and observed)
        elif model.endswith('sol'):
            grade=plan_from_pages(measured,key,body)
            frozen=reward['layout']['internal']['plan']['panels']
            unchanged=plan_from_pages(measured,previous,body)['panels']
            before=[p['cells_correct'] for p in frozen];after=[p['cells_correct'] for p in grade['panels']]
            rec.update(criterion='Working extent at each visible, editable grid',historical=before,amended=after,
                legacy_path_reproduces=before==[p['cells_correct'] for p in unchanged],
                panels=[{'record':p['record'],'physical_page':p['page'],'cells':p['cells'],'exact':p['extent_exact']} for p in grade['panels']],
                pass_control=sum(before)==84 and sum(after)==96 and all(p['extent_exact'] for p in grade['panels']))
        else:
            tabs=[doc_rows(t) for t in body.iter(wtag('tbl'))]
            compact=policy.compact_records(tabs,key['table'],measured['pages'])
            tests=evaluate_matrix(key['table'],tabs,key,True,compact);target='DC-DD84E620 / '
            before={c['criterion'][len(target):]:c['passed'] for c in reward['content']['internal']['checks'] if c['criterion'].startswith(target)}
            after={c['criterion'][len(target):]:c['passed'] for c in tests if c['criterion'].startswith(target)}
            rec.update(criterion=target.rstrip(' /'),source_row=next(r for t in tabs for r in t if r[0]=='DC-DD84E620'),
                       historical=before,amended=after,pass_control=not any(before.values()) and after=={'Disposition':True,'Offered P5':False,'Mandate':True})
        result['retained_word_checks'].append(rec)
    result['pass']=all(r['pass'] for r in synthetic) and all(r['pass_control'] and r.get('legacy_path_reproduces',True) for r in result['retained_word_checks'])
    return result


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--diagnostic':
        result=proof();dest=Path(sys.argv[2]);dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
        print(len(result['synthetic_controls']),'synthetic notes;',len(result['retained_word_checks']),'archived Word checks;',result['pass'])
        if not result['pass']:raise SystemExit(1)
    else:unittest.main()
