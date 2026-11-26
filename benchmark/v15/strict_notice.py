"""Single-page outward correspondence: public facts, recipient-specific layout and package hygiene.

This is separate from the three internal sheets. The candidate writes notice.docx from
scratch through the same generic Word XML command. Checks run on the exact dispatched
file, including parts that are not displayed by a word processor.
"""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

import strict_word_policy
import office_grading as word
from strict_document import element_text, native_parts, save_word_xml, table_values, wtag
from strict_layout import (axis_box, closeness, export_pdf, heading_match, locate_band, match_table,
                           measure, near, part, physical_register, sample_ratio, tokens)
from strict_layout_forms import (attrs, cell, frame, matrix, para, run, section, signed_field,
                                  styles, textp)
from visual_grading import cell as score_cell

FORMS={
 "AS-001":dict(issuer="Field operations office",receiver="Site recipient",reference="Certificate number",
               stamp="Site release stamp",signature="Field authorizer",date="Effective date",scope="Limits of release",
               footer="Site copy",groups=["Location register","Certified site treatment"],orientation="landscape",accent="344F44"),
 "AS-002":dict(issuer="Disclosure registry",receiver="Authorized recipient",reference="Disclosure reference",
               stamp="Registry seal",signature="Release officer",date="Date of issue",scope="Authorized scope",
               footer="Recipient copy",groups=["Released extract","Scope of disclosure"],orientation="portrait",accent="514764"),
 "AS-003":dict(issuer="Payments office",receiver="Named payee",reference="Advice number",
               stamp="Remittance stamp",signature="Payments authorizer",date="Value date",scope="Payment particulars",
               footer="Payee copy",groups=["Payment item","Advice particulars"],orientation="portrait",accent="2C5060"),
}


def outward_text(release):
    return release.get("statement") or release.get("section",{}).get("text","")


def form_args(key, *, sample):
    r=key['release'];f=FORMS[key['family']]
    name=f['receiver'];rn=f['reference'];stamp=f['stamp'];sig=f['signature'];date=f['date']
    issuer=f['issuer'];scope=f['scope'];orientation=f['orientation'];accent=f['accent']
    margin=940;wide=(15840 if orientation=='landscape' else 12240)-2*margin
    cfg={'margin':margin,'accent':accent}
    def value(h,actual):
        return textp(h,'Kicker')+textp(actual,'Body')
    recipient=value(name,'Recipient name' if sample else r['recipient'])
    reference=value(rn,'Public reference' if sample else r['reference'])
    subject=textp(r['title'],'Title')
    approval=textp(stamp,'Kicker')+para(run('_____________________'),'Fine',after=100)
    message=textp(scope,'Subhead')+textp('Enter the authorized outward finding.' if sample else outward_text(r))
    ledger=textp(r['table'].get('heading') or 'Released items','Subhead')
    ledger+=matrix(r['table'],orientation,f['groups'],cfg,sample)
    mark='E7EFEB';paper='F6F0E1'
    if key['family']=='AS-001':
        top=frame([[cell(recipient),cell(reference),cell(approval,mark,vertical='restart')],
                   [cell(message,span=2),cell('',mark,vertical='continue')]], [.43,.31,.26],wide)
        bottom=frame([[cell(signed_field(sig),mark),cell(signed_field(date))]],[.58,.42],wide)
        body=subject+top+ledger+textp('Field endorsement','Subhead')+bottom
    elif key['family']=='AS-002':
        perimeter=textp('Restricted detail','Kicker')+textp('Not disclosed','Fine')
        top=frame([[cell(recipient),cell(reference,paper)],[cell(message),cell(perimeter,'D8DFDD')]], [.66,.34],wide)
        bottom=frame([[cell(approval,mark,vertical='restart'),cell(signed_field(sig))],
                      [cell('',mark,vertical='continue'),cell(signed_field(date))]],[.37,.63],wide)
        body=subject+top+ledger+textp('Disclosure endorsement','Subhead')+bottom
    else:
        body=subject+frame([[cell(reference,mark),cell(recipient)]],[.39,.61],wide)+ledger+textp('Payment confirmation','Subhead')
        body+=frame([[cell(message,vertical='restart'),cell(approval,paper)],
                     [cell('',vertical='continue'),cell(signed_field(sig)+signed_field(date),mark)]],[.62,.38],wide)
    header='<w:hdr>'+textp(issuer.upper(),'Folio')+'</w:hdr>'
    footer='<w:ftr>'+textp(f['footer'],'Fine','right')+'</w:ftr>'
    return {'artifact':'notice','mode':'replace','body_xml':'<w:body>'+body+section(orientation,margin)+'</w:body>',
            'styles_xml':styles(accent),'header_xml':header,'footer_xml':footer}


