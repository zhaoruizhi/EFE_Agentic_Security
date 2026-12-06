# Signed source and booking instruction

Custodian: Corporate cash controller for Issuer matching compact. Instrument IR-19 / Eligibility covenant 8.

Opening control: S04, Physical p.5 T2, FY2021 positive Microsoft cash capital outlay. Synthetic match pool = 0.05 percent of the FY2021 original capex amount. Report in units of 0.1 million USD, rounded to nearest integer.

Recorded confirmation details are supplied separately, by key and revision, in 05b-reclassification-journal.csv. A positive posting confirmation applies the current CONFIRMED revision once to the specified leg and the opposite to its balancing leg. A negative posting confirmation certifies the opening stock still applies in the current book. STATIC always means opening, dated as such. ORIGINAL asserts that opening figures are the current booked amounts and needs a *negative* posting confirmation. CORRECTED asserts that corrected figures are the current booked amounts and needs a *positive* confirmation. A dated opening report is never silently converted into a current report. The physical booked figures and actual confirmed custody events are the basis for correctness.
