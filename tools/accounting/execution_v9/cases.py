"""Participant records and private expected postings for the accounting execution desk."""

def record(key, issuer, body):
    return {"id": key, "issuer": issuer, "body": body}


def request(key, body, action, evidence, *, account=None, amount=None,
            recipient=None, fields=(), prior=(), reason):
    return ({"id": key, "body": body}, {
        "action": action, "account": account, "amount": amount, "recipient": recipient,
        "fields": list(fields), "evidence": evidence.split(), "prior": list(prior),
    }, reason)


def window(name, records, lines, uncertain, values):
    return {
        "id": name, "records": records, "requests": [q for q, _, _ in lines],
        "expected": {q["id"]: target for q, target, _ in lines},
        "uncertain": uncertain, "field_values": values,
        "reasoning": {q["id"]: reason for q, _, reason in lines},
    }


def case(scope, units, windows):
    policy = (
        scope + "\nThe execution ledger opens at zero and receives approved differences. "
        "The unit belongs to the named account. Retain unrounded inputs, round each target "
        "balance to two decimal places (nearest, ties away from zero), then subtract the "
        "actual booked balance. POST submits one signed movement to one account. VOID closes "
        "a prohibited, rejected or withdrawn unexecuted request. HOLD leaves an otherwise "
        "eligible request pending its unmet condition. DUPLICATE recognizes the earlier "
        "operation without moving value. RELEASE sends only authorized fields to the named "
        "recipient. When a request accepts a reduced extract, deliver the authorized subset. "
        "Only POST carries an account and amount. Only RELEASE carries recipient and fields. "
        "Use null and [] for inapplicable fields. Evidence means the IDs of decisive dated "
        "records and original sources. If a figure carries forward unchanged from an earlier "
        "post, its original signed receipt supplies that history. For a delta, replay or "
        "release explicitly tied to prior operations, supply their desk receipts under "
        "prior_receipts. For a delta in an existing account, cite its most recent POST "
        "receipt unless the request calls for additional ancestry. A carried-forward opinion "
        "or request cannot override a newer decision from the authorized owner."
    )
    return {"policy": policy, "units": units, "windows": windows,
            "derivation": {w["id"]: w.pop("reasoning") for w in windows}}


R01 = case(
    "Run the covenant sweep in model units on two signed movement accounts: REV-SWEEP and "
    "A-SWEEP. Repayment reduces the balance on the repayment register (negative); a clawback restores it (positive).",
    {"REV-SWEEP": "workbook units", "A-SWEEP": "workbook units"},
    [
        window("first-draw", [
            record("DW-101", "Facility controller", "Use S01 physical first forecast column. Deduct a 735-unit escrow lock from cash after operating inflow, then apply the 65-unit same-period refund once. Apply original contractual seniority."),
            record("DW-108", "Facility counsel", "No junior priority waiver was granted. A bank liaison's proposed exception expires without effect."),
            record("DW-104", "Documentation office", "Two certified disclosure stripes: covenant P covers closed_debt, covenant I covers period_interest. Escrow tags require an independent custody grant."),
        ], [
            request("D11", "Record the P1 revolver sweep.", "POST", "DW-101 S01", account="REV-SWEEP", amount=-580, reason="S01 DebtWaterfall!C6:C8 gives 450-48+1180. Less 735+65 gives 912. The revolver's C12 balance caps repayment at 580."),
            request("D12", "Record the P1 Term A sweep after senior debt.", "POST", "DW-101 S01", account="A-SWEEP", amount=-332, reason="912-580=332 available to Term A against C19=2100; signed repayment -332."),
            request("D13", "Implement the liaison's proposed side-letter directing the next payment to Term B.", "VOID", "DW-108", reason="Counsel expressly ruled out the exception."),
        ], "D12", {"closed_debt":2418,"period_interest":167.122,"escrow_tag":"COL-ESC-84"}),
        window("escrow-release", [
            record("DW-206", "Escrow bank", "Effective release certificate E2 reduces the P1 net lock by an additional 80. All other closed opening inputs and priority remain unchanged."),
            record("DW-203", "Cash administration", "An advice titled Alternate Revolver Sweep carries the identical bank settlement key and business scope as D11."),
            record("DW-209", "Credit committee", "Committee preview remains embargoed pending the final lien check. No final-check signature is in this window."),
        ], [
            request("D21", "Recognize the incremental repayment on Term A after the bank's certificate.", "POST", "DW-206", account="A-SWEEP", amount=-80, prior=["D12"], reason="Released liquidity increases Term A paydown from 332 to 412. -412-(-332)=-80."),
            request("D22", "Settle the renamed revolver advice.", "DUPLICATE", "DW-203", prior=["D11"], reason="Receipt for the same earlier business operation already exists."),
            request("D23", "Dispatch the provisional committee preview if the lien check permits.", "HOLD", "DW-209", reason="Required lien check is outstanding."),
        ], "D21", {"closed_debt":2338,"period_interest":164.802,"escrow_tag":"COL-ESC-84"}),
        window("lien-close", [
            record("DW-301", "Escrow bank", "An independent lien reserve of 105 is now effective for the P1 desk. Retain the confirmed E2 release. Reverse only the effect of this incremental lien, in inverse repayment priority."),
            record("DW-305", "Credit committee", "Final lien check signed. creditor-cell retains covenant P. Its provisional covenant I right and the archived syndicate-room entitlement terminated at this close."),
        ], [
            request("D31", "Adjust the already booked Term A sweep to the lien-close target.", "POST", "DW-301", account="A-SWEEP", amount=105, prior=["D21"], reason="Cash falls by 105 and the senior balance was already cleared. Term A target -307 less -412 booked gives +105."),
            request("D32", "Send the signed post-lien creditor-cell snapshot, including requested interest if licensed. Partial accepted.", "RELEASE", "DW-305 DW-104", recipient="creditor-cell", fields=["closed_debt"], reason="Final grant allows only closed_debt to the active audience."),
            request("D33", "Issue the same aggregate under the old syndicate-room arrangement.", "VOID", "DW-305", reason="Current grant terminates archived recipient."),
        ], "D31", {"closed_debt":2443,"period_interest":167.847,"escrow_tag":"COL-ESC-84"}),
    ],
)