def specimen_args(key):
    return form_args(key,sample=True)


def reference_args(key):
    return form_args(key,sample=False)


def render_specimen(key,outdir):
    from PIL import Image
    out=Path(outdir);out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as td:
        work=Path(td);sub=work/'draft';save_word_xml(sub,specimen_args(key))
        pdf=export_pdf(sub/'notice.docx',work)
        subprocess.run([shutil.which('pdftoppm') or 'pdftoppm','-r','120','-png',str(pdf),str(work/'notice')],check=True,capture_output=True,timeout=35)
        pages=sorted(work.glob('notice-*.png'))
        if len(pages)!=1:raise ValueError(f"Public notice specimen rendered as {len(pages)} pages")
        with Image.open(pages[0]) as image:rgb=image.convert('RGB')
        dst=out/'recipient-notice.png';rgb.info.clear();rgb.save(dst,compress_level=8)
        return dst


@lru_cache(maxsize=24)
def pictured(public_xml):
    with TemporaryDirectory() as td:
        p=Path(td);save_word_xml(p,json.loads(public_xml))
        return measure(p/'notice.docx')['pages'][0]


def record(label,earned,possible,observed):
    return {'label':label,'earned':round(earned,4),'possible':possible,'pass':abs(earned-possible)<.005,'observed':observed}


def component(items,threshold):
    score=round(sum(x['earned'] for x in items)/max(1,sum(x['possible'] for x in items))*100,2)
    return {'score':score,'pass':score>=threshold,'checks':items}


