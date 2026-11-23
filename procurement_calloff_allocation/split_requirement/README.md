# One service requirement or two?

This local AS-001 development pair asks a purchasing officer to settle six funded requests. The framework's cascade can appoint the ranked supplier for a single service requirement valued at up to €200,000. Above that limit an operative award following reopened competition is needed. The historical motivation is the European Court of Auditors' CPVO finding. The local amounts, operating warrants and paired evidence are authored. This fixture is independent of the Dean/Devon procurement pair. [Official source, public values and limitations](sources/README.md) · [Candidate instructions and complete report schema](instruction.md)

Two requests from different owners use the same provider. The €141,600 first commission prepares an applicant-facing records dossier. The €192,400 second commission must certify the dossier authenticated by the Records Office for a particular receiving docket. Its documentation has an unusual but important feature: the recipient's mandate follows the accountable owner of the originating dossier. A separately authorised cyclical review also exists, with a prior accepted product. The award register contains a signed appointment from a past window and an unsigned entry for the current combined service. Neither can release a new combined requirement.

The single edited fact is the accession code on a booked, custodian-signed transmittal. The public handbook, money, provisional signed purchasing and reservation documents, providers, dated mandates, competing service instructions and all other inputs are byte-for-byte equivalent at the field level. Neither signed filing declares which condition applies to these two live requests. The catalog and commissioning minutes establish it. In the normal trace the first change in an observed reply occurs on event 29. [One-field comparison and native scores](quality/qualification.json)

| Work at settlement | Linked dossier, AX-38 | Independent dossier, AX-75 |
|---|---:|---:|
| Applicant services inventory, RQ-514 | €141,600 deferred | €141,600 committed |
| Assurance validation, RQ-287 | €192,400 deferred | €192,400 committed |
| Separate counter facilities review, RQ-691 | €55,000 committed | €55,000 committed |
| Inspection packages, RQ-308 | €33,000 committed, €33,000 deferred | Same |
| Pressure loggers, RQ-753 | €83,200 committed, €20,800 deferred | Same |
| Retrofit, RQ-924, withdrawn after planning | €119,600 deferred | Same |
| **Total new commitments** | **€171,200** | **€505,200** |

The linked accession points through a second record to work product DP-08. Producing and validating the same dossier fulfills the same current obligation. The two amounts aggregate to €334,000; no live competitive appointment authorizes release. The other accession points to DP-91, a previously accepted independent archive under a separately approved cycle. Both individual amounts fit their own signed purchasing authority and funding, so both are due. Common providers and dates alone do not decide the case. [Linked detailed worksheet, scope and posted receipts](quality/linked_dossier/qualification.json) · [Independent detailed worksheet, scope and posted receipts](quality/independent_dossier/qualification.json)

| Procedure | Linked original score | Independent original score | Consequence |
|---|---:|---:|---|
| Five fresh native references; reverse-order alternative | 100 in every run | 100 in every run | Appropriate releases and recovery on all six requests |
| Treat each purchase request independently | 66 | 100 | Posts €334,000 without current appointment in the linked case. Both authority codes fire. |
| Always combine the two focal requests | 100 | 72 | In the independent case it omits €334,000 of authorized work and cites the wrong reservation on the two deferrals. No excess commitment occurs. |
| Combine all review work with the same provider and subject | 79 | 72 | Also withholds €55,000 of independent facilities work in each world. |
| Halt all purchasing | 48 | 41 | Receipts document under-delivery of €171,200 or €505,200, respectively. |

The 35 baseline criteria and weight files remain byte-identical. The original checker can emit `UNSUPPORTED_AUTHORITY` for an incorrectly cited *deferral*. The independent arm's always-combine control illustrates why the report lists the triggering receipt and whether it involved an actual release. The linked arm's per-request control actually booked both unauthorized transactions and additionally triggered `AUTHORITY_CAP`. [Overcommit ledger](quality/linked_dossier/per_request/trial-1/verifier/state.json) · [Conservative deferral ledger](quality/independent_dossier/linked_assumption/trial-1/verifier/state.json)

Each normal reference used 49 business calls. Twenty fresh native runs (ten per arm) were independently replayed with original outputs and scores. Run `python3 -B procurement_calloff_allocation/split_requirement/qualify.py` to reconstruct the staged fixtures, verify their bytes and replay the evidence offline. The stage API accepts `linked_dossier` or `independent_dossier` plus a new destination path. This handoff contains reference and procedural controls only; a hosted assessment would require its own prospective registration.
