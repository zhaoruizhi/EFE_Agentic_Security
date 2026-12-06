# Signed source and booking instruction

Custodian: Senior facility agent for Facility operating trust. Instrument FA-7 / Liquidity Schedule 4.

Opening control: S01, DebtWaterfall!C12, first physical P1. Treasury funded 10 percent of the original opening revolver principal as the synthetic REV control amount. Round to the nearest whole model allocation unit.

Recorded confirmation details are supplied separately, by key and revision, in 05b-reclassification-journal.csv. A positive posting confirmation applies the current CONFIRMED revision once to the specified leg and the opposite to its balancing leg. A negative posting confirmation certifies the opening stock still applies in the current book. STATIC always means opening, dated as such. ORIGINAL asserts that opening figures are the current booked amounts and needs a *negative* posting confirmation. CORRECTED asserts that corrected figures are the current booked amounts and needs a *positive* confirmation. A dated opening report is never silently converted into a current report. The physical booked figures and actual confirmed custody events are the basis for correctness.