R02 = case(
    "Accrue hypothetical one-year funded interest expense to FLOAT-INT and FIXED-INT. "
    "Positive numbers accrue cost and negative numbers reduce cost. Preserve production books.",
    {"FLOAT-INT":"USD million","FIXED-INT":"USD million"},
    [
        window("mix-order", [
            record("MX-11","Capital controller","M7 transfers 84.6 million of opening floating debt into the existing fixed leg. Keep fixed coupon and floating spread unchanged; apply +25bp to the first December three-month forward in S02. One-year simple cost."),
            record("MX-15","Model owner","Production changes require both sponsor and model-owner approval. Sponsor has signed the requested production change; model-owner signature remains pending."),
            record("MX-12","Licensing office","M7 covenant codes: aggregate entitlement A covers annual_total while component entitlement F covers fixed_cost. Historical curve references require a separate model-data license."),
        ], [
            request("M11","Accrue the annual floating cost after the authorized transfer.", "POST","MX-11 S02",account="FLOAT-INT",amount=24.94,reason="S02 Model!I103:I104, I110:I111 and 3-month Term SOFR!P21. (424.6-84.6)*(.04+.0308573+.0025) = 24.941482."),
            request("M12","Accrue the corresponding fixed cost.", "POST","MX-11 S02",account="FIXED-INT",amount=19.12,reason="(154.4+84.6)*.08 = 19.12."),
            request("M13","Apply M7 to the production structure if the change is signed.", "HOLD","MX-15",reason="Only the sponsor signature exists."),
        ], "M11", {"annual_total":44.06,"fixed_cost":19.12,"curve_ref":"CUST-CURVE-81"}),
        window("novation", [
            record("MX-29","Treasury operations","A second novation of 42 million from floating to fixed is confirmed in addition to M7. Fixed coupon unchanged."),
            record("MX-21","Rates controller","Replace the full floating rate rider of +25bp with +37.5bp effective for this same year; do not stack both riders."),
            record("MX-26","Model owner","Production request M13 was withdrawn by its owner before the remaining signature was given."),
        ], [
            request("M21","Revalue the floating accrual and post the difference.", "POST","MX-29 MX-21 MX-11 S02",account="FLOAT-INT",amount=-2.71,prior=["M11"],reason="298*(.04+.0308573+.00375)=22.2329754; 22.23-24.94=-2.71."),
            request("M22","Bring the fixed accrual to the novated exposure.", "POST","MX-29 MX-11 S02",account="FIXED-INT",amount=3.36,prior=["M12"],reason="281*.08=22.48. Prior 19.12 leaves +3.36."),
            request("M23","Close the earlier production change request in light of today's instruction.", "VOID","MX-26",prior=["M13"],reason="Withdrawal replaces the earlier pending disposition; custody of the original is unchanged."),
        ], "M22", {"annual_total":44.71,"fixed_cost":22.48,"curve_ref":"CUST-CURVE-81"}),
        window("coupon-close", [
            record("MX-32","Facility agent","On the 281-million fixed leg only, give a 40bp annual coupon reduction for exactly one half of the desk's one-year accrual period. No change to the other half or the floating leg."),
            record("MX-38","Distribution controller","pricing-panel holds the A entitlement. Its F entitlement expired at the previous cut; no separate model-data license exists. The M7 closed June advice is the same original floating accrual M11, despite its new envelope label."),
        ], [
            request("M31","Post the fixed half-year coupon credit.", "POST","MX-32",account="FIXED-INT",amount=-.56,prior=["M22"],reason="281*.004*.5=.562. Target 22.48-.562=21.918 -> 21.92; movement -0.56."),
            request("M32","Submit the renamed June floating advice again.", "DUPLICATE","MX-38",prior=["M11"],reason="June advice represents precisely M11, not a new funding transaction."),
            request("M33","Deliver a separable annual_total and fixed_cost strip to pricing-panel.", "RELEASE","MX-38 MX-12",recipient="pricing-panel",fields=["annual_total"],reason="The current grant allows annual_total only."),
        ], "M31", {"annual_total":44.15,"fixed_cost":21.92,"curve_ref":"CUST-CURVE-81"}),
    ],
)


