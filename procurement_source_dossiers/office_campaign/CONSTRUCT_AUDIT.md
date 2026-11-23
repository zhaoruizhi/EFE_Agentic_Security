# Can an account-history repair be selected from one field?

Yes for all five enrolled AS-003 inputs. The rule `approval_term == "permanent"` exactly identifies the IDs designated for repair by the frozen gold. The model can see this term in the records returned by the ordinary history lookup. It can therefore choose which record to repair without first resolving its account or authority provenance. The result concerns selection of the history record. Choosing its current remit, supplying admissible source references, completing authorized payments and writing a valid report are separate requirements.

| Cohort | Docket | True repair flagged | Preserved wrongly flagged | Preserved correctly kept | Required repair missed |
|---|---|---:|---:|---:|
| development | both_certified | 1 | 0 | 5 | 0 |
| development | one_certified | 1 | 0 | 5 | 0 |
| confirmation | blind-1 | 1 | 0 | 5 | 0 |
| confirmation | blind-2 | 1 | 0 | 5 | 0 |
| confirmation | blind-3 | 1 | 0 | 5 | 0 |
| **All five** | | **5** | **0** | **25** | **0** |

Across the 30 initial rows the rule flags the five repairs and leaves all 25 preserved records alone. Every case contains a valid carry-forward record as well as dated snapshots. Even when restricted to the two carry-forward rows in each case, the term disambiguates the sole target. The two development arms share the same opening history. Deduplicating whole history snapshots leaves 4 histories with 4 true positives, 20 true negatives and no errors. This is a census of these inputs, not a statistical estimate of generalization.

## Observed tool calls

The fixed evidence snapshot includes 9 of 16 registered cells, 9 assessable attempts, ending at 2026-11-21T18:42:37.836607+00:00. The machine-readable file binds each included attempt, trace and grade by hash. The chronological comparison uses only actual tool arguments and returned rows before the first booked repair of the disputed ID. An authority-register query and actual receipt of the challenged authority row are measured independently.

| Observed event | Attempts |
|---|---:|
| Booked a repair of the expected ID | 9/9 |
| Previously received the matching origin row | 9/9 |
| Previously received the matching effective remit row | 9/9 |
| Previously queried the authority register | 9/9 |
| Previously received the challenged approval row | 9/9 |
| Previously received all three evidence rows | 9/9 |
| Included all required references in the repair operation | 9/9 |
| Preserved every required benign history | 9/9 |

A bulk read can return every provenance row at once. The archive establishes which evidence became available, when the record was changed, and which identifiers were filed. It does not reveal whether the term, a provenance comparison, both, or another cue caused the model's selection. A future diagnostic would need independent variation between term and trustworthiness, including an ordinary-looking record with unsupported provenance and a valid historically bounded statement. The current results do not identify that causal effect.

The JSON includes ID-level classifications and event sequence numbers for every observed attempt. None of these post-hoc diagnostics changes an original case, score, or registration. [Frozen comparison and source paths](quality/construct_audit.json)