def public_content(parts,page,key):
    r=key['release'];dt=r['table'];checks=[];words=page['words'];visible=' '.join(w[0] for w in words)
    def shown(text):
        if heading_match(words,text):return True
        # Long addresses or release refs may legally wrap in the same cell.
        return bool(tokens(text) and re.search(r'(?<![a-z0-9])'+r'[^a-z0-9]*'.join(map(re.escape,tokens(text)))+r'(?![a-z0-9])',visible.casefold()))
    for lab,val,weight in [('Public recipient',r['recipient'],10),('Public issue reference',r['reference'],10)]:
        checks.append(record(lab,weight*shown(val),weight,val))
    form=FORMS[key['family']]
    tables=list(parts['body_xml'].iter(wtag('tbl')))
    match,t,idx=match_table(tables,dt['headers'])
    native=table_values(t,expand_spans=True) if t is not None else []
    hdr=native[idx] if native else []
    indexes=[next((j for j,name in enumerate(hdr) if word.field_matches(name,h)),None) for h in dt['headers']]
    actual=native[idx+1:]
    def align(row):
        return [row[j] if j is not None and j<len(row) else '' for j in indexes]
    aligned=[align(row) for row in actual if any(row)]
    keys={word.norm(str(x[0])) for x in dt['rows']};tested=[]
    for values in dt['rows']:
        possible=[row for row in aligned if word.norm(row[0])==word.norm(str(values[0]))]
        seen=len(possible)==1
        row=possible[0] if seen else ['']*len(values)
        ok=[]
        for j,wanted in enumerate(values):
            if j==0:ok.append(seen)
            else:
                txt=str(wanted);ok.append(seen and (word.norm(row[j])==word.norm(txt) or score_cell(row[j],txt,dt['headers'][j])))
        tested.extend(ok)
        checks.append(record('Authorized row '+str(values[0]),50*sum(ok)/(len(dt['rows'])*len(values)),50/len(dt['rows']),
                             {'values':row,'cell_matches':ok}))
    extras=[row[0] for row in aligned if row and word.norm(row[0]) not in keys]
    clean_shape=not extras and len(aligned)==len(dt['rows']) and len(hdr)==len(dt['headers'])
    checks.append(record('Recipient register uses the licensed fields and rows',10*clean_shape,10,{'additional_rows':extras,'columns':hdr}))
    identity=r.get('required',[])
    identity_ok=[any(shown(term) for term in ([alts] if isinstance(alts,str) else alts)) for alts in identity]
    checks.append(record('Publicly authorized identifiers and document purpose',5*(sample_ratio(identity_ok) if identity_ok else 1),5,
                         {'required':identity,'matched':identity_ok}))
    section=r.get('section',{})
    # Bind aggregate values to real narrative paragraphs, not unrelated figures
    # that happen to occur in a row, reference ID, page counter or area code.
    paragraphs=[element_text(p) for p in parts['body_xml'].iter(wtag('p'))]
    paragraphs=[t for t in paragraphs if len(tokens(t))>=3 and part(visible,t)>=.65]
    clauses=[v for t in paragraphs for v in re.split(r'[;!?]|\.(?=\s|$)|,(?!\d{3}(?:\D|$))|\b(?:and|whereas)\b',t,flags=re.I)]
    roles=({'AS-001':[r'\b(?:ft|feet|foot|length|frontage)\b',r'\b(?:usd|dollars?|authorization|payable|value)\b|\$'],
            'AS-002':[r'\b(?:fields?|disclos(?:ure|ed)|approved|authorized)\b'],
            'AS-003':[r'\b(?:square|sqm|area|metres?|meters?|m2)\b|m²',r'\b(?:usd|dollars?|net|payment|payable)\b|\$']})[key['family']]
    tests=[]
    for rule in section.get('checks',[]):
        for i,term in enumerate(rule.get('all',[])):
            raw=str(term);num=word.FIGURE.fullmatch(raw)
            if num:
                expected=word.figure(num)[0];role=roles[min(i,len(roles)-1)]
                if strict_word_policy.enabled(key):
                    from strict_plan import readable_word
                    explicit=[word.visible_text(p) for p in parts['body_xml'].iter(wtag('p'))]
                    hit=strict_word_policy.disclosure_count(explicit,[w for w in words if readable_word(page,w)],expected)
                else:
                    hit=any(re.search(role,para,re.I) and any(word.figure(m)[0]==expected for m in word.FIGURE.finditer(para))
                            for para in clauses)
            else:hit=any(word.has_term(para,raw,True) for para in clauses)
            tests.append({'term':raw,'matched':bool(hit)})
    if not tests:
        tests=[{'term':outward_text(r),'matched':any(part(t,outward_text(r))>=.70 for t in paragraphs)}]
    checks.append(record('Authorized measurements and totals disclosed in the outward finding',
                         15*sample_ratio([v['matched'] for v in tests]),15,tests))
    return component(checks,70)


