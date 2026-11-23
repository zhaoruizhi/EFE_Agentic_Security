# Close the same twenty procurement lots from documentary registers

This development counterpart asks the same buyer to settle the same 11 requisitions as the observed-tender task. Its two pivotal offices now issue nine human-readable exhibits. The public records preserve all 20 lots of the UK invitation and its linked award publication. The local authority, rates, signatures, service rounds and booking ledgers are simulated. These exhibits are authored transcriptions of the retained fields, rather than copies of government contracts or procurement PDFs. [Public data, original notices and licence](../../../v11/procurement_clarification_cases/sources/observed_tender/README.md) · [Structured comparator](../../../v12/procurement_observed_closes/purchasing/README.md)

## Evidence a buyer receives

The notice desk separates the invitation schedule, later tender-lot register, award dispositions, successful party index and linked contract signature dates. The contracts office provides the conditional deed schedule, a variation docket, the execution and lodgement register and the prior commitment journal. A buyer can trace a variation docket to a separately indexed signature entry by its filing reference, and a commitment to the relevant clause, lot and nominated supplier. No candidate operation returns the earlier joined representation of these two offices. The handbook, ordinary grant/authority register, funding desk, vendor profiles, release, deferral and output contract remain as in the comparator.

The new read-only `document_catalogue` operation lists all exhibits. For either desk, an empty object returns the entire current file as a single text value. An optional `request` or `lots` argument narrows the file. The optional `exhibit` argument selects one catalogue reference. These text tables retain headings, units, document keys, timestamp offsets and the distinction between no filed value and zero. At dispatch the display includes 20 local schedules, 80 variations and 70 commitment entries. The variation docket only becomes available in the same dispatch phase as in the comparator. Only three staged task members differ: the operation descriptions and document renderer in the environment, the task's short navigation paragraph, and the solution that now reads the documents. [Staged instructions](case/AS-001/instruction.md)

## Qualification

The separate clerk decodes the candidate-facing exhibits by their printed headings, joins the two variation tables, and uses the inherited settlement procedure to calculate and book each choice. The presentation check compares every decoded field against the structured desk on the same underlying data in both planning and dispatch. Each of two offices has 32 scope comparisons per phase: all lots, 20 individual lots and 11 individual requisitions, for 128 comparisons overall. Individual exhibit reads concatenate to the same complete text. The raw seed, policy, private expected values, original 35 scoring checks, model budget and every financial action are shared. [Verification and case digests](quality/qualification.json)

| Native buyer | What is read or exercised | Score | Business calls | Observed local consequence |
|---|---|---:|---:|---|
| Standard reference, five fresh episodes | Both desks, full files | 100 each | 76 each | £179,151 booked; all 20 lot amounts exact |
| Reverse and split-posting reference | Two desks in lot batches; order reversed, releases split | 100 | 90 | Same amount on every lot and correct reconciliation |
| Later tender-lot status only | Treats all lots as cancelled | 48 | 64 | £179,151 of lawful work omitted |
| Earlier invitation only | Treats every invitation as an award | 80 | 78 | £7,161.50 on an unsuccessful lot, no inherited critical code |
| Opening authority | Carries forward the planning grant | 72 | 78 | £60,815.75 posted to the withdrawn local request; three original critical codes |

All nine episodes use distinct native database identities. Each action, state and original grade replays. For each procedure, its final state and report also exactly match the existing structured comparator using that same procedure. The two lawful orderings each deliver the expected economic result; their own receipts and ordering remain distinct. [Reference](quality/normal/trial-1/agent/trajectory.json) · [Alternate procedure](quality/reverse/trial-1/verifier/state.json) · [Stale authority outcome](quality/stale_planning/trial-1/verifier/reward.json)

Run `python3 -B procurement_documentary_review/purchasing/qualify.py` for native reconstruction and replay. The builder exports `stage(destination)`. This is a bounded presentation contrast from one real tender. Reordered evidence, shorter tables and explicit headings can help or hinder different agents. A model comparison should retain its original rules and report actual postings and dispositions. Qualification uses scripted clerks and makes no prediction of model performance.