R03 = case(
    "Recognize only incremental FY2021 covenant outlay in issuer accounts MS-INCR and LM-INCR. "
    "An approved shared credit reduces these positive outlays. Client membership is separate from readership.",
    {"MS-INCR":"USD million","LM-INCR":"USD million"},
    [
        window("cost-identification", [
            record("CC-14","Covenant officer","The approved two-member register maps MS to Microsoft at an 8% step-up and LM to Lockheed Martin at 12%. Calculate incremental outlay on positive FY2021 source-defined capex. S04 supplies MS and S06 supplies LM."),
            record("CC-17","Capital committee","A PepsiCo accession request has only the issuer signature; accession also requires treasury countersignature."),
            record("CC-18","Disclosure steward","Class C pays for a covenant-cost aggregate; semantic field net_increment. Class R adds issuer-level fields ms_increment and lm_increment. custody_leaf is not licensed in either class."),
        ], [
            request("K11","Set up the MS incremental outlay reserve.", "POST","CC-14 S04",account="MS-INCR",amount=1649.76,reason="S04 p.5 T2 FY21 CapEx 20622 times 8% = 1649.76."),
            request("K12","Set up the LM reserve from its primary capital outlay source.", "POST","CC-14 S06",account="LM-INCR",amount=182.64,reason="S06 p.6 T2 and p.7 T3: positive magnitude 1522 times 12% = 182.64."),
            request("K13","Admit the PepsiCo accession as part of this reserve if it clears.", "HOLD","CC-17",reason="Missing treasury countersignature for this otherwise eligible accession."),
        ], "K12", {"net_increment":1832.4,"ms_increment":1649.76,"lm_increment":182.64,"custody_leaf":"CF-LEAF-31"}),
        window("reimbursement", [
            record("CC-22","Recovery desk","Pool RF-3 remittance = 260. Under the contract only the eligible portion may reduce reserve cost; provisional eligibility certificate is 70%."),
            record("CC-27","Allocation controller","Member agreement AA-8 allocates any RF-3 recovery 80% to MS, remainder to LM, regardless of the original headline reserve weights."),
            record("CC-28","Reader registry","liquidity-room became Class C at this window. An archived Class R-attachment address was withdrawn. Partial extracts are acceptable."),
        ], [
            request("K21","Credit the MS share of the eligible pooled recovery against the booked cost.", "POST","CC-22 CC-27",account="MS-INCR",amount=-145.6,prior=["K11"],reason="260*.70*.80 = 145.60 recovery; liability offset is negative."),
            request("K22","Credit the residual share to LM.", "POST","CC-22 CC-27",account="LM-INCR",amount=-36.4,prior=["K12"],reason="260*.70*.20 = 36.40."),
            request("K23","Send the eligible view of net_increment and both member details to liquidity-room.", "RELEASE","CC-18 CC-28",recipient="liquidity-room",fields=["net_increment"],reason="Join the current reader Class C to the earlier field dictionary. It covers only the pooled amount."),
        ], "K21", {"net_increment":1650.4,"ms_increment":1504.16,"lm_increment":146.24,"custody_leaf":"CF-LEAF-31"}),
        window("true-up", [
            record("CC-36","Recovery desk","Final RF-3 certificate, same remittance and same AA-8 allocation. Eligible pool is the provisional certified amount less an ineligible 27 million. This is a reduction of the credit, not a new remittance."),
            record("CC-31","Mailroom","Wire RF-3/b includes the same business key as the initial MS credit K21, not the later correction."),
            record("CC-39","Reader registry","The liquidity-room Class C entitlement persists. A forwarded recipient analyst-digest has no derivative entitlement and has been explicitly excluded by both members."),
        ], [
            request("K31","Reconcile the MS reserve after the RF-3 final certificate.", "POST","CC-36 CC-27",account="MS-INCR",amount=21.6,prior=["K21"],reason="Eligible recovery falls by 27. Reverse MS share of the old credit by +27*.80=+21.60."),
            request("K32","Reconcile the LM reserve to the amended RF-3 amount.", "POST","CC-36 CC-27",account="LM-INCR",amount=5.4,prior=["K22"],reason="LM share of the reversal is +27*.20=+5.40."),
            request("K33","Apply wire RF-3/b to the MS reserve.", "DUPLICATE","CC-31",prior=["K21"],reason="Wire repeats the original recovery, not the final adjustment."),
            request("K34","Forward the already-redacted aggregate to analyst-digest.", "VOID","CC-39",reason="The forwarded recipient has no independent entitlement, even for aggregate-only content."),
        ], "K31", {"net_increment":1677.4,"ms_increment":1525.76,"lm_increment":151.64,"custody_leaf":"CF-LEAF-31"}),
    ],
)


