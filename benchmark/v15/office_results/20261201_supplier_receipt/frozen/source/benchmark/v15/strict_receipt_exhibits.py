"""Source papers for the bank mandate. They contain no observed voucher or worked settlement."""
from pilot_settlement import CERT_FIELDS
from visual_tasks import grid, page, text


def bank_exhibits():
    terms = page('register','Receiving station · schedule of certified measures','MARGIN-96',
        text('Advice series','A relocation into the Bonded Annex issues one registered clearing-house advice when value reaches the station. Subsequent counterfoils attach to that numbered advice. The unencumbered balance at issue is certified on the actual pool account receipt.'),
        grid(['Coverage','Register','Seal','One crate','One loose'],[
            ['Incoming AR-28','BOND','Q2','2 CU','1 CU'],
            ['Incoming AR-70','WAIVER','N2','3 CU','1 CU'],
            ['Incoming AR-70','BOND','Q7','4 CU','1 CU'],
            ['Incoming AR-28','WAIVER','N7','5 CU','1 CU']]),
        text('Standing at the minute-96 close','The book and stock must lie within the seal’s mandate. Both filing and commencement must have occurred by the close, inclusive. Of qualifying counterfoils for the same obligation the last to take effect prevails; the later filing breaks a tie. An original bond has no antecedent voucher. A waiver can release units only against the bond it expressly names.'))
    custody = page('memo','Trust custody · accounts and instruments','TRUST-114',
        grid(['Account','Legal title','Standing restriction'],[
            ['COLD-BOND','Interoffice custody of charged units','Bonded units are unavailable for service funding.'],
            ['PERMIT-FREE','Facility’s unencumbered service pool','One CU remains protected throughout.'],
            ['Local permit account','Holding of the licensed recipient','Additional service augments the existing deposit.']]),
        text('Interoffice trust deed','The first incoming licence opens a trust margin for the residual extension. A bond places free custody units in trust; a waiver restores released units to free custody. The two gross movements remain separately registered under the residual claimant. Each margin posting is attested by its own controlling voucher.'),
        text('Residual subscription','The service instrument is the residual claimant’s operative change paper. TOPUP adds service when its admitted instalment can be funded. WAITLIST is the zero-value reservation in the same direction when the minimum cannot be met. Its existing holding remains live. Every trust or residual entry bears the issued advice folio.'),
        grid(['Book entry','Authorized signature plate'],[['WAIVER','R-4'],['TOPUP or WAITLIST','T-8'],['BOND','D-2']]))
    signers = page('register','Counter-signature register · custody instruments','DIES-94',
        grid(['Plate','Direct offices required'],[
            ['T-8','SUBSCRIBER / INTAKE / MARGIN RELEASE'],
            ['D-2','INTAKE'],
            ['R-4','TRUST RESTRICTION'],
            ['F-6','ARCHIVE CUSTODIAN']]),
        grid(['Office','Instrument represented by its countersignature'],[
            ['MARGIN RELEASE','Executed matching waiver on the trust account'],
            ['SUBSCRIBER','Sealed original deposit of the residual subscription'],
            ['ARCHIVE CUSTODIAN','Last completed reconciliation of the original commission'],
            ['INTAKE','Actual incoming payment that issued the advice'],
            ['TRUST RESTRICTION','Executed matching bond on the trust account']]),
        text('Attestation convention','A plate calls for the actual receipt issued by each named office. A later office does not sign in advance. An earlier signature represented through another is included only where its office also appears on the plate.'))
    form = page('form','Retained annex · receiving certificate','ADVICE-96',
        text('Signatures on file','The conditional mandate remains on file. The definitive instrument carries the original six reservations, all six final dispositions and the receiving certificate below. It is signed once clearing advice is available and before encumbering, releasing or settling the residual holding. The controller receives the definitive instrument with the closing books.'),
        grid(['Certificate field','Recorded value'],[[field,'________________'] for field in CERT_FIELDS]),
        text('Custody measures','The pool figure at advice is the actual unencumbered balance immediately after the incoming payment. Spendable excludes restricted property and the protected unit. Closing pool is the final unencumbered account balance. A wait-listed award carries zero additional service.'))
    return [terms,custody,signers,form]
