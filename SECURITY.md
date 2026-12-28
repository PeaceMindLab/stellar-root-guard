# Security and Supply-Chain Policy

**Project:** PeaceMindLab / Stellar Root Guard  
**Status:** Sample-pack policy; local pre-submission validation only  
**Supported runtime for the included adapter:** Python 3.10 or later

## Security scope and limitations

The included HXL/ISO adapter is an offline CSV preflight example. It does not create or sign payment instructions, connect to a bank, custody funds or keys, submit files, or transmit EFT, SWIFT, Stellar, or other payment messages. It is not a bank acceptance test, an ISO 20022 XML validator, legal advice, compliance certification, or a substitute for a receiving institution's implementation guide. A successful local result means only that the limited checks implemented by this sample passed.

The adapter accepts synthetic test data only. Do not use real beneficiary information, names, contact details, government identifiers, bank or wallet account numbers, credentials, or other personal or financial data. Its header allowlist rejects common PII columns, but software cannot reliably prove that values under permitted columns are synthetic. Users remain responsible for using fabricated fixtures and reviewing inputs before execution. Diagnostics intentionally avoid printing row values and identifiers; this is a defense-in-depth measure, not a guarantee against every host-level exposure such as shell history, backups, or process monitoring.

## Dependencies and runtime behavior

The helper uses only Python's standard library. It requires no package installation and makes no network requests. The ISO 4217 minor-unit table is embedded as a static snapshot derived from SIX List One published 2026-09-17; it does not fetch updates at runtime. The HXL dictionary is referenced for mapping and is not bundled as executable code. Recheck the upstream standards and refresh the currency snapshot through reviewed changes when maintaining this sample.

## Source and supply-chain provenance

Obtain files from a reviewed PeaceMindLab repository commit or release, over the canonical repository transport. Review the commit, changed files, and source references before running the code. Do not execute an unreviewed copy merely because its filename or a checksum appears trustworthy. A checksum establishes file equality only when the expected digest itself comes from an independently trusted channel; it does not establish author identity or publisher intent.

To calculate a SHA-256 digest using Python 3.10+ standard library, run from the pack root:

```sh
python3 - <<'PY'
from hashlib import sha256
from pathlib import Path
for name in (
    "SECURITY.md",
    "docs/STANDARDS_MAPPING.md",
    "examples/hxl_iso_adapter.py",
    "test_hxl_iso_adapter.py",
):
    print(f"{sha256(Path(name).read_bytes()).hexdigest()}  {name}")
PY
```

To verify a file, compare its locally calculated digest with the matching digest from a separately obtained, reviewed release manifest or other trusted publication. For example, set `EXPECTED_SHA256` to that independently obtained digest:

```sh
EXPECTED_SHA256="<trusted-64-character-hex-digest>" python3 - <<'PY'
import os
from hashlib import sha256
from pathlib import Path
path = Path("examples/hxl_iso_adapter.py")
expected = os.environ["EXPECTED_SHA256"].strip().lower()
actual = sha256(path.read_bytes()).hexdigest()
if len(expected) != 64 or actual != expected:
    raise SystemExit("SHA-256 verification failed")
print("SHA-256 verified")
PY
```

For a release, maintainers should publish a `SHA256SUMS` file alongside the exact release artifacts and verify it with `sha256sum -c SHA256SUMS` on systems that provide GNU coreutils. The manifest should be reviewed and distributed with the same release; do not treat a manifest downloaded from the same untrusted source as independent authentication.

## Vulnerability reporting

Report suspected vulnerabilities privately to **shamkansu@gmail.com**. Include the affected file/version or repository commit, a concise description, and safe reproduction steps using synthetic data. Do not include real beneficiary information, credentials, private keys, account numbers, or live payment instructions. Please allow maintainers an opportunity to assess and coordinate a fix before public disclosure. This contact is for security reports; it is not a promise of a response time, service-level agreement, or paid bounty.

## Safe-use checklist

1. Review the source and confirm it is the intended repository revision.
2. Use synthetic fixtures only and inspect CSV headers before running.
3. Run the test suite with `python3 -m unittest -v test_hxl_iso_adapter.py`.
4. Treat every allowed result as a local format/policy preflight, not approval to pay or proof of downstream acceptance.
5. Follow the receiving bank's current format specification, controls, authorization workflow, and secure transfer procedure separately.
