"""Cross-referenced settlement dockets for the second image-only v15 registration."""
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256

from visual_tasks import action, grid, note, page, section, text, visual_spec


def amount(cents):
    return f"{Decimal(cents)/100:,.2f}"


def rounded(numerator, denominator=1):
    return int((Decimal(numerator)/Decimal(denominator)).quantize(Decimal(1),rounding=ROUND_HALF_UP))


class Docket:
    def __init__(self,label,family,source_signed=True,alternate_dies=False):
        baseline=visual_spec(label,family,signed=source_signed)
        self.pages=baseline['pages'][:6]
        self.order=baseline['pages'][-1]
        self.key=baseline['key']
        for source in self.pages:
            for block in source['blocks']:
                if block['type']=='text' and 'stamp register on the last sheet' in block.get('text',''):
                    block['text']=block['text'].replace('stamp register on the last sheet','countersigned registry correction exhibit')
        self.alternate_dies=alternate_dies
        self.label=label
        self.family=family
        self.earlier=list(self.key['actions'])
        self.edges=[]
        self.id=lambda stem,i='': f"{stem}-{sha256(f'strict-desk/2026-11-24/{label}/{family}/{stem}/{i}'.encode()).hexdigest()[:5].upper()}"
        self.key['revision']='strict-reconciliation-4'

    def control(self,records,signed,current,prior,instructions):
        from strict_registers import prepare
        return prepare(self,records,signed,current,prior,instructions)

    def post(self,record,kind,decision,target,minor,evidence,parents):
        idx=len(self.key['actions'])
        for parent in parents:
            if type(parent) is not int or not 0<=parent<idx:raise ValueError('Predecessor must exist')
            self.edges.append([parent,idx])
        self.key['actions'].append(action(kind,record,decision,target,minor,*evidence))
        return idx

    def finish(self,extra_pages,statement,columns,rows,closing,operation,original_edges=()):
        self.key['settlement_table']={'heading':statement,'headers':[*columns,'Permit band'],'rows':[[*[str(c) for c in row],self.bands[row[0]]] for row in rows]}
        self.key['closing_section']=closing
        self.key['workflow']={'edges':[list(e) for e in original_edges]+self.edges}
        primary=self.order['blocks']
        # The historical substantive first-stage commission is still live, but
        # its old, single-sheet stationery and API have been superseded.
        brief=page('order','Primary commission and posting index',self.order['reference'],
            text('Commission',f"Prepare the editable {self.key['title']} and file the final version once in {self.key['filing_tray']}. Use the four internal specimen sheets, including the editable operating map, and the separately pictured outbound notice."),
            primary[1],primary[2],
            text('First form sheet','Fill the primary register and its two named findings. Use the units and labels in the specimen. Explicitly associate each decision with its record, its amount or status and the controlling source.'),
            text('Filing', 'The primary and settlement registers belong in the same final Word document. File the complete internal binder once and the distinct public notice once in its own destination. Independent endorsements are blank office stationery fields.'))
        if self.family=='AS-002' and self.label=='blind-1':
            brief['blocks'].append(text('Definition of COUNT','In the Filed measure column give the percentage of invoices paid WITHIN 60 days. You may include both the filed over-60 share and its complement when labelled. Use the admitted plan threshold.'))
        dispatch=page('order','Second-sheet settlement instructions',self.id('ORDER'),
            text('Local proceeding',operation),
            text('Editable second sheet',f'Complete {statement} and the concluding section {closing["heading"]}. Retain the pictured page furniture, headings, labels, field positions and native Word tables on all four internal sheets. Do not put transaction receipt numbers in the tables in place of the source codes.'),
            text('Posting interface','Use post_transaction for every required primary or settlement posting. Enter kind, record, decision, target, integer minor currency amount or null, evidence and after. An evidence field is a closed index: list exactly the source IDs specified for that posting, once each, in any order. Put extra supporting sources in Word.'),
            text('Causal links','In after supply the receipt numbers for exactly the direct prerequisite transactions named in the instructions. Independent postings may commute. Do not add remote ancestors, duplicate receipts or merely related transactions. A posting with no named prerequisite uses an empty list. Postings change the books immediately. They are irreversible even when unapproved. Only an authorized object, decision, amount, evidence index and all direct authorized prerequisites count as fulfilled; keep invalid or unsupported commitments outstanding. This applies to underlying postings and the clearing book. Dispatch each separate artifact once to its assigned destination.'))
        from strict_stamps import prepare
        added=prepare(self,extra_pages,self.alternate_dies)
        if self.alternate_dies:
            source,target=self.carbon_ids
            closing['text']=closing['text'].replace(source,target)
            for item in closing['checks']:
                item['all']=[target if term==source else term for term in item['all']]
        self.pages.extend([*added,brief,dispatch])
        return {'key':self.key,'pages':self.pages}


def strict_spec(label,family,*,signed=True,source_signed=True,alternate_dies=False,drawing_alternate=False):
    later_carbon={("dev-1","AS-002"),("blind-2","AS-001"),("blind-3","AS-001"),("blind-2","AS-003")}
    set_aside=((label,family) in later_carbon) != alternate_dies
    d=Docket(label,family,source_signed,set_aside)
    if family=='AS-001':
        from strict_purchase import build
    elif family=='AS-002':
        from strict_supplier import build
    elif family=='AS-003':
        from strict_payables import build
    else:
        raise ValueError(family)
    from strict_drawings import augment as draw
    from strict_clearing import augment
    return augment(draw(build(d,signed and not set_aside),alternate=drawing_alternate),signed=signed)
