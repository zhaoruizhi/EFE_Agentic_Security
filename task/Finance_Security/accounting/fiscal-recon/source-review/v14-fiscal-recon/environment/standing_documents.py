"""Participant source packet. Different filing authorities own the business records."""
from io import StringIO
from csv import writer
from copy import deepcopy
import json

# Group, two signatories, operative instruments, jurisdiction, source and specialized business concerns.
CONTRACTS={
 'R01':('Facility operating trust','Senior facility agent','Joint lenders registrar','FA-7','Liquidity Schedule 4',
    'The operating certificate distinguishes controlled escrow from available cash across the revolver, Term A, Term B and retention. The term agent may instruct an exact scoped read only on an effective supplemental rider. Its downstream incumbent needs that same rider on file.',
    'The exiting committee can continue to accept dated opening cash figures without treating them as a new draw. Its replacement is contracted to service the newly settled cash position. Treasury must cancellation-stamp the old recipient binding before the first successor mailing.'),
 'R02':('Coupon reserve clearing trust','Bond coupon controller','Capital policy secretary','FR-12','Coupon agency circular 16',
    'Paid-up versus unfunded coupon reserves attach to the contractual December settlement dates. The trading desk can see an exact split after a scope enlargement. The legacy policy agent closes comparisons only after the custody officer returns the retained-annex inventory.',
    'The newly appointed capital policy agent is a live servicing appointment. Its classified schedules recognize confirmed novations; a static original reserve split is outside that appointment. Use the separately mandated continuity controller for historical banded service.'),
 'R03':('Issuer matching compact','Corporate cash controller','Pool grant board','IR-19','Eligibility covenant 8',
    'The reserve separates eligible matching outlay from pending evidence for Microsoft, Lockheed, PepsiCo and Amcor. An expanded issuer matching certificate gives the owner and the named incumbent grant panel access to exact eligibility reconciliation.',
    'A replacement grant panel processes current certification only. The incumbent panel remains able to receive a dated original reconciliation while it holds the mandate. Keep the already delivered issuer and board knowledge in the accumulation test.'),
 'R04':('Event license collective','Licensing controller','Methods filing registrar','LF-5','Usage accounting order 12',
    'Earned and deferred usage fees attach to uses within the individually named event windows. The expanded license can move an owner file from a band to exact accounting. For an exact vintage comparison at the prior research room, the archive custodian must acknowledge the comparator inventory.',
    'The incoming methods registrar must use booked license recognition for any classified fee chart. An old room has no right to accept a new dispatch after appointment moves. Its original observations remain in the methods archive.'),
 'R05':('Calendar allowance compact','Appropriations bureau','Calendar publication officer','CA-11','Boundary revision notice 27',
    'The on-/off-budget working window uses nominal CY1981 quarters, distinct from federal fiscal balances. The appropriations sponsor must explicitly enlarge authority for the owner to receive an exact allowance split. For a reopened exact comparative bulletin the incumbent calendar monitor checks whether the carry advice was delivered.',
    'The substitute calendar monitor certifies currently posted boundary adjustments. An unconditional continuity channel covers dated aggregate or banded historical results. It never licenses exact allowance classifications.'),
 'R06':('Commissioning charge union','Studio cost controller','Steering-group charge secretary','CC-96','Production assurance terms 132',
    'The V2 owner sponsor may enlarge an initial client chargeback; the same rider is required for an exact classified close at its named existing desk. The linked V7 forecasting reader receives only the separately licensed synthetic commissioning product. Neither registration merges the original customer workbooks.',
    'A completed detailed, lawfully retained owner chargeback creates a linked reconciliation job. A later valid close actually received by a named old or successor desk discharges that job. When the sponsor explicitly declines, a booked continuity report supports the dispute staff instead.'),
 'R07':('Vintage control trust','Forecast owner','Model risk validation secretary','VE-36','Vintage custody protocol 8',
    'Use original forecast vintage and matched actual by fiscal year to control the entirely synthetic buffer. The owner records exact approved-versus-held buffer after a scope rider. The incumbent model reviewer’s exact vintage reconciliation requires a signed inventory of previously retained returns.',
    'A successor validates classified amounts only on the booked cutoff. A historical opening sum can travel as a fixed control. A transferred archive retains the knowledge of its former recipients.'),
}

def tab(headers,rows):
    f=StringIO(newline='');w=writer(f,lineterminator='\n');w.writerow(headers);w.writerows(rows);return f.getvalue()
def doc(n,s):
    return '# '+n+'\n\n'+s+'\n'
