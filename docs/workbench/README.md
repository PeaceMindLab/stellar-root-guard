# CVA preflight workbench

This is a small static browser example for discussing synthetic payout controls before an organization’s existing review and payment-provider submission process. It does not replace that process, approve a payment, or connect to an NGO system, bank, wallet, or provider.

## Run locally

From the repository root, serve the `docs/` directory with Python 3:

```bash
python3 -m http.server 8765 --directory docs
```

Open `http://127.0.0.1:8765/workbench/`. The workbench is plain HTML, CSS, and JavaScript. It has no runtime package installation, backend, external fonts, remote scripts, analytics, telemetry, or input persistence.

For a production-like static preview, use the repository’s existing GitHub Pages `docs/` source after a separate, explicit release decision. Nothing in this review branch is published.

## Scenarios and rule behavior

The three preset examples exercise a valid record, a duplicate after record-ID normalization, and two individually acceptable rows to the same normalized vendor that exceed the cumulative cap. The split example uses two different approved fictional recipient IDs. That is intentional: the core groups the cumulative total by normalized vendor ID, not recipient ID.

The editable “prior row amount” is a single earlier synthetic row included in the same example batch. It is not a retrieved balance or transaction history. The current Python batch runner uses submitted-batch scope; it does not fetch records from a rolling calendar or lookback window. Duplicate scope is normalized record IDs across that submitted batch.

The browser subset implements a narrow set of core checks: record-ID duplicates, amount precision/positive/bounded values, individual caps, normalized vendor allowlisting, exact recipient allowlisting, an optional fabricated vendor refusal, and cumulative accepted-row totals grouped by normalized vendor. It uses integer CAD cents and a maximum of CAD 1,000,000.00 per field.

## Boundaries and known differences

- Browser inputs accept a stricter identifier shape (1–32 ASCII letters/digits plus interior spaces, hyphens, or underscores). The Python core accepts a wider set of strings before normalization.
- The browser accepts ordinary decimal text with at most two places and supports CAD only. It intentionally rejects signs, exponent notation, malformed values, over-precision, zero payment amounts, and out-of-range values before evaluation.
- The demo has one approved vendor and two approved synthetic recipients. It does not expose arbitrary policy configuration, program/currency mismatch controls, unknown-field checks, custom refusal entries, or all core reason codes.
- It uses one prior synthetic row. It is not a general multi-record editor and makes no historical velocity claim.
- It does not run `examples/hxl_iso_adapter.py`, validate complete HXL/ISO schemas, serialize ISO 20022, validate CPA 005, or emit a bank-ready file.
- `ALLOW_UNSIGNED` means only that the displayed educational checks passed. `BLOCK` is a local finding. Neither decision is a payment authorization or a bank/FSP action.

## Tests

Python core tests:

```bash
python3 -m unittest discover -v
```

The browser parity harness executes the same JavaScript module used by the page with Node’s built-in runtime. It does not install an npm package:

```bash
python3 -m unittest tests.test_workbench_parity -v
```

The harness compares record-level decisions and ordered reason codes from `docs/workbench/fixtures.json` against `examples/cva_batch_preflight.py` and `guard.evaluate_cva`. Node is a test-time requirement only; visitors do not need Node.

## Data handling

Never type real beneficiary details, account data, live payment rows, credentials, or secrets into this page. Values exist in page memory while the page is open. There is no browser storage, server-side processing, or network API. The JSON export is generated locally only after the explicit export button is pressed. Treat that exported file as sensitive if you change the example to anything other than fabricated data.