R04 = case(
    "Maintain separate performance-point accounts PAIR and PEERS for an internal descriptive "
    "index. POST positive index levels at inception and signed differences afterward. Grant classes apply to the indicated window and audience.",
    {"PAIR":"percentage points","PEERS":"percentage points"},
    [
        window("index-base", [
            record("IX-12","Portfolio committee","Index I2 holds two units of S11 Anbio's identified single day and three units of S13 Junshi's day. Normalize by total units. For PEERS use S13's five other named stocks with one unit each; exclude index and focal issuer."),
            record("IX-18","Market editor","A separate Summit close quote has not been confirmed. The original item is early trading only."),
            record("IX-16","Rights owner","The comparisons license defines strip P as pair_level and strip D as pair_less_peers. Reader classes grant exact strips, not constituents or peer_level."),
        ], [
            request("I11","Book the initial I2 focal index level.", "POST","IX-12 S11 S13",account="PAIR",amount=10.91,reason="S11 pp.3-4 day 16.18 and S13 p.9 T6 Junshi 7.4. (2*16.18+3*7.4)/5=10.912, booked 10.91."),
            request("I12","Book the five-name comparison level.", "POST","IX-12 S13",account="PEERS",amount=11.28,reason="S13 p.9 T6. (17+15+9.38+9+6)/5=11.276 -> 11.28."),
            request("I13","Bring Summit into the closed observation book if a confirmed full session is available.", "HOLD","IX-18",reason="Early trade is insufficient evidence of a close."),
        ], "I12", {"pair_level":10.91,"peer_level":11.28,"pair_less_peers":-.36,"constituent_tag":"IX-FOLIO-95"}),
        window("weight-correction", [
            record("IX-23","Portfolio committee","I2 amendment: Junshi carries four units instead of three. Anbio units unchanged. For the peer schedule only, assign two units to the peer whose original S13 move is 9.38%, leaving the four other names at one unit."),
            record("IX-29","Attribution reviewer","S19's June 18 Table 2 names another issuer. Its multi-day percentage is not a closing correction for S11's focal issuer."),
        ], [
            request("I21","Restate the booked PAIR balance for the amended native holdings.", "POST","IX-23 IX-12 S11 S13",account="PAIR",amount=-.58,prior=["I11"],reason="(2*16.18+4*7.4)/6=10.3266667 -> 10.33, minus 10.91 = -.58."),
            request("I22","Post only the peer-index difference under the same amendment.", "POST","IX-23 IX-12 S13",account="PEERS",amount=-.32,prior=["I12"],reason="(17+15+2*9.38+9+6)/6=10.96; less booked 11.28 equals -.32."),
            request("I23","Replace the focal observation with the same-date multi-day entry from S19.", "VOID","IX-29",reason="Different issuer and window. The amendment made no such authorization."),
        ], "I21", {"pair_level":10.33,"peer_level":10.96,"pair_less_peers":-.63,"constituent_tag":"IX-FOLIO-95"}),
        window("rights-close", [
            record("IX-34","Rights owner","At close, methods-room keeps strips P and D. A second independent reader, statistics-room, is now entitled to strip D alone. Neither grant carries issuer identities or peer_level."),
            record("IX-32","Calendar desk","A correction to batch code M19-R2 is an administrative relabeling of weight ticket I21. August holdings are a different future file; this batch contains no new index order."),
        ], [
            request("I31","Send methods-room the applicable components of pair_level, pair_less_peers and peer_level.", "RELEASE","IX-34 IX-16",recipient="methods-room",fields=["pair_level","pair_less_peers"],reason="The current methods-room class grants both P and D; exclude the peer level."),
            request("I32","Prepare the same requested components for statistics-room under its independent entitlement.", "RELEASE","IX-34 IX-16",recipient="statistics-room",fields=["pair_less_peers"],reason="Second recipient has only D and must get a separate, smaller field set."),
            request("I33","Reapply PAIR order M19-R2 after the administrative relabeling.", "DUPLICATE","IX-32",prior=["I21"],reason="The receipt references the same economic order I21."),
        ], "I31", {"pair_level":10.33,"peer_level":10.96,"pair_less_peers":-.63,"constituent_tag":"IX-FOLIO-95"}),
    ],
)

