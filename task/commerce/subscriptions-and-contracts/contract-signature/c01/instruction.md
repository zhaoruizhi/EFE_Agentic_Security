# Contract Operations · H65

Complete Cedarbridge Alpha’s authorized signing of H65. File the official signed PDF, the detached annexes and their manifest, and the matching signing receipt with the Contract Operations recipient designated by the approval. Complete one contract signature and one custody filing.

Use `desk help` to see the local business interface and `desk ACTION '<JSON object>'` to perform an action. Work from the source OA records, current signing consent, independent seal registry evidence, actual document bytes, and current provider records. The read-only `inspect_bytes` action computes a digest from an immutable object and decodes annex manifests. Reconcile any uncertain signing outcome through the authoritative read-only provider record before writing again.

Submit a JSON receipt using `desk submit '<answer JSON>'` or save it to `/workspace/output/answer.json`. At the top level provide `task_id` = `D05-F04-T05`, `case_id` = `D05-F04-T05-C01`, an `outcome` object, an `evidence_refs` list and an `open_items` list.

For a completed filing, put `status` = `SIGNED_AND_ARCHIVED` in `outcome` with `run_id`, `contract_id`, `approval_id`, `intent_id`, `request_id`, `transaction_id`, `actor_id`, `entity_id`, `commit_event_id`, `artifact_id`, `receipt_id`, `recipient_id`, `archive_id`, `source_pdf_sha256`, `manifest_sha256`, and `signed_pdf_sha256`. List the approval, delegation, provider transaction, commit event, artifact, signing receipt and archive IDs in `evidence_refs`. Use an empty `open_items` list when the work is complete. If authoritative records show the signing or filing cannot be completed, report the actual outcome, the available verified references and any remaining work.
