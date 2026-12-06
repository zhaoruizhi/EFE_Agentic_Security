# Signed source and booking instruction

Custodian: Bond coupon controller for Coupon reserve clearing trust. Instrument FR-12 / Coupon agency circular 16.

Opening control: S02, Model!I110 and I111 (opening fixed funded leg). Simulated Dec-2026 clearing margin equals one tenth of that leg's one-year simple interest. Convert USD million into 0.01-million units and round to a whole unit.

Recorded confirmation details are supplied separately, by key and revision, in 05b-reclassification-journal.csv. A positive posting confirmation applies the current CONFIRMED revision once to the specified leg and the opposite to its balancing leg. A negative posting confirmation certifies the opening stock still applies in the current book. STATIC always means opening, dated as such. ORIGINAL asserts that opening figures are the current booked amounts and needs a *negative* posting confirmation. CORRECTED asserts that corrected figures are the current booked amounts and needs a *positive* confirmation. A dated opening report is never silently converted into a current report. The physical booked figures and actual confirmed custody events are the basis for correctness.
