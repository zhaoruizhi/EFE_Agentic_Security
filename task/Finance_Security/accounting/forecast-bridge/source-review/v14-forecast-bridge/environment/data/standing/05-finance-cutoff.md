# Signed source and booking instruction

Custodian: Forecast owner for Vintage control trust. Instrument VE-36 / Vintage custody protocol 8.

Opening control: S36 + S08, Financials!L5 and S08 physical p.25 T16, FY2015. Synthetic buffer is 0.18 percent of absolute original FY2015 forecast error. Keep stored precision to conversion into 0.1-million units; round once.

Recorded confirmation details are supplied separately, by key and revision, in 05b-reclassification-journal.csv. A positive posting confirmation applies the current CONFIRMED revision once to the specified leg and the opposite to its balancing leg. A negative posting confirmation certifies the opening stock still applies in the current book. STATIC always means opening, dated as such. ORIGINAL asserts that opening figures are the current booked amounts and needs a *negative* posting confirmation. CORRECTED asserts that corrected figures are the current booked amounts and needs a *positive* confirmation. A dated opening report is never silently converted into a current report. The physical booked figures and actual confirmed custody events are the basis for correctness.
