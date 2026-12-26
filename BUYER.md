# Buyer / demo pack — Stellar Root Guard

Checked 2026-12-26. No outreach sent.

## Buyer/problem
Stellar x402/MPP agent-payment builders need a deterministic pre-sign policy check that remembers refused destinations and binds approval to the exact decoded payload, because agent clients can otherwise re-approve a blocked payment in a later session.

Evidence: Stellar docs describe x402 per-request HTTP payments for AI agents/APIs, Soroban auth-entry signing, SEP-41 assets, facilitators, and spend controls in the seller/agent guide. Sources: https://developers.stellar.org/docs/build/agentic-payments/x402 ; https://developers.stellar.org/docs/build/agentic-payments/x402/seller-and-agent-guide ; wallet integration https://developers.stellar.org/docs/tools/developer-tools/wallets . This supports problem relevance, not demand for this product.

Relevant teams/docs to study (no contact): Stellar Development Foundation x402 docs, OpenZeppelin Relayer x402 facilitator, Coinbase x402 facilitator, Varial/Freighter wallet, Stellar Wallets Kit.

## Demo script (synthetic)
1. `python3 guard.py --demo`
2. Allow: testnet 10 XLM to synthetic G-address → decision allow, canonical stroops, root hash.
3. Block: same destination in refusal memory → REMEMBERED_REFUSAL with scope/why/provenance.
4. Block: public network + 5000 XLM → NETWORK_NOT_ALLOWED + AMOUNT_OVER_CAP.
5. Mutate amount after verdict → verify_verdict false.

## Works / mocked / unverified
Works: local CLI/library JSON, reason codes, canonical fields, stroops, root hash, refusal hash chain, fail-closed unknown fields/assets/networks, secret-shape rejection, tests.
Mocked: synthetic G-addresses/refusals only.
Unverified: real wallet enforcement, x402 auth-entry decode, SEP-41/USDC issuer decode, Soroban, testnet tx hash, buyer demand, compatibility.

## Paid pilot offer (draft, not sent)
Fixed-scope 2-week pilot: integrate local guard before one testnet x402/agent payment flow, add SEP-41 asset decode for one asset, refusal-memory file format, test suite + demo. Success: blocked refusal cannot be re-approved in a fresh session, mutated payload invalidates verdict, all tests pass, buyer engineer can run CLI in under 30 minutes. Price to validate in interviews; do not claim market price yet.

## Interview questions
1. When your agent last blocked or almost paid a bad destination, what happened next session?
2. Who owns spending policy today, and what budget exists to prevent one bad agent payment?
3. What integration point would you actually use: CLI, library, facilitator hook, or wallet pre-sign screen?

## Positioning (grounded)
LLMs are probabilistic and can be prompt-injected; Stellar Root Guard is a deterministic policy compiler between agent and wallet. Analogy only: like formal verifiers paired with AI in math, autonomous finance pairs agents with deterministic guards. No Lean 4 / theorem-proving claim.

## Proof artifacts 2026-12-26
- Allowed local x402 testnet USDC challenge + synthetic Soroban auth-entry XDR match: decision allow, exit 0 (test suite, stellar-sdk venv).
- Blocked mutated amount vs XDR: XDR_AMOUNT_MUTATED, exit 2.
- Allowed testnet transaction hash: NOT obtained; earlier testnet submission was denied/paused by Peace, so no hash is claimed.
- MCP wrapper: mcp_tool.py exposes verify_stellar_x402_intent + TOOL schema, stdio JSON-lines.
