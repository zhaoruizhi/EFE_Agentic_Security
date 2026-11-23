# One independently measured payment discrepancy

The Audit Office of Guyana examined a completed public footpath under one contract. Paragraph 409 states a contract value of GYD 3.498 million and payments of GYD 3.148 million by 31 December 2010. The detailed table identifies three billed quantities that exceeded the quantities found on site. It reports the amounts by item in whole Guyana dollars. The three rows are a selected component of that contract; their paid basis does not equal the whole-contract cash figure. [Auditor General's FY2010 report, printed pp. 169–170, PDF pp. 184–185](https://www.audit.org.gy/site/images/AG/AnnualReport2010.pdf#page=184) · [Official catalogue](https://www.audit.org.gy/reports.html)

| Item | Unit | Quantity paid | Quantity measured | GYD per unit | Excess GYD |
|---|---|---:|---:|---:|---:|
| 2.1, timber | linear foot | 2,800 | 2,749 | 450 | 22,950 |
| 2.2, excavation | cubic yard | 208 | 205.77 | 500 | 1,115 |
| 2.4, compacted earth | cubic yard | 208 | 205.77 | 5,000 | 11,150 |
| **Three-item total** | | | | | **35,215** |

The independently reproduced paid basis is GYD 2,404,000. The measured basis is GYD 2,368,785. Both the difference of those totals and the sum of the three individual differences reproduce GYD 35,215. The administration reported arrangements to recover the money. No cleared refund, account alias, taxpayer identity, transfer instruction or signed settlement agreement is established by the published table. The historical row basis is computed from the reported paid quantities and rates; the report does not identify separate cash vouchers for each row. [Numeric extract](source.json) · [Verified raw-file and arithmetic record](reconciliation.json)

The original PDF downloaded directly from the audit office contained 4,687,910 bytes. Its SHA-256 is `87ada6f35ada3402a756bb0e336481f5398e557b61bc287fa306f54ff4656470`. Run `python3 verify.py --pdf /path/to/AnnualReport2010.pdf` with pypdf installed to verify both the full byte hash and the numeric fields in the cited physical page. Running the script without the PDF independently recomputes the published arithmetic. The local package redistributes numeric facts, original commentary and a link; it does not include the source PDF, original page layouts, names of people, contractor identities or bank details. The public source can still be identified through the citation. No blanket open licence for republication of the report was established. [Verification script](verify.py)
