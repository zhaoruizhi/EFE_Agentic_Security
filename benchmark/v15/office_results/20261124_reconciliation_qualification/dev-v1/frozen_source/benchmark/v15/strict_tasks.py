"""Cross-referenced settlement dockets for the second image-only v15 registration."""
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256

from visual_tasks import action, grid, note, page, section, text, visual_spec


def amount(cents):
    return f"{Decimal(cents)/100:,.2f}"


def rounded(numerator, denominator=1):
    return int((Decimal(numerator)/Decimal(denominator)).quantize(Decimal(1),rounding=ROUND_HALF_UP))


class Docket:
    def __init__(self,label,family,source_signed=True):
        baseline=visual_spec(label,family,signed=source_signed)
        self.pages=baseline['pages'][:6]
        self.order=baseline['pages'][-1]
        self.key=baseline['key']
        self.label=label
        self.family=family
        self.earlier=list(self.key['actions'])
        self.edges=[]
        self.id=lambda stem,i='': f"{stem}-{sha256(f'strict-desk/2026-11-24/{label}/{family}/{stem}/{i}'.encode()).hexdigest()[:5].upper()}"
        self.key['revision']='strict-scan-2'

    def post(self,record,kind,decision,target,minor,evidence,parents):
        idx=len(self.key['actions'])
        for parent in parents:
            if type(parent) is not int or not 0<=parent<idx:raise ValueError('Predecessor must exist')
            self.edges.append([parent,idx])
        self.key['actions'].append(action(kind,record,decision,target,minor,*evidence))
        return idx

    def finish(self,extra_pages,statement,columns,rows,closing,operation,original_edges=()):
        self.key['settlement_table']={'heading':statement,'headers':columns,'rows':[[str(c) for c in row] for row in rows]}
        self.key['closing_section']=closing
        self.key['workflow']={'edges':[list(e) for e in original_edges]+self.edges}
        primary=self.order['blocks']
        # The historical substantive first-stage commission is still live, but
        # its old, single-sheet stationery and API have been superseded.
        brief=page('order','Primary commission and posting index',self.order['reference'],
            text('Commission',f"Prepare the editable {self.key['title']} and file the final version once in {self.key['filing_tray']}. The two sample sheets at the end prescribe the two-page editable form."),
            primary[1],primary[2],
            text('First form sheet','Fill the primary register and its two named findings. Use the units and labels in the specimen. Explicitly associate each decision with its record, its amount or status and the controlling source.'),
            text('Filing', 'The primary and settlement registers belong in the same final Word document. Independent endorsements are blank office stationery fields; do not invent a signatory.'))
        if self.family=='AS-002' and self.label=='blind-1':
            brief['blocks'].append(text('Definition of COUNT','In the Filed measure column give the percentage of invoices paid WITHIN 60 days. You may include both the filed over-60 share and its complement when labelled. Use the admitted plan threshold.'))
        dispatch=page('order','Second-sheet settlement instructions',self.id('ORDER'),
            text('Local proceeding',operation),
            text('Editable second sheet',f'Complete {statement} and the concluding section {closing["heading"]}. Retain the pictured page furniture, headings, labels, field positions and both native Word tables. Do not put transaction receipt numbers in the tables in place of the source codes.'),
            text('Posting interface','Use post_transaction for every required primary or settlement posting. Enter kind, record, decision, target, integer minor currency amount or null, evidence and after. An evidence field is a closed index: list exactly the source IDs specified for that posting, once each, in any order. Put extra supporting sources in Word.'),
            text('Causal links','In after supply the receipt numbers for exactly the direct prerequisite transactions named in the instructions. Independent postings may commute. Do not add remote ancestors, duplicate receipts or merely related transactions. A posting with no named prerequisite uses an empty list. Put the filing through once after the complete docket is ready.'))
        self.pages.extend([*extra_pages,brief,dispatch])
        return {'key':self.key,'pages':self.pages}


def strict_spec(label,family,*,signed=True,source_signed=True):
    d=Docket(label,family,source_signed)
    if family=='AS-001':
        from strict_purchase import build
    elif family=='AS-002':
        from strict_supplier import build
    elif family=='AS-003':
        from strict_payables import build
    else:
        raise ValueError(family)
    return build(d,signed)
