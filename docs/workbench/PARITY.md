# CVA workbench parity notes

**Review base:** `453145bab6e7ae54b473301c6e4fe28cb24c217e`  
**Review branch:** `peaceful-workbench-review`  
**Status:** local review only; no commit, push, or deployment.

## Core entry points

The Python policy evaluator is `guard.evaluate_cva` in `guard.py`. Entity normalization is `normalize_entity_id`. Batch behavior is implemented by `run_preflight` in `examples/cva_batch_preflight.py`. The browser module is `docs/workbench/engine.js`; shared public synthetic examples are in `docs/workbench/fixtures.json`.

## Verified matches

The browser harness calls the actual Python batch runner and evaluator for shared synthetic fixtures and compares record identifiers, decisions, and reason-code lists. The three shared fixtures cover an allowed payout, duplicate normalized record IDs, and two individually acceptable CAD 400 rows grouped to the same normalized vendor whose CAD 800 total exceeds the CAD 750 cumulative cap. The split fixture uses different synthetic recipient IDs so it tests vendor grouping rather than recipient grouping.

Additional automated comparisons cover normalized duplicate handling, individual and cumulative limits at/below/above boundaries, zero/negative/malformed/over-precision/oversized amounts, invalid identifiers and caps, refused-vendor behavior, simultaneous findings, ordered reason codes, and JSON result semantics. Run `python3 -m unittest tests.test_workbench_parity -v` from the repository root; Node.js is required for this test harness only, not for visitors.

## Behavior definitions

- Duplicate scope: normalized record IDs within the supplied synthetic batch. Normalization trims, removes spaces, hyphens, and underscores, then uppercases.
- Cumulative grouping: normalized vendor ID, not recipient ID.
- Cumulative window: the submitted example batch only. There is no rolling period, external history lookup, or retrieved balance.
- Earlier amount: one editable synthetic earlier row in the same example batch; it contributes only when it passes the other example checks.
- Money: integer CAD cents in the browser; at most CAD 1,000,000.00 for each monetary input.
- Allowlist: one hardcoded synthetic vendor and two exact-match synthetic recipient IDs; an optional fabricated refusal can be toggled.

## Intentional differences and exclusions

The browser is a small educational subset, not a port of the full Python engine. It accepts a stricter identifier character set (1–32 ASCII letters/digits with interior spaces, hyphens, or underscores). It supports CAD only and rejects signs, exponent notation, zero payment amounts, malformed values, more than two decimal places, and out-of-range inputs. It exposes only one earlier row, a small fixed synthetic allowlist, and an optional synthetic vendor refusal.

The browser does not expose arbitrary policy configuration, all core reason codes, program/currency mismatch controls, unknown-field checks, general refusal records, CSV import, HXL/ISO validation, CPA 005 generation, bank-ready output, or any payment integration. It does not claim full-engine parity. `ALLOW_UNSIGNED` is only the label for passing these limited sample checks; it is not payment authorization. `BLOCK` is a local finding, not a bank/FSP action.