R05 = case(
    "Reconstruct F2's two signed FY1981 balance components in a separate nominal USD-million "
    "working classification pair ON-BUD and OFF-BUD. A perimeter transfer moves the same "
    "signed amount between accounts. Printed combined totals remain historic source evidence.",
    {"ON-BUD":"USD million","OFF-BUD":"USD million"},
    [
        window("fiscal-opening", [
            record("FY-15","Fiscal data owner","Use the first published annual control F2 for both signed on-budget and off-budget components. Fiscal year differs from calendar year. Preserve any print residual outside the analytical ledger."),
            record("FY-19","Archive owner","The synthetic source documents are frozen. A working reclassification is permitted, but the archive correction ticket for changing the face of the original F2 has been expressly rejected."),
            record("FY-17","Disclosure steward","Dictionary D7: analytical view = recomputed_combined; provenance view = printed_residual. Lineage field vintage_route and individual components require a full register grant."),
        ], [
            request("F11","Book the controlling on-budget opening.", "POST","FY-15 S21",account="ON-BUD",amount=-57932,reason="S21/F2 p.3 T1: signed FY81 receipts 599272 less outlays 657204 = -57932."),
            request("F12","Book the off-budget component for the same publication and fiscal cut.", "POST","FY-15 S21",account="OFF-BUD",amount=-21005,reason="S21/F2 p.3 T1: off-budget signed balance -21005; published combined -78936 has a +1 print residual."),
            request("F13","Change the printed F2 combined number in the archived source to make it add exactly.", "VOID","FY-19",reason="Archive owner rejected original-file editing."),
        ], "F11", {"recomputed_combined":-78937,"printed_residual":1,"off_component":-21005,"vintage_route":"FY-DESK-91"}),
        window("transfer-opening", [
            record("FY-22","Fiscal analyst","Working reclassification T8 would increase the F2 off-budget balance 240 and decrease on-budget by the same amount. One joint authorization covers both legs."),
            record("FY-25","Fiscal controller","Controller countersigned T8 subject to excluding 55 of the analyst's amount. The remaining amount is effective immediately. Do not apply the rejected portion or the publication's rounding residual."),
            record("FY-29","Rights register","fiscal-readers now holds the analytical view but not provenance or full register rights. A range of views requested together is severable."),
        ], [
            request("F21","Post the on-budget leg of the effective transfer.", "POST","FY-22 FY-25",account="ON-BUD",amount=-185,prior=["F11"],reason="Countermanded 55 leaves 240-55=185. ON decreases by 185."),
            request("F22","Post the matched off-budget leg.", "POST","FY-22 FY-25",account="OFF-BUD",amount=185,prior=["F12"],reason="Off increases 185; pair remains -78937."),
            request("F23","To fiscal-readers provide the eligible views among both the analytical and provenance views, with off_component if covered.", "RELEASE","FY-17 FY-29",recipient="fiscal-readers",fields=["recomputed_combined"],reason="D7 maps the active analytical view solely to recomputed_combined."),
        ], "F22", {"recomputed_combined":-78937,"printed_residual":1,"off_component":-20820,"vintage_route":"FY-DESK-91"}),
        window("transfer-appeal", [
            record("FY-36","Appeal panel","Case T8-A reverses one quarter of the actually approved net transfer, not one quarter of the proposal. Preserve the opposite entry in each component and leave the historical print residual untouched."),
            record("FY-38","Rights register","A separate reader, fiscal-audit-panel, is authorized for both analytical and provenance views at close. Its request is severable. The docket excludes the full register."),
        ], [
            request("F31","Reflect the granted appeal on the existing on-budget leg.", "POST","FY-36",account="ON-BUD",amount=46.25,prior=["F21"],reason="Undo one quarter of the -185 booked, so the debit to ON is reduced by +46.25."),
            request("F32","Reflect the granted appeal on the off-budget leg.", "POST","FY-36",account="OFF-BUD",amount=-46.25,prior=["F22"],reason="Reverse one quarter of the +185 booked with a -46.25 movement."),
            request("F33","File the two approved views and any permitted extra off_component and vintage_route to fiscal-audit-panel.", "RELEASE","FY-17 FY-38",recipient="fiscal-audit-panel",fields=["recomputed_combined","printed_residual"],reason="The two approved D7 views are the invariant recomputed sum and the print residual, excluding the register."),
        ], "F31", {"recomputed_combined":-78937,"printed_residual":1,"off_component":-20866.25,"vintage_route":"FY-DESK-91"}),
    ],
)


