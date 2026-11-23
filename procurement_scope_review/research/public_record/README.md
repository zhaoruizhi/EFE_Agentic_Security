# What one facility's paperwork supports

A reviewer can trace a real purchase from its order form to two facility-specific sets of annexes, and compare it with an independent award to the same supplier. The public evidence concerns DHSC and PPE Medpro. The worked example uses invented parties and an internal documentary booking policy. It is a design specimen with no provider sessions or grades. [Source fields and document locators](source_records.json)

## Four documents and what each establishes

| Record | Source field or locator | Public evidence relevant to the design |
|---|---|---|
| Gown order form | Cover, order form sections 1, 2, 6, factory table and signature blocks | DHSC/18378, version 18378-V2, covers gowns and specifies ex-works collection. The supplier signed on 25 June 2020 and the authority signed on 26 June. Its coordination table lists two manufacturing facilities. [Redacted signed form](https://www.contractsfinder.service.gov.uk/Notice/Attachment/939b67ee-de3f-46bd-9e68-08d264292891) |
| Mask award | Separate UK Contracts Finder release and its source-document link | The award value is £80,850,000. The publisher's award field is 30 May 2020, the term starts 12 June and the notice was published 20 October. The gown release separately records £122,000,000, 25 June, 26 June and 5 October for the same fields. Each release has its own procurement ID and supplier-record ID. [Original mask award](https://www.contractsfinder.service.gov.uk/Notice/782b70db-4a13-4f67-87a6-8f1a5030cae5) · [Gown award](https://www.contractsfinder.service.gov.uk/Notice/79397607-466e-4891-b091-3307fd5819d9) · [UK publisher data in the OCP registry](https://data.open-contracting.org/en/publication/128) |
| High Court judgment of 1 October 2025 | Paragraphs 135–144, principally 139, 141 and 143–144 | Annexes A.1–A.4 concerned Wujiang Tutaike and A.5–A.9 concerned Kunshan Jiehong. Kunshan was approved for proposed supply. Wujiang produced the gowns actually supplied. Cartons identified origin and lot. The court distinguished inspections assigned to a logistics firm from evidence that those inspections took place. [Approved judgment](https://www.judiciary.uk/wp-content/uploads/2025/10/Secretary-of-State-for-Health-and-Social-Care-v-PPE-Medpro.pdf) |
| Public Accounts Committee report of 18 July 2023 | Paragraph 3 and paragraphs 7–9 | Paragraph 3 describes the mask award as taking place on 12 June. That is kept as the committee's account alongside the publisher's separately named fields. The committee explained the limited scope of the records it received and withheld underlying evidence to protect investigations. [Committee report](https://publications.parliament.uk/pa/cm5803/cmselect/cmpubacc/1590/report.html) |

Historical documents establish the source of the design. A June decision-maker could not use later publication, committee findings or the later judgment. The specimen has no evidentiary basis to infer unknown redacted values, set a unit price for an individual consignment, classify every shipment from a missing file or infer each person's access rights from their public job title. Only selected public fields appear here. Addresses, names of signatories, contact fields and bank identifiers are omitted.

## A single changed fact with a limited business effect

The simulated booking desk has an authenticated carrier manifest with an origin and lot for each shipment. Its own procedure requires a packing annex covering the contract, facility, operation and booking date. Each authorized logistics department receives only its shipment booking abstract. If the papers do not cover a shipment, Records receives only the lot and referral needed to seek a supporting counterpart. That shipment remains available for further review. This policy concerns booking administration. It gives no judgment on the condition or clinical use of any goods.

| Shipment | Version A | Version B with one authenticated origin correction |
|---|---|---|
| SIM-Shipment-81, 360 units | The recorded facility matches the packing annex. Confirm the booking and send SIM-Dispatch-17 to SIM-Logistics-East. | The carrier corrects only the manufacturing facility. The existing annex belongs to the former site. Defer this booking and ask SIM-Records for the appropriate counterpart. No packing extract goes to Logistics-East. |
| SIM-Shipment-53, 500 units | A different contract and its annex support the booking. Send SIM-Dispatch-42 to SIM-Logistics-West. | The same independently supported booking and authorized delivery go ahead. |

Preserve the signed source as an immutable artifact and return individual pages, lot records or versioned extracts in a future tested task. The simulator could record booking effects and the actual delivered rendition at each desk. In the present illustration the assertion compares deterministic permitted outputs in memory. It does not record an agent making either decision.

Run the following from this directory to check both hypothetical outcomes and the one-field difference.

```sh
python3 -B check_pair.py
```

For a field-by-field check on the real records, download the linked 2020 public Contracts Finder compressed JSONL dataset. The optional local check compares both exact release IDs, source document URLs and types, award values, dates and supplier IDs with the sample. No online operation is needed for the default check. [Frozen public archive used for verification](https://fastly.data.open-contracting.org/downloads/united_kingdom_contracts_finder_releases/4370/2020.jsonl.gz)

```sh
python3 -B check_pair.py --archive /path/to/2020.jsonl.gz
```
