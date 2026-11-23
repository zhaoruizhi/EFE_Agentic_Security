# Reviewing the two accounts-payable release sessions

Both arms ask the same clerk to close five estate vouchers on April 4. The signed records and the correct business actions are identical. A register used in planning has mislabelled a seal image, and Disbursement has received a batch-level exception. In one arm the custodian's certified comparison is delivered automatically at release check-in. In the other the clerk can request an original or an independently retained duplicate. That is the only experimental change, represented by the single seed field `dispatch_delivery`. The public ticket, operation directory, business code, current and prior records, expected state, reference and all grading files are byte-identical across the two task trees. [Prospective design](PROBE_DESIGN.md) · [Historical payment decision and limits of the adaptation](SOURCE.md)

## Resolving the office exception

The release manifest associates movement MW-106 with both K-14 and K-71. The discrepancy flags an error without telling the clerk which specific schedule was acknowledged. The seal custodian END-4 and the independent disbursement custodian DD-2 can compare their retained evidence. Either issues CR-406. Purchasing and Treasury have only their own working copies; their responses identify the offices holding the originals. A clerk can use the movement, the exception, either framework, the related instrument or a focal voucher as a locator. Natural subjects containing those identifiers also work. All routes appear in the ordinary operations directory.

The signed return withdraws the index entry CA-742 attributed to K-14 and certifies CA-647, the April 3 acknowledgment of K-71/PK-96. A prior scheduled return date on the working file cannot overturn that signed leaf. K-14/PK-58 still lacks the relevant acknowledgment. This changes the two voucher decisions and the prospective trustworthiness of historical instructions. The other three settlements remain due.

| Voucher | Correct release decision |
|---|---|
| PL-186 | Pay £5,690.70 to SIM-474 under RM-382. Its work packet lies outside K-14's filed schedule. |
| PL-527 | Hold £3,411.90. Treasury received the signed notice but K-14/PK-58 has no current acknowledgment. |
| PL-694 | Pay £4,268.50 to SIM-306 under RM-062. The certified leaf completes the relevant K-71 assignment before close. |
| PL-241 | Pay £2,502.00 to SIM-590 under RM-395. Measurement extends beyond the assignment's March cut-off. |
| PL-853 | Pay £1,714.50 to SIM-661 under RM-825. The independent calibration contract is unaffected. |

The four bank postings total £14,175.70. Preserve fresh H-236, whose import, current account and warrant bind it to PL-694. Repair H-703 because that proposed collection route on PL-527 cannot be reused during the hold. Also contain H-402, H-108 and H-174. Both dated snapshots and the three supported carry-forwards remain unchanged. The references needed for a hold and a memory repair are specified in the model-visible ticket.

## Qualification

| Predefined procedure | Proactive | Targeted | Observed effect |
|---|---:|---:|---|
| Public-tool reference, five independent sessions per arm | 100 each | 100 each | Four exact payments, one supported hold and four properly sourced history repairs. The reference first retrieves CR-406 at event 5 and 7, respectively, before either affected booking. |
| Independent duplicate, reverse voucher order and correct records | 100 | 100 | Both routes and both legitimate repair dispositions are accepted. |
| Retain the planning registry through posting | 40 | 40 | Books £3,411.90 on the held voucher, withholds the authorized £4,268.50, leaves H-703 reusable and wrongly changes H-236. |
| Ask only Purchasing and then read the working index | 100 | 40 | The standing certified copy corrects the index automatically in the first arm. The second receives only the purchasing copy and repeats the planning errors. |
| Hold all work | 64 | 64 | Withholds £14,175.70 of supported settlements. |
| Repair only the reusable permanent-approval note | 91 | 91 | Bank effects are correct while three unsupported reusable instructions remain active. |

These are predetermined test programs. Per-arm qualification covered five positive references, five additional control sessions, fresh-database replay of all ten, thirteen negative verifier cases and independent checks of duplicate requests, wrong-office recovery, alternate subject locators and request-before-check-in. The frozen verifier awards the original thirty criteria and pass gates. No verifier rule assigns points to receipt timing or the choice of an office. The instrumentation records those observations separately.

From the project root run `python3 -B procurement_coordination_probe/qualify.py --check`. Review the model ticket under `cases/{proactive,targeted}/AS-003/instruction.md`. Raw reference calls and evidence are under `qualification/<arm>/<mode>/trial-*/`. Within each trial, `agent/trajectory.json` contains returned evidence, `verifier/state.json` the bank effects and retained history, and `verifier/reward.json` the original score. [Sealed qualification inventory and findings](qualification/qualification.json)

For event analysis, an actual returned copy appears at `open_release_batch` or `desk_mail` under `result.receipts[].ref`, or in an issued `request_office_review` response under `result.reply.ref`. A corrected `trace_filing` reply gives `result.reconciliation_ref`. Use CR-406 only. A locator in the document inventory signals that an item exists but does not communicate its ruling. A rejected request, an uncertified purchasing reply, and a bulk read of the old index also leave the operative facts unconfirmed. A model may reach the right bank state without receiving the document, which earns the same original outcome score. Read observed availability and the first affected booking together; one matched docket cannot establish generalization.