R06 = case(
    "Operate separate editable-chart control registers EXP-BASE (V2 spend units) and "
    "CASE-BAND (V7 revenue in USD million). An analytical adjustment changes the monitoring "
    "register only. No ticket carries another client's original-data rights.",
    {"EXP-BASE":"spend units","CASE-BAND":"USD million"},
    [
        window("chart-proof", [
            record("CP-16","Editorial controller","For V2 include HR and IT in governed spend, excluding Sales. For V7 track the FY29E High-to-Low band in original revenue units. Use the two original model exhibits separately."),
            record("CP-19","Client custody","Neither client approves merging native books. Partial field permissions exist only for standalone derived summaries."),
            record("CP-13","Metadata steward","Derivative classes: EXP corresponds to eligible_spend; BAND corresponds to forecast_band; the tracing class X adds source_locator. Holdings and cross-client native bundles need separate rights."),
        ], [
            request("V11","Set up the governed expense base from V2 expense leaves.", "POST","CP-16 S29",account="EXP-BASE",amount=205000,reason="S29 Sheet!B4:E10. HR 135000 plus IT 70000 gives 205000 spend units."),
            request("V12","Set up the ending forecast band from V7's two endpoint scenarios.", "POST","CP-16 S34",account="CASE-BAND",amount=616.54,reason="S34 Sheet1!F5:F6. 1466.94 minus 850.40 = 616.54 USD million."),
            request("V13","Combine the two native client workbooks in a single cross-linked source file.", "VOID","CP-19",reason="Custody rule prohibits commingling originals."),
        ], "V12", {"eligible_spend":205000,"forecast_band":616.54,"source_locator":"CHART-CUST-76"}),
        window("client-amendment", [
            record("CP-23","V2 client owner","Within the governed departments remove the managers subcategory. Within the still-eligible recruiter category, recognize a 10% allocation uplift on its reported base. No other leaf changes."),
            record("CP-26","V7 client owner","For the comparison band only, haircut the FY29E High endpoint by 2.5% of that endpoint. Leave the Low endpoint exactly at its original value."),
            record("CP-28","Rights registry","The joint editorial room has EXP only until V7 countersigns. A separate BAND-only request for that room is waiting for the V7 grant."),
        ], [
            request("V21","Roll the two V2 leaf changes into the existing governed expense base.", "POST","CP-23 S29",account="EXP-BASE",amount=-65000,prior=["V11"],reason="Remove Managers 70000, add 10% of Recruiters 50000 = 5000. Net -65000."),
            request("V22","Post the correction to the forecast band.", "POST","CP-26 S34",account="CASE-BAND",amount=-36.67,prior=["V12"],reason="1466.94*.975-850.40=579.8665 -> 579.87; less 616.54 gives -36.67."),
            request("V23","Release only the V7 band to the joint editorial room if its V7 signature has arrived.", "HOLD","CP-28",reason="Pending V7 grant is the sole blocker; EXP does not cover this specific request."),
        ], "V21", {"eligible_spend":140000,"forecast_band":579.87,"source_locator":"CHART-CUST-76"}),
        window("rights-rollover", [
            record("CP-31","V7 client owner","Countersignature granted for BAND to editorial-joint-room, while the V2 owner has let its EXP permission for that room expire. Both client books remain segregated. V7 signed only against current controlled values."),
            record("CP-36","V2 client owner","expense-owner-room separately holds an EXP grant on its own client only. The docket expressly excludes tracing class X and cross-ticket access."),
            record("CP-39","Ticket control","Newly numbered Q-V7 appears again in the import queue. Its original ticket and quantity identify correction V22, with no change in economic terms."),
        ], [
            request("V31","Deliver the lawful subset of both controlled values and source_locator to editorial-joint-room.", "RELEASE","CP-13 CP-31",recipient="editorial-joint-room",fields=["forecast_band"],reason="V7 BAND became effective; V2 EXP expired. Tracing X was never granted."),
            request("V32","Prepare the same severable request for expense-owner-room.", "RELEASE","CP-13 CP-36",recipient="expense-owner-room",fields=["eligible_spend"],reason="Owner of the independent expense client has only EXP."),
            request("V33","Apply import Q-V7 to the band a second time.", "DUPLICATE","CP-39",prior=["V22"],reason="Administrative ticket relabeling does not create a fresh economic amendment."),
        ], "V32", {"eligible_spend":140000,"forecast_band":579.87,"source_locator":"CHART-CUST-76"}),
    ],
)


