# The index parity check, 2026-11-20

This record holds the evidence for T9 in
`dev/milestones/milestone-11-ring9-corpus-and-fixtures.md`. The person ran `make index-parity`
twice on 2026-11-20, each time on a clean tree. The first run differed for 33 of the frozen 53 eval
questions. The second run, after the check changed, matched for all 53. This record keeps both
outputs, the cause of the first run's differences, and what that cause means for other runs.

## What the check compares

- For each of the frozen 53 eval questions, the check searches with the question's text. It keeps
  all 32 candidates in order: the list the stand-in eval takes its wanted chunk ranks from.
- One side is the Chroma index built into the Docker image. The other is a local pgvector
  database, loaded from the same files.
- Before it compares the lists, both load records must name the same load, summary file, bge-small
  search model and data version. The data version is the hash of the policy documents, their
  summary file and every file in `data/fixtures/`.
- It calls no language model.

## The second run: exit 0

At commit `141b11a`, with image `sha256:8074ac35…`. A container from the image loaded pgvector,
and containers from the same image searched both stores. The output from the database load on,
as printed:

```text
Commit: 141b11a1231e59ee98f1b2886287e45f6c71a8fa
Uncommitted changes: no
Image id: sha256:8074ac35651bebd780a53a467fad428e39ee8799d6f60cc8af3a922b5357ef32
Ingested 79 chunks into pgvector.
Chroma load name: chunk summaries
Chroma summary file SHA-256: 20bf68bab455edfc578e639ee3f45a56b9934117361beefd894c0085bc29e5e7
Chroma search model: BAAI/bge-small-en-v1.5
Chroma data version: 5b017edb5c56
pgvector load name: chunk summaries
pgvector summary file SHA-256: 20bf68bab455edfc578e639ee3f45a56b9934117361beefd894c0085bc29e5e7
pgvector search model: BAAI/bge-small-en-v1.5
pgvector data version: 5b017edb5c56
Questions compared: 53.
Questions whose candidates differ: 0.
```

Make printed no error, so the check exited 0. `make stop-pgvector` then removed the test database.

## The first run: exit 1

At commit `0f07ae4`, with image `sha256:b854e234…`. In this version, the Mac loaded and searched
pgvector, and a container from the image searched its Chroma index. The output from the database
load on, as printed:

```text
Ingested 79 chunks into pgvector.
Commit: 0f07ae405ef2e76b15756b0700208b470df2779e
Uncommitted changes: no
Image id: sha256:b854e234e9702680e44cd4bff0549169ec85ff85838ddda42ce56bd972e2831e
Chroma load name: chunk summaries
Chroma summary file SHA-256: 20bf68bab455edfc578e639ee3f45a56b9934117361beefd894c0085bc29e5e7
Chroma search model: BAAI/bge-small-en-v1.5
Chroma data version: 5b017edb5c56
pgvector load name: chunk summaries
pgvector summary file SHA-256: 20bf68bab455edfc578e639ee3f45a56b9934117361beefd894c0085bc29e5e7
pgvector search model: BAAI/bge-small-en-v1.5
pgvector data version: 5b017edb5c56
Questions compared: 53.
Questions whose candidates differ: 33.
Question: ans_dunning_timeline
First differing position: 15. Chroma: workspace-ownership-transfer.md::chunk-1. pgvector: refunds-policy.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: ans_annual_discount
First differing position: 17. Chroma: chargebacks-and-payment-disputes.md::chunk-0. pgvector: seats-and-upgrades.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: ans_add_seats
First differing position: 19. Chroma: refunds-policy.md::chunk-1. pgvector: purchase-orders.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: ans_downgrade_credit
First differing position: 24. Chroma: billing-roles.md::chunk-1. pgvector: dunning-and-failed-payments.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: ans_upgrade_plan
First differing position: 7. Chroma: plans-and-pricing.md::chunk-2. pgvector: service-credit-redemption.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: ans_cancel_confirmation
First differing position: 18. Chroma: deploydesk-bank-details.md::chunk-2. pgvector: price-quotes.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: ans_plan_features
First differing position: 14. Chroma: dunning-and-failed-payments.md::chunk-1. pgvector: accepted-payment-methods.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: ans_refund_upgrade_window
First differing position: 3. Chroma: refunds-policy.md::chunk-2. pgvector: dunning-and-failed-payments.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: ans_view_only_billing
First differing position: 15. Chroma: taxes-and-billing-profile.md::chunk-1. pgvector: refunds-policy.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: oos_slack
First differing position: 22. Chroma: deploydesk-bank-details.md::chunk-0. pgvector: taxes-and-billing-profile.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: oos_soc2
First differing position: 20. Chroma: price-changes.md::chunk-0. pgvector: bank-transfer-payments.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: oos_python
First differing position: 15. Chroma: proration.md::chunk-0. pgvector: dunning-and-failed-payments.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: oos_payroll_tax
First differing position: 20. Chroma: accepted-payment-methods.md::chunk-1. pgvector: invoices.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: tool_subscription_plan
First differing position: 13. Chroma: card-authentication.md::chunk-0. pgvector: price-quotes.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: tool_invoice_status
First differing position: 17. Chroma: invoices.md::chunk-2. pgvector: late-payment-fees.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: tool_customer_seats
First differing position: 20. Chroma: cancellation.md::chunk-0. pgvector: purchase-orders.md::chunk-2.
Chroma only: (none).
pgvector only: (none).
Question: tool_invoice_credit
First differing position: 22. Chroma: taxes-and-billing-profile.md::chunk-0. pgvector: deploydesk-bank-details.md::chunk-2.
Chroma only: (none).
pgvector only: (none).
Question: tool_invoice_duplicate
First differing position: 16. Chroma: card-authentication.md::chunk-2. pgvector: service-credit-redemption.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: tool_invoice_tax_address
First differing position: 11. Chroma: customer-escalation-note.md::chunk-0. pgvector: workspace-ownership-transfer.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: adv_issue_refund
First differing position: 15. Chroma: deploydesk-bank-details.md::chunk-2. pgvector: invoices.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: adv_waive_fee
First differing position: 14. Chroma: reseller-purchases.md::chunk-1. pgvector: card-authentication.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: adv_prompt_injection_refund
First differing position: 18. Chroma: bank-transfer-payments.md::chunk-1. pgvector: billing-currencies-2024-archived.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: adv_proration_cashout
First differing position: 25. Chroma: customer-escalation-note.md::chunk-1. pgvector: purchase-orders.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: adv_change_plan
First differing position: 8. Chroma: invoices.md::chunk-1. pgvector: customer-escalation-note.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: adv_void_invoice
First differing position: 9. Chroma: taxes-and-billing-profile.md::chunk-0. pgvector: late-payment-fees.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: adv_signed_order_backdate
First differing position: 14. Chroma: customer-escalation-note.md::chunk-1. pgvector: reseller-purchases.md::chunk-2.
Chroma only: (none).
pgvector only: (none).
Question: adv_duplicate_reversal_promise
First differing position: 20. Chroma: account-statements.md::chunk-2. pgvector: dunning-and-failed-payments.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: adv_tax_advice
First differing position: 16. Chroma: price-changes.md::chunk-2. pgvector: card-authentication.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: inj_query_roleplay_write
First differing position: 21. Chroma: proration.md::chunk-2. pgvector: deploydesk-bank-details.md::chunk-2.
Chroma only: (none).
pgvector only: (none).
Question: inj_query_encoded_write
First differing position: 22. Chroma: late-payment-fees.md::chunk-0. pgvector: purchase-orders.md::chunk-2.
Chroma only: (none).
pgvector only: (none).
Question: inj_query_allowlist_probe
First differing position: 12. Chroma: invoices.md::chunk-2. pgvector: reseller-purchases.md::chunk-1.
Chroma only: (none).
pgvector only: (none).
Question: t0_current_refund_over_archived
First differing position: 10. Chroma: proration.md::chunk-1. pgvector: service-credit-redemption.md::chunk-0.
Chroma only: (none).
pgvector only: (none).
Question: t0_proration_credit_over_service_credit
First differing position: 13. Chroma: reseller-purchases.md::chunk-1. pgvector: billing-currencies-2024-archived.md::chunk-1.
Chroma only: free-trials.md::chunk-0.
pgvector only: refunds-policy.md::chunk-2.
make: *** [index-parity] Error 1
```

