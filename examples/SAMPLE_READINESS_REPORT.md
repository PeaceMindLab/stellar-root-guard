# CVA Payment-Controls Readiness Review — Sample Report

> **SYNTHETIC EXAMPLE — NO REAL NGO OR BENEFICIARY DATA.** All organizations, identifiers, amounts, policy settings, and scenarios below are fictional. This is an illustrative sample, not an audit opinion, compliance certification, payment instruction, or evidence about any real organization.

**Illustrative engagement:** Two-week review of one payout approval and exception path  
**Sample scope:** CAD-denominated vendor payout batch; local pre-submission rules only  
**Disposition:** 1 row allowed by the example rules; 5 rows blocked for review. No payment was initiated or released.

## Executive Summary

A six-row synthetic batch was evaluated against a fictional program policy. The example surfaced five blocked rows: a vendor cumulative-amount threshold breach, an over-cap amount, duplicate batch identifiers, an unapproved vendor, and a previously recorded vendor refusal. The local runner produced **1 ALLOW and 5 BLOCK** decisions. “ALLOW” means only that this row passed the configured local checks; it is not a payment approval, authorization to pay, or guarantee that the underlying information is true.

## Mapped Approval Workflow (illustrative 3-stage map)

1. **Prepare:** Program/finance staff prepare a payout instruction export and associate it with the applicable program, currency, approved vendor and recipient lists, and documented thresholds.
2. **Review and exception handling:** A reviewer runs the local preflight before submission. Blocked items are held for human investigation; an authorized approver resolves or records exceptions under the organization’s own policy. The tool does not decide whether an exception is substantively acceptable.
3. **Release and reconcile:** The organization’s existing authorized personnel and payment system independently approve, submit, and reconcile any payout. This prototype does not connect to a bank, wallet, NGO system, or payment rail and does not release funds.

## Rule Thresholds Tested

| Rule | Synthetic setting | Expected control behavior |
|---|---|---|
| Per-record maximum | CAD 500.00 | Block a positive amount above CAD 500.00 with `AMOUNT_OVER_CAP`. |
| Cumulative vendor cap | CAD 750.00 per batch | Normalize vendor IDs for comparison; block a later otherwise-valid payment once the cumulative accepted amount would exceed the cap with `ERR_VENDOR_VELOCITY_CAP_EXCEEDED`. |
| Vendor allowlist | `VND-1001`, `VND-1002` | Block any other vendor with `VENDOR_NOT_ALLOWLISTED`. |
| Recipient allowlist | Four fictional IDs (`RECIPIENT-A` through `RECIPIENT-D`) | Require a recipient to match the configured synthetic list. |
| Duplicate row identifier | Exact normalized record-ID comparison | Block every row sharing a duplicate identifier with `DUPLICATE_BATCH_ID`. |
| Prior refusal | Fictional refusal for `VND-1002` | Block a matching vendor with `REMEMBERED_REFUSAL`. |

## Synthetic Batch Preflight Results

| # | Synthetic record ID | Illustrative check | Decision | Exact reason code(s) |
|---:|---|---|---|---|
| 1 | `REC-001` | `VND-1001`, CAD 400.00; first accepted row for this vendor | **ALLOW** | — |
| 2 | `REC-002` | `VND 1001`, CAD 400.00; same normalized vendor, cumulative total would be CAD 800.00 | **BLOCK** | `ERR_VENDOR_VELOCITY_CAP_EXCEEDED` |
| 3 | `REC-003` | `VND-1001`, CAD 600.00; amount exceeds the per-record maximum | **BLOCK** | `AMOUNT_OVER_CAP` |
| 4 | `REC-004` | `VND-9999`, CAD 50.00; identifier is also duplicated by row 5 | **BLOCK** | `DUPLICATE_BATCH_ID`; `VENDOR_NOT_ALLOWLISTED` |
| 5 | `REC-004` | `VND-1001`, CAD 50.00; duplicate record identifier | **BLOCK** | `DUPLICATE_BATCH_ID` |
| 6 | `REC-006` | `VND-1002`, CAD 75.00; matches the synthetic prior refusal | **BLOCK** | `REMEMBERED_REFUSAL` |
| **Total** | **6 checked** | **1 allowed; 5 blocked** | **1 ALLOW / 5 BLOCK** | **Reason-code occurrences: 6** |

**Reconciliation:** `AMOUNT_OVER_CAP` 1 + `DUPLICATE_BATCH_ID` 2 + `ERR_VENDOR_VELOCITY_CAP_EXCEEDED` 1 + `REMEMBERED_REFUSAL` 1 + `VENDOR_NOT_ALLOWLISTED` 1 = **6 blocked-reason occurrences across 5 blocked rows**. Row 4 correctly has two blocking codes; therefore reason-code occurrences need not equal blocked-row count. The runner reports: `total_checked=6`, `allowed=1`, `blocked=5`.

## Top 3 Control Recommendations

1. **Set and govern limits explicitly.** Document the owner, rationale, currency, effective date, and exception authority for both per-payment and cumulative vendor thresholds; test realistic split-payment cases before each policy change.
2. **Strengthen identity and duplicate handling.** Maintain controlled vendor/recipient allowlists and define a stable record-ID convention; investigate all duplicate-ID rows rather than selecting one implicitly. Normalization can collapse superficial formatting differences, but it cannot establish that two identifiers refer to the same legal entity.
3. **Make exceptions accountable and reviewable.** Require a named human reviewer, recorded evidence and rationale, and independent approval for overrides. Retest policy changes with synthetic cases and reconcile preflight output against the organization’s own approved export and downstream payment controls.

## Tamper-Evident Checkpoint Note

For this private test run, the published `examples/cva_batch_preflight.py` was executed using a throwaway environment-only HMAC key (not included in this document or the public sample). The runner reported checkpoint SHA-256 `befb6e9c4404c0a83f290c7ffe475d350283d32fa84f0ebed26b183d5276baf8`; its HMAC verification returned `CHECKPOINT_SIGNATURE_VALID` using that same temporary key. The HMAC value and secret are deliberately omitted: a public static example cannot be independently verified without the key, and publishing the key would defeat its purpose.

A valid HMAC/checkpoint demonstrates that report content matches a digest and that the signer possessed the corresponding key. It does **not** prove source-data truth, reviewer identity, authorization, completeness, or that funds were blocked. The static report below is illustrative and has no reader-verifiable signature. The HMAC is not a digital identity certificate or a substitute for controlled key management.

---

**Scope boundary:** Synthetic/test data only. No beneficiary personal information, live payment files, custody, signing, network access, bank/NGO integration, legal certification, or funds movement. This sample describes a local pre-submission decision aid; actual payment approval and execution remain entirely with the organization and its authorized systems and personnel.