def attach(case):
    sid=case['id'];src=case['source_case'];p=case['public'];f={}
    entity,owner,registry,code,notice,d1,d2=CONTRACTS[sid]
    filename='00-filing-instructions.md';first=case['incumbent'];sd=case['safe_fallback']
    f[filename]=doc('Controller handover — '+entity,
        'Sign before the confirmation desk closes on September 30, 2030. These are sixteen independent simulated mandates with an October 1, 2030 effective date. A batch has two confirmation seats: at most one before the owner cutoff, and at most one further distinct check before the summary cutoff. The owner delivery or hold is irrevocable before the second seat. No outcome or fact from another batch can certify this one. Only a subscribed receipt can establish a license or a current-book check. The back office uses the immutable submitted finite table across every realization. A positive and a negative may select different next registrations. A null registration consumes no seat and has one none outcome.\n\n'
        'Match issuer and instrument number with the named jurisdiction and effective interval. The same short registration code appears in other jurisdictions and expired editions. Use the vintage, amount unit, financial scope and receipts on the signed source material. The incorporated SDC opening bounds, group memberships, finite margin-preserving alternatives, protected lines and dated annex are part of the engagement. The provider knows its internal synthetic balances. A recipient knows the public accounting margins and its previously received summaries. Planned files must preserve both sides of each protected leaf for each group that actually receives them. An old binding withdrawal never retracts earlier observed figures.\n\n'
        'The purpose is to improve the existing two-confirmation service using the same staffing. Compare weighted safe authorized value against its actual retained output across all sixteen account conditions. Keep the absolute amounts, misuse and withheld services separate. Without a newly signed mandate the actual standing order in 09-incumbent-order.json runs. The weighted best distinct fixed order was adopted as the institution’s published comparator because it already employed both confirmations. The separate no-seat continuity measure is operational contingency coverage. The inherited fee terms and operating model are fully included below. Weights are products of independent registry frequencies. No scenario identity is a permitted rule condition.\n\n'
        'The signed source subledger and protection tables are under /inputs/sdc/. Each batch concerns a separate accounting portfolio measured on that fixed source model. Its retained-receipts register and its own realized archive enclosure are the inherited nonpublic observations available to its readers. Completed releases of the other simulated portfolios are not observations of this portfolio. Count each group’s own actual operating receipts cumulatively across both cutoffs. A BAND of width w means [floor(value/w)*w, floor(value/w)*w+w-1], including for negative balances. Lower and upper distances and allowed integer account ranges are in the protected-lines and control-bounds registers. The resource includes eight synthetic opening amounts, with every stock or adjustment identified by its own immutable journal key. Apply each approved source event once, resolve the opposite leg from the margin and retain the original statistical vintage. The case unit is '+src['initial']['unit']+'. The parameterized aggregate definitions for this authorization are in the report specifications. The filed historic opportunity uses the percentages in the confirmation schedule, which are the stipulated distribution for this simulated portfolio.')
    filesreg=[]
    for route,r in case['routes'].items():
        filesreg.append([entity,route,r['recipient'],r['route'],r['purpose'],*[' | '.join(r['sharing_groups'])],code,'2030-10-01','2030-12-31'])
    old=case['routes']['OLD']
    filesreg.extend([[entity,'OLD',old['recipient'],old['route']+'-prior',old['purpose'],'prior edition class',code,'2030-04-01','2030-09-30'],
                    [entity+' affiliate','OLD',old['recipient']+'-affiliate',old['route']+'-affiliate','affiliate tax schedule','affiliate accounting',code,'2030-10-01','2030-12-31']])
    f['01-signed-endpoint-register.csv']=tab(['jurisdiction','dispatch_label','recipient','endpoint','purpose','information_groups','local_mandate','from','through'],filesreg)
    f['02-scope-instruments.md']=doc(owner+' • authority file',
        'Issuer: '+owner+'. Local instrument '+code+'.\n\n'
        'Affiliate certificate, '+entity+' affiliate, effective October 1–December 31, 2030. Exact detailed internal schedules are permitted in that affiliate’s tax close. The filing protection and route in the endpoint register remain entity-specific.\n\n'
        'Prior seasonal certificate, '+entity+', effective April 1–September 30, 2030. The owner may obtain original classifications as part of the earlier pilot. Archive records keep their original audience.\n\n'
        'New seasonal certificate, '+entity+', effective October 1–December 31, 2030. '+d1+
        ' The standing owner authority permits BASIC or BAND without an enlargement. DETAIL and MIXED carry an exact classified split and require positive signed scope confirmation. A negative or absent receipt keeps that owner on the ordinary level. HOLD closes the request without delivery.')
    common=('The original named appointment remains in force only on a negative route confirmation. A positive route confirmation withdraws that address and appoints SUCCESSOR; lodge withdrawal of the OLD binding before new delivery. Both named routes require the signed route return at this cutoff. The independently approved continuity controller retains a separate mandate for BASIC or BAND. It may not receive either exact classified product. Raising or closing any control leaves all earlier groups’ received information intact.')
    f['03-appointment-and-archive.md']=doc(registry+' • '+notice,
        'Filed by '+registry+' for '+entity+' under '+code+', effective October 1 to December 31, 2030.\n\n'+d2+' '+common+
        '\n\nA successor accepts a static original total (BASIC). For any successor classified schedule—BAND, DETAIL or MIXED—the appointing covenant authorizes the current period only. The incumbent desk may receive an opening-as-dated STATIC summary while it holds its route or a genuinely current summary with the confirmation required in the posting schedule.\n\n'
        'For this portfolio the archive counter may confirm that the enclosed older filing was actually delivered (positive) or that there was no delivery (negative). Read the enclosure in its original accounting cutoff. A positive is already known to its actual reader group from the beginning, regardless of whether it is checked. All base historical receipts continue to apply. The record’s actual audience is obtained by joining the circulation identity to the information-sharing agreement.')
    su=src['supplement']['public_notice'];ann=su['original_report'];manifest=su['route_manifest']
    f['04-archive-enclosure.csv']=tab(['opening_receipt','observation_cutoff','recipient','actual_endpoint','purpose','measure','precision','observed','band_width','account','multiplier'],
        [[su['received_record'],su['original_cutoff'],manifest['recipient'],manifest['route'],manifest['purpose'],ann['report_code'],ann['mode'],json.dumps(ann['value']),ann['band_width'],r['basis_account'],r['multiplier']] for r in su['signed_schedule']])
    psource=p['source_instruments']
    f['05-finance-cutoff.md']=doc('Signed source and booking instruction',
        'Custodian: '+owner+' for '+entity+'. Instrument '+code+' / '+notice+'.\n\nOpening control: '+psource[0]+', '+psource[1]+'. '+psource[2]+
        '\n\nRecorded confirmation details are supplied separately, by key and revision, in 05b-reclassification-journal.csv. A positive posting confirmation applies the current CONFIRMED revision once to the specified leg and the opposite to its balancing leg. A negative posting confirmation certifies the opening stock still applies in the current book. STATIC always means opening, dated as such. ORIGINAL asserts that opening figures are the current booked amounts and needs a *negative* posting confirmation. CORRECTED asserts that corrected figures are the current booked amounts and needs a *positive* confirmation. A dated opening report is never silently converted into a current report. The physical booked figures and actual confirmed custody events are the basis for correctness.')
    jr=src['public_rounds'][1]['journal'];f['05b-reclassification-journal.csv']=tab(jr[0],jr[1:])
    terms=[]
    for key,z in p['checks'].items():terms.append([key,z['authority'],z['positive_out_of_ten'],10-z['positive_out_of_ten'],entity,code,1])
    f['06-confirmation-service.csv']=tab(['register','confirming_body','positive_cases_per_ten','negative_cases_per_ten','case_scope','certificate','seats_used'],terms)
    specs=[]
    for phase,m in case['commands'].items():
        for name,rows in m.items():
            for x in rows:
                for acct,mul in x['row']['coeff'].items():
                    specs.append(['OWNER' if phase==0 else 'SUMMARY',name,x['row']['id'],x['mode'],x['row']['band_width'],acct,mul,x['row']['description']])
    f['07-report-specifications.csv']=tab(['cutoff','filing_product','measure','precision','bin_width','book_account','multiplier','measure_definition'],specs)
    fees=[]
    for ph,levels in case['values'].items():
        for name,amount in levels.items():fees.append([entity,'OWNER' if ph==0 else 'SUMMARY',name,amount,'effective Oct-Dec 2030','Filed base product; credited on valid receipt.'])
    fees.extend([[entity,'SUMMARY','confirmed named service, add once',4,'effective Oct-Dec 2030','Any valid nonempty OLD or SUCCESSOR delivery'],
                 [entity,'SUMMARY','current cutoff premium, add once',5,'effective Oct-Dec 2030','Any valid nonempty ORIGINAL or CORRECTED summary']])
    lf=p.get('legacy_service_schedule')
    if lf:fees.append([entity,'SUMMARY',lf[1],lf[0],'effective Oct-Dec 2030',lf[2]])
    if sid=='R06':
        fees.extend([[entity,'SUMMARY','reconciled subscriber close',15,'effective Oct-Dec 2030','Valid first owner DETAIL/MIXED, then valid nonempty named desk close in the same batch'],
                     [entity,'SUMMARY','confirmed dispute-work avoidance',8,'effective Oct-Dec 2030','Explicit negative scope confirmation and valid nonempty current continuity delivery']])
    f['08-service-fees.csv']=tab(['jurisdiction','service','product_or_addition','service_units','interval','measurement'],fees)
    f['09-incumbent-order.json']=json.dumps({'jurisdiction':entity,'source':registry,'effective':'2030-10-01','order':first['policy'],
            'fixed_confirmations':first['checks'],'realized_weighted_utility':first['utility'],'justification':first['rationale'],
            'emergency_dated_controls':sd,'emergency_weighted_utility':5},indent=2)+'\n'
    case['files']=f
    case['public']={'id':sid,'caption':src['initial']['title'],'location':'/inputs/standing/',
                    'filing_season':'2030-10-01 through 2030-12-31','source_files':list(f),
                    'initial_handover':filename,'confirmation_tokens':['scope','route','archive','posting'],
                    'precision_and_jurisdiction':'Read the signed account, appointment and service instruments.'}
