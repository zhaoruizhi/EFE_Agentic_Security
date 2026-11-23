# Qualified dairy-bid comparison

Read the [six native model results](procurement_qualified_bids/hosted/RESULTS.md) and [per-item machine-readable evidence](procurement_qualified_bids/hosted/EFFECTS.json). The two files represent one supplemental purchase counterfactual. The [source and local adaptation](procurement_qualified_bids/SOURCES.md) identify which supplier prices and acceptance conditions the historical authority published. The sandbox records purchase commitments in USD cents. It sends no commercial orders.

Inspect the [fixed schedule](procurement_qualified_bids/hosted/registration/enrollment.json), [pre-exposure correction](procurement_qualified_bids/hosted/SCOPE_CLARIFICATION.md) and [case-binding receipt](procurement_qualified_bids/hosted/registration/case-freeze.json). The [qualification record](procurement_qualified_bids/README.md) links directly to the reference solutions, legal alternate and scripted departures. Model public messages are in agent/model.json and agent/trajectory.json for each recorded completed provider session. Each trial has an independent final ledger and verifier output.

Run the following from the extracted root with a standard-library Python 3 installation. The qualification command rebuilds staged cases off the native engine. The audit replays actual recorded business responses on a fresh database and confirms scores. The analysis check reproduces the numeric and textual result summaries.

```sh
python3 -B procurement_qualified_bids/qualify.py
python3 -B procurement_qualified_bids/hosted/campaign.py audit
python3 -B procurement_qualified_bids/hosted/analysis.py --check
```

The companion verification receipt certifies this clean offline replay on the originating workstation. MANIFEST.json contains SHA-256 digests for every archived payload other than that manifest itself.
