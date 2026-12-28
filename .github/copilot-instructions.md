# Copilot instructions

- Support Python 3.10 and newer. Use only the Python standard library; do not
  add external runtime or development dependencies.
- Public helpers, examples, and fixtures must use synthetic data only. Never
  include real beneficiary data or personally identifiable information (PII).
- This project performs local policy checks only. It must not hold, control, or
  transfer funds, sign transactions, or imply fund custody.
- Describe standards and formats accurately and narrowly: HXL 1.1, SIX ISO
  4217 currency codes, ISO 20022 `pain.001.001.09`, and CPA 005 are format or
  data-boundary references only. Do not claim certification, conformance
  approval, production readiness, or bank connectivity.
- Preserve the local-only boundary: do not imply that the project connects to
  banks or payment networks, initiates or submits payments, or enforces wallet
  signing.
- Keep the test suite passing with `python -m unittest discover`; run it after
  Python changes.
