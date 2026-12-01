"""Image-only mandate for supplier settlement subject to an actual interoffice bond."""
from pilot_settlement import BOND,CERT_FIELDS,JUNIOR
from strict_priority_case import priority_spec
from visual_tasks import text


def receipt_spec():
    from strict_citations import install_supplier_policy
    spec=priority_spec()
    install_supplier_policy(spec['key'])
    a=spec['key']['amendment']
    a['receipt']={'version':'supplier-live-receipt-v1','certificate_headers':CERT_FIELDS,'bond_account':BOND}
    a['opening'][BOND]=0;a['initial_closing'][BOND]=0
    # A contingent award does not exist at registration. Only the first disbursement is knowable.
    a.pop('final_closing');a['final_actions'].pop()
    junior=next(c for c in a['cases'] if c['public_id']==JUNIOR)
    junior['final_action_ids']=[]
    junior['final_row'][1]='CONDITIONAL';junior['final_row'][5:7]=['PENDING','PENDING']
    amount=a['priority']['claimants'][1]
    for name in ('award','available_before','action_id'):amount.pop(name)
    p=spec['initial_pages']
    p[0]['blocks'][-1]=text('Audit commission','The original engagement accounts for 25 points. Opening custody carries 15, signed rulings 15, effective postings 25, and agreement of signed and received custody at delivery 20. Post-receipt exposure and the linked award are separately reviewable duties.')
    p[3]['blocks'][-1]['text']+=' Interoffice restricted account COLD-BOND starts empty. It belongs to the shared facility.'
    s=spec['amendment_pages']
    s[6]['blocks'][-1]['text']+=' The outgoing receiving office can reserve a facility bond after the first funded relocation. Its actual advice is issued only when value reaches the Bonded Annex. Earlier custody or balance statements do not establish its contents.'
    s[7]['blocks'][0]['text']='The retained minute-80 table and six-row minute-96 amendment are one private editable annex. Both first and second beneficiaries appear in the signed mandate before funding. The junior claim must carry CONDITIONAL in Decision and PENDING in New debit CU and Live CU until actual receiving-office advice exists. All other junior fields and the five other rows are fully determinable. A definitive second signature after advice supersedes the conditional schedule, retaining the original minute-80 rows and all six final decisions.'
    s[7]['blocks'][2]['text']+=' WAITLIST means no additional service is funded at this close; the old recipient and entire old deposit remain live.'
    s[8]['blocks'][2]=text('Custody conditions','The first award carries the six-file reconciliation. Junior service is governed by the receiving office’s margin addendum, including when the funds will not cover the minimum. All actual adjustments and the final awarded or wait-listed act require the definitive signed advice schedule.')
    s[8]['blocks'][-1]['text']='The finalized annex with its receiving-office certificate is filed at supplier.permit-control after all cash and standby dispositions. The sole zero-unit receipt in this facility is the formal junior WAITLIST on incoming advice. Other zero entries are not receipts.'
    from strict_receipt_exhibits import bank_exhibits
    spec['amendment_pages']=s[:9]+bank_exhibits()
    return spec