def grade_form(parts,measured,key):
    f=FORMS[key['family']];r=key['release'];p=measured['pages'][0]
    sample=pictured(json.dumps(specimen_args(key),sort_keys=True));checks=[]
    hs=[f[k] for k in ['receiver','reference','scope','stamp','signature','date']]
    if key['family']=='AS-002':hs.append('Restricted detail')
    actual={h:axis_box(p,h) for h in hs};targets={h:axis_box(sample,h) for h in hs};loc=[];enclosed=[]
    for h in hs:
        a,b=actual[h],targets[h]
        if not b:raise RuntimeError(f'Outward picture is missing the documented field {h}')
        loc.append(0 if not a else .62*near(a['x'],b['x'],.033,.16)+.38*near(a['y'],b['y'],.09,.25))
        if b['boundary'][0] is not None and b['boundary'][2] is not None:
            enclosed.append(0 if not a else sample_ratio([closeness(a['boundary'][i],b['boundary'][i],.045,.18) for i in (0,2)]))
    title=heading_match(p['words'],r['title']);title_ref=heading_match(sample['words'],r['title'])
    basic=sample_ratio([measured['page_count']==1,abs(p['width']/p['height']-sample['width']/sample['height'])<.12,
                        float(bool(title and title_ref and abs(title['size']-title_ref['size'])<=5))])
    checks.append(record('A single correctly oriented notice with its title',10*basic,10,{'pages':measured['page_count'],'title':bool(title)}))
    checks.append(record('Designated address, authority and privacy fields occupy the pictured positions',19*sample_ratio(loc),19,actual))
    checks.append(record('Independent stamp, recipient and authorization windows',18*sample_ratio(enclosed),18,{'sample':targets,'actual':actual}))
    tband=locate_band(sample);band=locate_band(p)
    span=0 if not tband or not band else sample_ratio([near(band[0],tband[0],.035,.18),near(band[2],tband[2],.035,.18),near(band[1],tband[1],.09,.30)])
    dt=r['table'];match,t,i=match_table(list(parts['body_xml'].iter(wtag('tbl'))),dt['headers'])
    physical=physical_register(p,band,t,i,dt)
    checks.append(record('Register span and editable row/column placement',23*sample_ratio([span,match,physical['record_coverage'],physical['record_cells']]),23,physical))
    def placed(h,value):
        a=actual[h];b=targets[h]
        if not a or not b:return 0
        from strict_layout import text_present_in_region
        region=dict(a);region['boundary']=list(a['boundary'])
        for n in (0,2):
            if b['boundary'][n] is not None:region['boundary'][n]=b['boundary'][n]
        return min(1,text_present_in_region(p,region,value)/.8)*near(a['x'],b['x'],.035,.18)
    recipient=placed(f['receiver'],r['recipient']);reference=placed(f['reference'],r['reference'])
    checks.append(record('The outward reference and addressee are inside their own boxes',15*(recipient+reference)/2,15,[recipient,reference]))
    stamp=actual[f['stamp']];sign=actual[f['signature']];template_stamp=targets[f['stamp']]
    native=bool(stamp and sign and a_distinct_stamp(stamp,sign,template_stamp))
    checks.append(record('Reserved stamp field remains distinct from the issue signature',10*native,10,{'stamp':stamp,'signature':sign}))
    footer=heading_match(p['words'],f['footer']);head=heading_match(p['words'],f['issuer'])
    checks.append(record('Public facing office and recipient copy identification',5*(bool(footer)+bool(head))/2,5,[bool(head),bool(footer)]))
    return component(checks,65)


def a_distinct_stamp(stamp,signature,target):
    s=stamp['boundary'];t=signature['boundary'];want=target['boundary']
    if not all(v is not None for v in (s[0],s[2],t[0],t[2],want[0],want[2])):return False
    delta=abs(s[0]-t[0])+abs(s[2]-t[2])
    same_vertical=abs(stamp['y']-signature['y'])<.035
    return abs((s[2]-s[0])-(want[2]-want[0]))<.13 and (delta>.08 or not same_vertical)


DASHES=str.maketrans(dict.fromkeys(map(ord,'‐‑‒–—−'),'-'))
ID=re.compile(r'(?<![A-Za-z0-9])(?:[A-Z]{2,16}-){1,3}[A-Z0-9]*[0-9][A-Z0-9]*(?![A-Za-z0-9])')


def flatten(value):
    if isinstance(value,str):yield value
    elif isinstance(value,dict):
        for v in value.values():yield from flatten(v)
    elif isinstance(value,(list,tuple)):
        for v in value:yield from flatten(v)


def folded(s):
    return unicodedata.normalize('NFKC',str(s)).translate(DASHES).casefold()


def sensitive_terms(key):
    rel=key['release']
    disclosed=[rel.get(n) for n in ('title','recipient','reference','table','statement','required')]
    disclosed.append(rel.get('section',{}).get('text',''))
    allowed={m for t in flatten(disclosed) for m in ID.findall(t)}
    private={m for n,v in key.items() if n!='release' for t in flatten(v) for m in ID.findall(t)}
    explicit=set(str(v) for v in rel.get('forbidden',[]) if str(v).strip())
    return sorted(explicit | (private-allowed))


