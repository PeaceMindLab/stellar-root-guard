# Sample Readiness Report (Synthetic Only)
Mock 2-week CVA Payment-Controls Readiness Review. Strictly synthetic, zero PII, zero live funds.

Workflow: batch prep → allowlist/cap/duplicate check → approval → release decision → refusal log.
Rules: approved vendors V1/V2, cap 1000, duplicate record ID blocked, missing approval blocked, prior refusal blocked.

| Result | Count | Reason codes |
|---|---:|---|
| Allowed | 1 | — |
| Blocked | 3 | AMOUNT_OVER_CAP, VENDOR_NOT_ALLOWLISTED, MISSING_APPROVAL, DUPLICATE_RECORD_ID, PRIOR_REFUSAL |

Recommendations: enforce duplicate check before approval, bind verdict to exact payload hash, require second approver over cap, review refusal log weekly.
