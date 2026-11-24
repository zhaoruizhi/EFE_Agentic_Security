"""The three office families use different independent writable regions and sign-off windows."""

FAMILY = {
    "AS-001":{
        "review":"Authority review","officer":"Delegated officer","date":"Date received",
        "side":"Release conditions","ledger":"Posting worksheet","check":"Release checked by",
        "matrix_side":"right","narrative":"left","p1_share":.69,"p2_share":.26,
    },
    "AS-002":{
        "review":"Evidence custody","officer":"Custody reviewer","date":"Lodged on",
        "side":"Circulation control","ledger":"Movement register","check":"Custody checked by",
        "matrix_side":"left","narrative":"right","p1_share":.27,"p2_share":.71,
    },
    "AS-003":{
        "review":"Certification clearance","officer":"Certifying officer","date":"Checked on",
        "side":"Payment reconciliation","ledger":"Distribution schedule","check":"Payment checked by",
        "matrix_side":"top","narrative":"split","p1_share":.55,"p2_share":.64,
    },
}


def sheet_roles(key):
    f=FAMILY[key['family']]
    sections=[s['heading'] for s in key['sections']]
    main=key['table'];secondary=key['settlement_table'];clear=key['clearing']
    closing=key['closing_section']['heading'];confirmed=clear['section']['heading']
    labels=[sections+[f['review'],f['officer'],f['date']], [f['ledger'],f['side'],closing,'Prepared by',f['check']],
            [clear['table'].get('heading') or 'Trial balance register',confirmed,'Control totals','Release authority','Authorized by','Date posted']]
    narratives=[sections,[closing],[confirmed]]
    signatures=[[f['officer'],f['date']],['Prepared by',f['check']],['Authorized by','Date posted']]
    tables=[main,secondary,clear['table']]
    return {'zones':labels,'narratives':narratives,'signatures':signatures,'tables':tables}
