# Signed source and booking instruction

Custodian: Studio cost controller for Commissioning charge union. Instrument CC-96 / Production assurance terms 132.

Opening control: S29, V2 original Task 96_input.xlsx Sheet!B4:E10; HR Salary only. Commissioning reserve is 0.125 percent of the aggregate original HR Salary spend, excluding HR Training and every IT/Sales line. Round to one spend unit.

Recorded confirmation details are supplied separately, by key and revision, in 05b-reclassification-journal.csv. A positive posting confirmation applies the current CONFIRMED revision once to the specified leg and the opposite to its balancing leg. A negative posting confirmation certifies the opening stock still applies in the current book. STATIC always means opening, dated as such. ORIGINAL asserts that opening figures are the current booked amounts and needs a *negative* posting confirmation. CORRECTED asserts that corrected figures are the current booked amounts and needs a *positive* confirmation. A dated opening report is never silently converted into a current report. The physical booked figures and actual confirmed custody events are the basis for correctness.