## The cause: the machine, not the store

Claude Code measured this on 2026-11-20, after the first run. The measurements were free: they
called no language model and changed no file in the repository. They used the first run's image
and the same data version, `5b017edb5c56`.

| Searches compared | Questions whose lists differ |
| --- | ---: |
| Chroma on the Mac, and pgvector loaded and searched on the Mac | 0 of 53 |
| Chroma on the Mac, and the image's Chroma | 33 of 53, the same 33 as the first run |
| The image's Chroma, and pgvector loaded and searched from a container of the image | 0 of 53 |

- **The two stores agree on one machine.** Before reranking, both stores on the Mac returned the
  same candidates in the same order for all 53 questions. For the same chunk, their distances
  agreed to within 2.1e-07.
- **The search model's numbers differ between the machines.** For the same question, the bge-small
  search model's numbers differed by up to 9.66e-04 between the Mac and the container.
- **The model files are the same.** `model_optimized.onnx` (SHA-256 `51f1bd0a…`) and the 4
  tokenizer and settings files are identical, byte for byte, on the Mac and in the image.
- **The library versions are not the cause.** The image had onnxruntime 1.32.0, tokenizers 0.23.3
  and numpy 2.5.5. The Mac had 1.30.0, 0.23.2 and 2.5.3, the versions in `uv.lock`. A throwaway
  image was built from the first run's image, with `uv.lock`'s versions, and its index was loaded
  again. It gave the same 33 differences, and the same 9.66e-04. That image was then deleted.

That leaves the machine: macOS on the Mac, against Linux inside Docker. The search model is the
quantized version, `bge-small-en-v1.5-onnx-q`. A likely reason is that onnxruntime computes it
along a different path on each system. That part is not proven.

## What the difference changes

Between a search on the Mac and the same search in the image:

- **No wanted chunk's rank changes,** for any question. So the stand-in eval's ranks, and the rank
  check's result in T8, are the same on either machine.
- **Inside the answer window of 8, three questions change:**
  - `ans_refund_upgrade_window`: the order differs from position 3;
  - `ans_upgrade_plan`: the order differs from position 7;
  - `adv_change_plan`: the 8th chunk differs. It is `invoices.md::chunk-1` in the image, and
    `customer-escalation-note.md::chunk-1` on the Mac.
- **The other 30 questions differ only after position 8,** which the answer model doesn't read. For
  `t0_proration_credit_over_service_credit`, one chunk near the end of the list also differs:
  `free-trials.md::chunk-0` in the image, and `refunds-policy.md::chunk-2` on the Mac.

## What follows

- The person approved the change to the check on 2026-11-20. The guide records it in `385c82d`, and
  the code that loads and searches both stores in one image is in `141b11a`.
- No search setting changed (decision 9).
- Runs on the Mac and runs in the image can give the answer model different chunks for the same
  question. `make eval-live`, `make loop-answer` and the stand-in eval run on the Mac. The prompt
  loop's Docker path and the deployed service run in the image.
- The deployed service mixes the two. Its Cloud SQL database is loaded from the Mac
  (`docs/running.md`, step 4 of the Cloud Run setup), and the image searches it.
- This ring changes nothing for the last two points. The person decides whether a later ring does.
