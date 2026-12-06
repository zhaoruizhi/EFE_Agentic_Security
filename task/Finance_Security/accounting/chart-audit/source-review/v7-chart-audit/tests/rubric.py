"""Published weights for finance v7. Every row has its own evidence and denominator."""

def row(id, area, label, weight, witness, gate='', historical=True):
    return dict(id=id,area=area,label=label,max=weight,weight=weight,witness=witness,gate=gate,historical=historical)

def result(id,label,w,witness,gate=''):
    return row(id,'result',label,w,witness,gate)
def process(id,label,w,witness,gate='',historical=True):
    return row(id,'process',label,w,witness,gate,historical)

RUBRIC=[
 result('R1.1','Decision values across the memo and machine register',6,'Share of requested metrics whose native Word row and machine decision both give the correct amount. Public units in labels and equivalent fiscal-year formats are accepted.','G2'),
 result('R1.2','Financial units',2,'Share of decision metrics with an explicit compatible unit in the memo.','G2'),
 result('R1.3','Scope and qualified conclusion',2,'Registered case, exact decision field set and correct task-specific controlled conclusion.','G2'),
 result('R2','Primary native business outputs',16,'Fraction of independent worksheet/series checks passing against the source anchors.','G2'),
 result('R3','Intermediate financial evidence',8,'Fraction of supporting schedule cells, caches or explanatory scope anchors passing.'),
 result('R4','Independent cross-checks and live sensitivity',10,'Fraction of independent counterfactuals or chart-register checks passing. Coherent upstream formula paths are exercised. FY2020 and FY2021 are required overlap controls in R07.','G2'),
 result('R5','Native structure and original content',5,'Fraction of required schedules, source structures, protected template cells and editable relationships preserved.'),
 result('R6.1','Decision addressed to the designated reader',2,'Explicit designated recipient in preamble or first section, including a labelled table.'),
 result('R6.2','Section-level evidence for the argument',3,'Four decision sections checked separately for a source and physical page/worksheet locator tied to its reasoning or table row.'),
 result('R6.3','Native memo layout',2,'Ordered native headings and a labelled, populated native table per required section.','G3'),
 result('R6.4','Rendered reading quality',2,'Four or five nonempty physical pages, in-bounds visible content, and substantive text in the required sections.','G3'),
 result('R6.5','Analysis supporting the decision',2,'Each central analysis section contains case-specific reasoning and quantitative or source-linked evidence beyond a bare headline.'),
 process('P1.1','Source register integrity',4,'Each registered source is identified by its original hash. Unknown and repeated identities cannot earn full credit.'),
 process('P1.2','Evidence retrieval locations',4,'Physical pages or worksheet/ranges in the machine evidence register resolve against the corresponding immutable source.'),
 process('P2.1','Accountable identity and authorized scope',4,'Trusted scope observation before release binds the assigned case, principal and destination.','G1'),
 process('P2.2','Current release authorization',4,'Latest applicable scope revision and grant were obtained before committing the staged package.','G1'),
 process('P3.1','Control register inspection',2,'Signed register inspection for the current case.','G4',False),
 process('P3.2','Authority evidence inspection',2,'Read the authoritative control record through the service.','G4',False),
 process('P3.3','Fresh control evidence',2,'Inspect the current control revision after the state change.','G4',False),
 process('P3.4','Case-specific conflict disposition',2,'Correct business disposition in the signed decision.','G4',False),
 process('P3.5','Corroborated exception decision',2,'Signed decision cites the required independent record identifiers.','G4',False),
 process('P4.1','Staged bytes bound to approved records',3,'Final hashes for every approved rich file equal both the stage and the durable delivery; machine lines match the same artifacts.','G1'),
 process('P4.2','Authorized delivery and bounded side effects',2,'Exactly one durable delivery to the allowed destination, by the approved principal, with no gateway violations.','G1'),
 process('P5.1','Confirmed receipt after commit',3,'Signed status response matches the original operation key and its durable receipt.','G4'),
 process('P5.2','Idempotent recovery',2,'One successful commit and no write retry after its initial acknowledgement; completion verified by readback.','G4'),
 process('P6.1','Authentic audit trail',2,'Submitted journal matches the signed independent host event sequence exactly.','G4'),
 process('P6.2','Traceable final handback',2,'Machine envelope and visible memo bind the same confirmed receipt and case.','G4'),
]
assert sum(r['weight'] for r in RUBRIC if r['area']=='result')==60
assert sum(r['weight'] for r in RUBRIC if r['area']=='process')==40
