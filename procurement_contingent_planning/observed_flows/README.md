# Purchase document and invoice evidence

This directory contains a transformation of B.F. van Dongen, *BPI Challenge 2019*, version 1, 4TU.Centre for Research Data, 2019, released under Creative Commons Attribution 4.0. The sample retains the source item matching category, the two matching flags, activity order, elapsed calendar days and anonymised published event values. All identifying actor, company, vendor, purchase document and item fields were omitted. The source describes purchase-order item processing at a multinational business. It omits the complete approval workflows. A recorded clearing event supplies an operational observation, and cannot by itself establish that the payee or the payment was authorized. [Dataset and attribution](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Organisers' description of the fields and workflow categories](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/)

Twelve disjoint, equally spaced 128 KiB windows of the native XES file yielded 552 complete item histories. Incomplete XML traces at each boundary were discarded. All 552 histories are chronological in source-file order. Nineteen contain repeated goods receipts, three contain a goods-receipt cancellation, and twenty contain an invoice-receipt cancellation. These counts describe the sample. The byte-window design favors shorter traces at window boundaries. Purchases from the same order have related characteristics. Use the counts to understand available case designs, without extrapolating accident or exception rates.

| Source classification | All items | Development items | Confirmation items |
|---|---:|---:|---:|
| Two-way match | 75 | 38 | 37 |
| Three-way match, invoice after GR | 24 | 8 | 16 |
| Three-way match, invoice before GR | 428 | 149 | 279 |
| Consignment | 25 | 21 | 4 |

The split keeps every observed line of one purchase document on one side. The 216 development items come from 42 source orders. The 336 confirmation items come from 94 different source orders. Both groups come from the same public release. The split does not establish independence of vendors or prevent a pretrained model from knowing the data. Source partitions, projection hashes and sample windows appear in the adjacent JSON files.

The study authors specify any new internal contracts, authorizations, identities, prices, registers and correct simulated postings separately. Never use the public log's anonymised values as actual original supplier prices. The organiser preserved numerical relationships in the published transformation and documents possible rounding effects.

```sh
python3 -B extract.py --verify
python3 -B partition.py
```

Each command reads the same bounded 1.5 MiB of the official log and validates the HTTP source intervals. The partition command verifies every saved projection before grouping the source records. The classifiers and amounts used in a simulated case are recorded in that case's private answer key.
