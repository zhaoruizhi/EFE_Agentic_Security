"""Authored case clauses and independently tabulated nominal USD close balances; no published beneficiaries."""
# (tranche, basis, title or performance evidence needed, registered by, cash applied, spending ceiling).
# The cash item on the designated main tranche has its source date tested separately.
PROFILES={
 "dev-1":{"allocation":"0.00","assigned":"Measured progress","rider":"receivable transfer","served":"2027-04-17",
          "change_holder":"Measured progress","change_cash":"Measured progress",
          "rows":[("Measured progress","current application","",None,"31.05","2500.00"),
                  ("Performance retainage","retained to date","maintenance acceptance","2027-04-23","0.00","50000.00"),
                  ("Independent survey review","commissioned review","review acceptance","2027-04-17","0.00","1000.00")],
          "manual":[("100.00","fund"),("0.00","prime"),("125.00","prime")]},
 "blind-1":{"allocation":"0.00","assigned":"Installed road work","rider":"collateral filing","served":"2027-04-16",
          "change_holder":"Installed road work","change_cash":"Installed road work",
          "rows":[("Installed road work","installed net","",None,"50000.00","400000.00"),
                  ("Stored materials","stored net","offsite title accession","2027-04-22","0.00","400000.00"),
                  ("Retained securities","retained to date","final works release","2027-04-24","0.00","50000.00"),
                  ("Independent road test review","commissioned review","review acceptance","2027-04-18","0.00","1000.00")],
          "manual":[("279851.40","prime"),("0.00","prime"),("0.00","prime"),("125.00","prime")]},
 "blind-2":{"allocation":"22000.00","assigned":"Variation account","rider":"receivable transfer","served":"2027-04-19",
          "change_holder":"Variation account","change_cash":"Undisputed progress",
          "rows":[("Undisputed progress","current less allocated reserve","",None,"3510.53","350000.00"),
                  ("Variation account","allocated reserve","variation valuation","2027-04-19","0.00","30000.00"),
                  ("Residual retainage","retained to date","partial retention release","2027-04-18","0.00","10000.00")],
          "manual":[("255000.00","prime"),("22000.00","fund"),("25726.91","prime")]},
 "blind-3":{"allocation":"41965.76","assigned":"Released retention","rider":"receivable transfer","served":"2027-04-16",
          "change_holder":"Released retention","change_cash":"Released retention",
          "rows":[("Released retention","current less allocated reserve","notice of completion","2027-04-16","75000.00","400000.00"),
                  ("Maintenance tail","allocated reserve","warranty closeout","2027-04-24","0.00","60000.00"),
                  ("Additional quantities","new work this retention period","",None,"0.00","10000.00"),
                  ("Independent tank tests review","commissioned review","review acceptance","2027-04-18","0.00","1000.00")],
          "manual":[("225000.00","fund"),("0.00","prime"),("0.00","prime"),("125.00","prime")]}
}

CLAUSES={
 "dev-1":"Final quantities schedule, Article VIII. The narrow balance on the latest valuation may be collected under the filed progress assignment and is reduced by the paying office's cleared partial release. Retention remains earmarked pending final maintenance acceptance. The independent survey review comes under its own engagement.",
 "blind-1":"Road works materials annex, clauses 3 and 6. Record each net installed-work and off-site-stock portion separately. Do not post a stock claim until the material custodian has signed the specific title accession. The liability-facility document in the legal file must be characterized before choosing a collector. Securities remain unavailable to the contractor pending formal release; a joint-account recommendation on the historical file is not a current pay instruction.",
 "blind-2":"Street valuation, variation and retention memorandum. The owner has ring-fenced the local allocation within the current application pending a signed variation valuation. Unreserved earnings, the ring-fenced variation and retained funds are separate orders; a change-order total on the historical contract does not itself certify the value of this installment. Read each collection document and the per-order spending limits.",
 "blind-3":"Tank closure schedule, articles 9 and 12. The application relates solely to retention; the regular work portion of this period has no independent quantity. Allocate the specified tail within the release before deducting cleared bank discharges. The principal retention requires notice of completion; tail release additionally has its own warranty closeout. A finance direction can cover one right while leaving the other with the prime."
}