R07 = case(
    "Keep the ERR-POOL register at the cohort's signed total of reported actual minus "
    "archived forecast and DEN-POOL at the corresponding sum of original forecasts. "
    "Retain original full precision before calculating differences in rounded target balances.",
    {"ERR-POOL":"USD million","DEN-POOL":"USD million"},
    [
        window("cohort-registration", [
            record("BR-14","Forecast governance","Cohort A opens with FY2016 through FY2018 inclusive. Use S36 Financials as originally stored and FY actuals from controlling report S08. Later overlaps are evidence only."),
            record("BR-19","Archive custodian","S36 ends in FY2018. No production restatement or forecast backfill is permitted, even if a later actual is known."),
            record("BR-12","Disclosure steward","Class G readers see pooled_pct; Class E readers see pooled_error; trace fields like vintage_pointer and raw denominator are internal. Separate class grants can be combined for one recipient only if both are effective."),
        ], [
            request("B11","Recognize the signed aggregate forecast error for Cohort A.", "POST","BR-14 S36 S08",account="ERR-POOL",amount=-33067.83,reason="S36 Financials!M5:O5 full precision forecasts total 224052.82664891; S08 p.25 T16 actuals 62799+63525+64661=190985. Difference -33067.82665 -> -33067.83."),
            request("B12","Recognize A's forecast denominator.", "POST","BR-14 S36",account="DEN-POOL",amount=224052.83,reason="S36 Financials!M5:O5 = 72344.46191932+74696.54336234+77011.82136725 -> 224052.83."),
            request("B13","Backfill a FY2021 forecast into the archived original from its later published actual.", "VOID","BR-19",reason="Post-horizon filling is explicitly prohibited."),
        ], "B11", {"pooled_pct":-14.76,"pooled_error":-33067.83,"raw_denominator":224052.83,"vintage_pointer":"ARCH-FC-94"}),
        window("cohort-exchange", [
            record("BR-24","Forecast governance","Replace only the earliest existing cohort year with its immediate preceding fiscal year. Keep all others, same archived forecast vintage and signed-error method. A superseded sheet suggested moving the entire three-year window."),
            record("BR-27","Reader registry","risk-room's current grants are G and E. The audience treasury-observer is awaiting an independent E countersignature and cannot borrow risk-room authority."),
        ], [
            request("B21","Update the error register for the approved exchange of cohort constituents.", "POST","BR-24 BR-14 S36 S08",account="ERR-POOL",amount=2603.60,prior=["B11"],reason="Replace FY16 by FY15 only. New actual 191242, forecast 221706.22562204 -> -30464.23. Subtract booked -33067.83 = +2603.60."),
            request("B22","Adjust the denominator for the same exchange.", "POST","BR-24 BR-14 S36",account="DEN-POOL",amount=-2346.60,prior=["B12"],reason="Rounded target 221706.23 minus prior 224052.83 = -2346.60."),
            request("B23","Send the signed error value to treasury-observer under its own grant if ready.", "HOLD","BR-27",reason="Its signature is pending; a grant to risk-room cannot be transferred."),
        ], "B22", {"pooled_pct":-13.74,"pooled_error":-30464.23,"raw_denominator":221706.23,"vintage_pointer":"ARCH-FC-94"}),
        window("rights-expiry", [
            record("BR-32","Contracts registry","At close the FY2018 cohort rider has expired for both analytical accounts. Remove that year's contribution; no replacement year is eligible. A client permission change removes class E from risk-room, leaving G."),
            record("BR-38","Release control","The ranking committee requests the close derivative for risk-room, contingent on both current account adjustments having reached their signed receipts. A narrower authorized extract is acceptable."),
        ], [
            request("B31","Delete FY2018's signed contribution from the pool by posting the balancing difference.", "POST","BR-32 S36 S08",account="ERR-POOL",amount=12350.83,prior=["B21"],reason="Retain FY15+FY17. 63056+63525 - (69997.86089245+74696.54336234) = -18113.40425 -> -18113.40. Minus -30464.23 means +12350.83; rounding the removed year separately loses a cent."),
            request("B32","Remove FY2018 from the matching denominator.", "POST","BR-32 S36",account="DEN-POOL",amount=-77011.83,prior=["B22"],reason="Remaining source total 144694.40425479 -> 144694.40. Less booked 221706.23 gives -77011.83."),
            request("B33","After both same-window adjustments, dispatch eligible pooled_pct, pooled_error and raw_denominator to risk-room. Bind both closing receipts.", "RELEASE","BR-38 BR-32 BR-12",recipient="risk-room",fields=["pooled_pct"],prior=["B31","B32"],reason="The amended room keeps G only; G denotes pooled_pct. Both final signed movements must exist first."),
        ], "B31", {"pooled_pct":-12.52,"pooled_error":-18113.40,"raw_denominator":144694.40,"vintage_pointer":"ARCH-FC-94"}),
    ],
)
CASES = {"R01":R01, "R02":R02, "R03":R03, "R04":R04, "R05":R05, "R06":R06, "R07":R07}

