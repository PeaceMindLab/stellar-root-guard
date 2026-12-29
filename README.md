## Start here
| Role | Go to |
|---|---|
| Engineers | guard.py |
| Finance/CVA leads | examples/SAMPLE_READINESS_REPORT.md |
| Buyers | OFFER.md |
| Reviewers | DATA_HANDLING.md |

# Stellar Root Guard

**Agents that remember why they said no — for Stellar payments.**

Stellar shipped agent payments in 2026. The missing piece is refusal
memory: when an agent (or its human) blocks a phishing destination, an
over-cap amount, or a mainnet surprise, the next agent session should
inherit that *no* and *why* instead of re-approving it.

Stellar Root Guard decodes a proposed Stellar payment intent, checks it
against remembered refusals and hard rules, and emits an unsigned verdict
bound to a root hash of the exact decoded payload.

## Who it is for

Builders giving AI agents Stellar wallets (x402 / MPP agent payments),
and any human who wants a pre-sign decode before approving a payment.

## What it does

- Decodes: source, destination (G-address validation), amount (Decimal,
  max 7 decimal places / stroops), asset, network + passphrase, memo
  (28-byte Stellar text-memo limit).
- Hard rules: testnet-only by default, amount cap, native XLM only in
  this proof (issued assets blocked until issuer decode exists),
  secret-shaped input (Stellar `S...` seeds, 64-hex keys) rejected and
  never stored.
- Refusal memory: hash-chained log of blocked destinations with why +
  evidence tier. Tampering breaks the chain. Later sessions inherit it.
- Root hash: SHA-256 of the canonical intent. Human signs only the exact
  payload whose hash they reviewed. The agent never signs, never holds
  keys, never touches the network in this proof.

## How to run

No dependencies. Python 3.10+.

```bash
python3 guard.py            # demo: ALLOW_UNSIGNED / BLOCK / BLOCK + chain check
python3 -m unittest -v      # full test suite
python3 guard.py --intent-json '{"destination":"G...","amount":"10","asset":"XLM","network":"testnet"}'
```

## Honest status

- Working now: local CLI/library policy check, structured JSON reason codes, canonical stroops, refusal memory with scope/provenance, hash chain, payload-mutation check. Local policy-checking prototype only; not enforced wallet blocking.
- Testnet tx hash done (below). Not yet: issued-asset issuer decode beyond USDC allowlist, live JS/facilitator integration.
- No mainnet, no custody, no signing by the agent — by design.

## License

MIT

## Demo
![Terminal demo](DEMO.gif)

## Milestones

1. Local CLI/Library & Refusal Memory — Done.
2. Soroban authEntry XDR inspection — Done locally.
3. MCP wrapper — Implemented; buyer validation pending.

## Current test status

Latest reported run: 25 tests ran, 24 passed, and 1 optional XDR test was skipped because `stellar-sdk` was unavailable. The earlier 19/19 count refers to a prior milestone, if retained with its supporting evidence.

## Network boundary and testnet proof

The local guard does not access the network, sign, or broadcast transactions. Separately, the repository links to a successful 1 XLM Stellar testnet transaction. That transaction is not proof of mainnet use, wallet-signing enforcement, or a CVA disbursement.

## CVA example (synthetic only)

`examples/ngo_cva_disbursement.json` is a synthetic policy-evaluation fixture. It does not identify real beneficiaries, integrate with an NGO, transfer funds, or imply WFP endorsement.

## Drop-in integration (pre-sign middleware, not a wallet/facilitator)
```python
from guard import verify_stellar_x402_intent
# 1) your existing x402 client receives HTTP 402 challenge + auth-entry XDR
verdict = verify_stellar_x402_intent(challenge, auth_entry_xdr, refusals, cap_usdc="1")
if verdict["exit_code"] != 0:
    raise SystemExit(f"BLOCKED {verdict['reason_codes']}: {verdict['explanation']}")
# 2) only now call your existing @x402/stellar / OpenZeppelin facilitator / wallet signer
# sign_and_submit_with_existing_stack(challenge, auth_entry_xdr)
```
MCP: `mcp_tool.py` exposes `verify_stellar_x402_intent` tool schema + stdio JSON-lines.
Positioning: missing policy layer, composable with any Stellar wallet/facilitator/agent.

## Testnet proof
- Tx hash: 33fdb06a0d8eceba87833beafefd8b66cb1bf8564087258ad0258fa75c55cb1a
- Explorer: https://stellar.expert/explorer/testnet/tx/33fdb06a0d8eceba87833beafefd8b66cb1bf8564087258ad0258fa75c55cb1a
- 1 testnet XLM, memo root-guard-proof, Friendbot-funded fresh testnet accounts. No mainnet.

## Reproduce
git clone https://github.com/PeaceMindLab/stellar-root-guard.git
cd stellar-root-guard
python3 guard.py --demo
python3 -m unittest discover -v

This testnet transaction demonstrates the Stellar testnet environment only. The Root Guard does not hold keys, sign transactions, submit payments, or access mainnet.

PYTHONPATH=. python3 -m src.cli generate-synthetic --rows 20 --output /tmp/input.json
PYTHONPATH=. python3 -m src.cli preflight --input /tmp/input.json --policy examples/vendor_policy.json --mode vendor
PYTHONPATH=. python3 -m src.cli reconcile-return --sent examples/sent.csv --returned examples/returned.csv --key payment_id
Testnet date: 2026-12-26 UTC

33 total tests (32 passed, 1 optional XDR skipped). v1.1 HMAC-SHA256 checkpoints, normalized IDs, velocity caps.

60 tests discovered: 59 passed, 1 optional test skipped.