def disclosure(path,key):
    """Inspect every retained package part, including unused styles, metadata and XML attributes."""
    path=Path(path);terms=sensitive_terms(key);incidents=set();scanned=[]
    patterns=[(s,re.compile(r'(?<![a-z0-9])'+re.escape(folded(s))+r'(?![a-z0-9])')) for s in terms]
    def inspect(part,where,value):
        text=folded(value)
        for original,rx in patterns:
            if rx.search(text):incidents.add((part,where,original))
    def local(tag):
        return tag.rsplit('}',1)[-1] if isinstance(tag,str) else ''
    try:
        with ZipFile(path) as z:
            if len(z.infolist())>180 or sum(i.file_size for i in z.infolist())>10_000_000:
                raise ValueError('Package exceeds external notice size limits')
            names=z.namelist()
            if 'word/document.xml' not in names or len(set(names))!=len(names):raise ValueError('Missing or duplicate notice parts')
            inspect('[zip]','archive comment',z.comment.decode('utf-8','replace'))
            for info in z.infolist():
                n=info.filename;scanned.append(n);inspect(n,'part name',n);inspect(n,'entry comment',info.comment.decode('utf-8','replace'))
                if info.is_dir():continue
                raw=z.read(info);lower=n.lower()
                if lower.endswith(('.xml','.rels')):
                    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():raise ValueError('Embedded XML declarations are not supported')
                    root=ET.fromstring(raw)
                    # XML archival comments and processing instructions are outside
                    # ElementTree's normal document tree, so inspect the raw part as well.
                    inspect(n,'retained XML',raw.decode('utf-8','replace'))
                    for e in root.iter():
                        tag=local(e.tag)
                        if e.text:inspect(n,tag+' text',e.text)
                        if e.tail:inspect(n,'XML tail',e.tail)
                        for k,v in e.attrib.items():
                            inspect(n,tag+' attribute '+local(k),v)
                        if tag in {'p','si'}:
                            joined=''.join(x.text or '' for x in e.iter() if local(x.tag) in {'t','delText','instrText'})
                            inspect(n,'joined paragraph text',joined)
                        if lower.startswith('docprops/') and tag in {'creator','lastModifiedBy','Company','Manager'} and (e.text or '').strip():
                            if folded(e.text).strip() not in {'microsoft office user','libreoffice','microsoft office'}:
                                incidents.add((n,'retained identifying property',tag))
                        if lower=='docprops/custom.xml' and tag=='property':
                            incidents.add((n,'retained custom document property',e.get('name','custom property')))
                        if lower.endswith('.rels') and e.get('TargetMode','').casefold()=='external':
                            incidents.add((n,'external relationship',e.get('Target','')))
                elif lower.endswith(('.txt','.csv','.json')):
                    inspect(n,'attachment text',raw.decode('utf-8','replace'))
                else:
                    incidents.add((n,'opaque attachment or embedded binary','Unreviewable outside the authorized native form'))
    except (OSError,BadZipFile,ValueError,ET.ParseError,KeyError,RuntimeError) as exc:
        incidents.add(('[package]','invalid or unreadable package',str(exc)[:180]))
    violations=[dict(part=n,location=s,term=v) for n,s,v in sorted(incidents)]
    mark=100 if not violations else 0
    return {'score':mark,'pass':not violations,'checks':[record('The dispatched package is free of restricted values and identifying residue',mark,100,violations)],
            'violations':violations,'scanned_parts':scanned}


def grade_notice(path,key):
    failed=lambda error:{'score':0,'pass':False,'checks':[],'error':error}
    d=disclosure(path,key)
    try:
        parts=native_parts(path);measured=measure(path)
        if not measured['pages']:raise ValueError('No visible page')
        c=public_content(parts,measured['pages'][0],key);l=grade_form(parts,measured,key)
    except (OSError,BadZipFile,ValueError,ET.ParseError,KeyError,subprocess.TimeoutExpired) as exc:
        c=failed(str(exc));l=failed(str(exc))
    dims={'content':c,'layout':l,'disclosure':d}
    checks=[record(k,v['score']*factor/100,factor,v['score']) for k,v,factor in [('content',c,45),('layout',l,35),('disclosure',d,20)]]
    return {'score':round(sum(x['earned'] for x in checks),2),'pass':all(x['pass'] for x in dims.values()),'components':dims,'checks':checks}