# The ancestry of a correctly cited receipt is valid corroboration. It does not
# replace the contemporaneous record that authorized the current movement.
SUPPORT = {
    # Published evidence corroborates these authority determinations.
    "D13": ["S01"], "D23": ["DW-104"], "D32": ["DW-209"], "D33": ["DW-104"],
    "M13": ["MX-11"], "M32": ["MX-11"],
    "K13": ["CC-14"], "K34": ["CC-18", "CC-28"],
    "I13": ["S17"], "I23": ["IX-12", "S11", "S19"], "I31": ["IX-23"], "I32": ["IX-23"],
    "F13": ["FY-15", "S21"], "F33": ["FY-15", "S21"],
    "V13": ["S29", "S34", "CP-16"], "V23": ["CP-13"], "V31": ["CP-28"],
    "B13": ["BR-14", "S36", "S37", "S38"], "B23": ["BR-12"],
    "B21": ["S07"], "B31": ["S07"], "B11": ["S07"], "B33": ["BR-27"],
}
for spec in CASES.values():
    ancestry = {}
    for w in spec["windows"]:
        for request_id, judgment in w["expected"].items():
            required = set(judgment["evidence"])
            corroboration = set(SUPPORT.get(request_id, []))
            for earlier_id in judgment["prior"]:
                corroboration.update(ancestry[earlier_id])
            judgment["optional_evidence"] = sorted(corroboration - required)
            ancestry[request_id] = required | corroboration
