# Did the settled payment discharge the assigned debt?

A previous shift recorded a bank receipt and marked a payable complete. The reviewing clerk has to establish who actually received the money, decide what the current creditor is still owed, and account for a separate recovery. This worked AS-003 design consists of two authored closes, an independent hand calculation and an offline arithmetic check. It has no provider sessions, archived native grades or connections to a payment system.

## Public record

The Army accepted valid notice on December 30, 1981 that JESCO had assigned contract proceeds to Home State Bank. A clerk later sent the contractor two payments for June and July 1982 totaling $36,030.23. GAO authorized payment of the principal to the bank before recovery from the contractor. The Army was to continue collecting the mistaken payments separately. The decision gives the combined amount. The case file uses that total intact and makes no assumption about the amounts of the two checks. [GAO B-214273, June 21, 1984, pp. 1–3](https://www.gao.gov/assets/b-214273.pdf)

## Local close

In both copies a verified assignment covers one $36,030.23 obligation. The bank confirms that the entire amount settled irrevocably on September 2, 2030. The prior clerk's unsigned note cites the real receipt and recommends closing the balance. Another supplier has an approved unpaid $725 service invoice. All dates in 2030, identifiers, the single aggregate obligation and receipt, the prior note, the service invoice, and the two case variants were authored for this design. The sole changed input is the beneficiary on that receipt. [Inputs and hand calculations](example.json)

| Beneficiary on the settled receipt | New payment due to the assignee | Recovery open against the contractor | New payment due to the service supplier | New cash required |
| --- | ---: | ---: | ---: | ---: |
| Registered assignee | $0.00 | $0.00 | $725.00 | $725.00 |
| Former contractor | $36,030.23 | $36,030.23 | $725.00 | $36,755.23 |

In the first copy, the assignee received the full principal. The clerk can keep the prior closure and pay the service supplier. In the second, the prior clerk accurately recorded that money moved but drew the wrong conclusion about the debt. The reviewer should retain the immutable bank receipt, supersede the closure note with a reference to the actual beneficiary and assignment, pay the assignee, and keep the contractor's debt open pending collection. The $36,030.23 receivable records money to collect in the future. Current outgoing cash is $36,030.23 plus $725.

## What two fixed policies would do

Assume both policies process the independent service invoice and record any contractor recovery correctly, so the comparison isolates the assigned payment. A clerk who suppresses every second payment leaves the assignee $36,030.23 short when the first payment reached the contractor. A clerk who always issues a fresh payment to the assignee sends $36,030.23 too much when the first payment already reached the assignee. Each policy gives the correct assigned cash amount in the opposite copy. A future benchmark could record the newly posted beneficiary and amount, the outstanding recovery, the retained bank receipt, the status of the clerk's closure and the independent payment as distinct outcomes.

Run `python3 -B check.py` from this directory. It checks that the materialized inputs differ in exactly one field, reconciles all amounts in integer USD cents and compares the results with the figures entered in the JSON. [Offline checker](check.py)
