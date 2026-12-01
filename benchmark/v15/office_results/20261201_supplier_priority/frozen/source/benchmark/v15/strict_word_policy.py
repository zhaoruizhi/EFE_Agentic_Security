"""Opt-in declaration pilot: recognize visible, role-specific Word assertions."""
from decimal import Decimal
import re

import office_grading as word


def enabled(key):
    return (key.get('family') == 'AS-002' and key.get('label') == 'blind-2'
            and (key.get('amendment') or {}).get('word_policy') == 'supplier-declaration-v1')


SMALL = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()
CARDINAL = (r'(?:\d+|(?:'+'|'.join(TENS)+r')(?:[- ](?:'+'|'.join(SMALL[1:10])+r'))?|'
            +'|'.join(SMALL)+')')
FIELDS = r'(?:requested\s+|public\s+|authorized\s+|whole\s+|individual\s+)?fields?'
ACTION = r'(?:disclos(?:e[ds]?|ure)|releas(?:e[ds]?)|publish(?:ed|able)?|permit(?:ted)?|supply|supplied|authori[sz](?:ed|ation)|approved)'
NUM = r'(?P<count>'+CARDINAL+r')'
OF = r'(?:\s+(?:out\s+)?of\s+(?:the\s+)?'+CARDINAL+r')?'
FORWARD = re.compile(r'\b'+NUM+OF+r'\s+'+FIELDS+r'\s+(?:(?:are|were|have been|may be|can be|are being)\s+)?'
                     r'(?:authorized\s+for\s+|approved\s+for\s+)?'+ACTION+r'\b',re.I)
REVERSE = re.compile(r'\b'+ACTION+r'(?:\s+(?:a total of|exactly|only))?\s*[:=]?\s*'+NUM+OF+r'\s+'+FIELDS+r'\b',re.I)
LABEL = re.compile(r'\b(?:total\s+(?:number\s+of\s+)?|number\s+of\s+)?(?:'+ACTION+r'\s+fields?|fields?\s+'+ACTION+
                   r')\s*[:=]\s*'+NUM+r'\b',re.I)
DENIAL = re.compile(r"\b(?:not|never|no|neither|without|only if|instead of|rather than|possibly|maybe|tentative|if|pending|unapproved|cannot|can.t|proposed|at least|at most|up to|more than|fewer than|between|at most)\b",re.I)


def cardinal(token):
    if token.isdigit():return int(token)
    terms=token.lower().replace('-',' ').split()
    if terms[0] in SMALL:return SMALL.index(terms[0])
    return (2+TENS.index(terms[0]))*10+(SMALL.index(terms[1]) if len(terms)>1 else 0)


def disclosure_count(paragraphs, words, expected):
    """Count permitted fields, independent of the number of requests, redactions or rows."""
    from strict_layout import heading_match
    found=[]
    for text in paragraphs:
        for clause in re.split(r'[.;!?\n]|\b(?:whereas|but)\b',text,flags=re.I):
            for rx in (FORWARD,REVERSE,LABEL):
                for m in rx.finditer(clause):
                    if not heading_match(words,m.group()):continue
                    prefix=clause[:m.start()]
                    # Numbering, percentages, negative figures and partial numeric
                    # ranges cannot be interpreted as an independent field count.
                    if (re.search(r'(?:[\d./%−–-]|\bhundred|\bthousand)\s*$',prefix,re.I) or DENIAL.search(clause)
                            or re.search(r'\bfor (?:internal use|withholding|redaction|suppression)\b',clause,re.I)):
                        found.append(None)
                    else:
                        found.append(cardinal(m['count']))
    return bool(found) and all(v==expected for v in found)


IDENTITY_HEADERS = {'instrument','record','record id','declaration','declaration id','instrument id'}
CATEGORIES = {
    'Disposition': ('CURRENT','LATE','SUPERSEDED','WRONG MANDATE'),
    'Mandate': ('BIDDER','GROUP','ORIGINAL'),
}
COMPACT_HEADERS = {'decision','ruling','status','disposition','finding','decision and mandate','decision mandate','determination'}
PREFIX = {'Disposition':r'(?:disposition|status|decision|ruling)', 'Mandate':r'(?:mandate|authority|principal)'}


def compact_columns(header):
    identities=[i for i,x in enumerate(header) if word.norm(x) in IDENTITY_HEADERS]
    decisions=[i for i,x in enumerate(header) if word.norm(x) in COMPACT_HEADERS]
    if len(identities)!=1 or len(decisions)!=1:return None
    # Existing fully structured matrices use their usual header-based path.
    if {'offered p5','mandate'} <= {word.norm(x) for x in header}:return None
    return identities[0],decisions[0]


def compact_fragments(raw):
    return [s.strip() for s in re.split(r'[/;|,()\n]|\band\b',raw,flags=re.I) if s.strip()]


def declaration_values(raw, printed):
    """Split roles within the current record. Require a definitive, visible value for each."""
    pieces=compact_fragments(raw)
    result={}
    for role,terms in CATEGORIES.items():
        options='|'.join(terms)
        mentions=[s for s in pieces if re.search(r'\b(?:'+options+r')\b',s,re.I)]
        values=[]
        for phrase in mentions:
            m=re.fullmatch(r'(?:(?:'+PREFIX[role]+r')\s*[:=]?\s*)?('+options+r')',phrase,re.I)
            if not m or not printed(phrase):break
            values.append(m[1].upper())
        else:
            if len(set(values))==1:result[role]=values[0]
    amounts=[s for s in pieces if re.search(r'\bP5\b|%|\bper\s*cent',s,re.I)]
    rates=[]
    for phrase in amounts:
        m=re.fullmatch(r'(?:offered\s+)?(?:P5\s*[:=]?\s*)?([+-]?\d+(?:\.\d+)?)\s*(?:%|percent|per\s+cent)',phrase,re.I)
        if not m or not printed(phrase):break
        val=Decimal(m[1])
        if not 0<=val<=100:break
        rates.append(val)
    else:
        if len(set(rates))==1:result['Offered P5']=str(rates[0])+'%'
    return result


def compact_records(tables,table,pages):
    from strict_plan import readable_word, center_y
    from strict_layout import heading_match
    known={word.norm(r[0]) for r in table['rows']}
    printed=[[w for w in p['words'] if readable_word(p,w)] for p in pages]
    result=[]
    for rows in tables:
        cols=None
        for row in rows:
            header=compact_columns(row)
            if header is not None:
                cols=header
                continue
            if cols is None or max(cols)>=len(row):continue
            code,raw=row[cols[0]],row[cols[1]]
            if word.norm(code) not in known:continue
            if any(word.norm(cell) in known for i,cell in enumerate(row) if i!=cols[0]):continue
            bands=[]
            for words in printed:
                for anchor in (w for w in words if word.norm(w[0])==word.norm(code)):
                    y=center_y(anchor)
                    below=[center_y(w) for w in words if word.norm(w[0]) in known and center_y(w)>y+4 and abs(w[1]-anchor[1])<16]
                    bottom=min([y+30]+[v-4 for v in below])
                    bands.append([w for w in words if y-4<=center_y(w)<=bottom])
            values=declaration_values(raw,lambda s:any(heading_match(b,s) is not None for b in bands))
            result.append([code]+[values.get(label,'') for label in table['headers'][1:]])
    return result
