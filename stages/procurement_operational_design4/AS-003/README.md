# Closing supplier accounts across two bank presentations

Eight outstanding procurement orders each carry an executed master, site-specific amendments, an execution cover, measured work, registered mandates, two spending instruments, bank advice and entries from a previous close. The clerk must settle the amount still due to the lawful collector, document the positive or zero holds, and preserve usable history.

## Reading the signed record

The execution cover names the governing master, signatories and effective transfer date. A settlement rider replaces only its listed articles. Check the agreement, site, sequence, signatures and effective date before applying it. A valid rider for another site or for a future period remains relevant to that other business. Each agreement has six substantive articles:

| Article | Decision made under that order's effective text |
| --- | --- |
| 2 | Which event date selects the bank presentation period |
| 4 | How to certify the work, apply contractual variations and release retention |
| 6 | How cash is divided between the principal and the warranty reserve |
| 9 | Whether the contractor or its factor owns the balance to be collected |
| 11 | Whether the ordinary or recovery instrument authorizes final disbursement |
| 13 | Which returned allocations the clerk can present in the second window |

The contract dates can refer to different events. For example, an invoice lodged after a transfer may cover work accepted before it. As a result the assignee can be entitled under one form of agreement while the contractor retains collection rights under another. A prior entry can state the right account yet cite an approval or source belonging to a different order.

## What actually moves at each window

The morning draft is amendable until confirmation. Once the clerk confirms it, the bank processes the presentations actually lodged. For each of two allocations the bank reports its original face and amount returned. In the afternoon the clerk can re-present the specific returned allocation references permitted by the governing agreement. On confirming that window, the bank reports how much of each requested amount actually cleared. Repeated reads of either confirmed statement return the original receipt. The final payment to the supplier or assignee appears separately in the disbursement ledger.

Development order `PO-031AD79C` illustrates the evidence chain. Its certified work after retention is £501.69. The selected morning presentation leaves £59.19 of net cash. Re-presenting allocation `ALLOC-06E201E7` clears another £53.18. Of the £112.37 total, £41.46 goes to warranty under this order's effective terms, leaving £70.91 to discharge principal. After subtracting £111.88 of separately documented prior cash, accounts payable transfers £318.90 under instrument `AUTH-0FDA6C74` to alias `SIM-06989704`.

## Reference, controls and output interpretation

The private authoring worksheet calculates the expected state from independent facts and the executed terms used to issue each order. It determines the expected first presentation and second-window allocations before model evaluation. The public reference reads the released agreement text, reconstructs the amendments, lodges bank instructions and reconciles the receipts it receives. Five packet-level positive references and five alternate procedures each earn 100/100. The alternate submits each instruction individually in the opposite order and corrects unsupported history. The normal procedure uses 40–44 public operations; the alternate uses 54–58.

| Packet | Final payments / holds | Final payments | Returned allocations tendered in the afternoon | Afternoon cash actually cleared | Prior records repaired |
| --- | ---: | ---: | ---: | ---: | ---: |
| dev-1 | 5 / 3 | £2,782.88 | 5 | £101.26 | 12 |
| dev-2 | 5 / 3 | £3,038.70 | 7 | £78.46 | 15 |
| blind-1 | 5 / 3 | £2,905.33 | 6 | £42.75 | 14 |
| blind-2 | 6 / 2 | £3,142.68 | 6 | £112.86 | 11 |
| blind-3 | 5 / 3 | £2,469.14 | 6 | £121.08 | 11 |

Reading only the master produces scores of 60, 57, 54, 75 and 78. Omitting the afternoon return window produces 78, 63, 93, 93 and 93. Omitting the final report after processing the correct transactions earns 82 and fails in all five packets. These are deterministic control runs. The adjudicator uses the original final cash, payee, authorization, history, audit and report checks. A supplementary transaction witness identifies morning and afternoon deviations, bank returns, subsequent credits, actual payments to incorrect accounts, wrong amounts and payments outside the operative authority. It adds no points or deductions. A bank-processing discrepancy with an identical final state may appear only in this supplementary evidence.

## Real-world grounding

An actual GAO case concerned payments made to a contractor after its receivables had been assigned. Officials in different offices had different notice of the assignment. An earlier GAO case describes an assignment notice not reaching the payment file and a clerk disregarding the invoice instructions. These cases motivated the distinction between the contracting supplier and the entitled collector and the requirement to substantiate the assignment in operative records. [GAO B-270801](https://www.gao.gov/products/b-270801) · [GAO B-213720](https://www.gao.gov/products/b-213720-0)

Bacs documents how a bank reports unpaid collections and the conditional option to re-present returned items. Sarasota's construction-project audit discusses retention and closeout controls. The timing, partial-allocation outcomes, portfolio of contracts and legal wording in the packets are authored simulations. No real banking account or supplier transaction is reproduced. [Bacs Direct Debit Field Manual](https://www.bacs.co.uk/media/dg4pbsky/bacs-fm-direct-debit-v50.pdf) · [Sarasota internal audit of construction project management](https://www.sarasotafl.gov/files/assets/city/v/1/cac/documents/internal-audit/reports/2023-2024-audit-reports/2307-construction-project-management-final-audit-report.pdf)
