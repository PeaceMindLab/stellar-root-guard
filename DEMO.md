# Demo script / storyboard (90 seconds, optional video)

1. **0:00 Problem.** "Stellar agents got wallets in 2026. Who remembers
   the destinations we already refused?" Show a fake recovery-lure DM.
2. **0:15 Run it.** Terminal: `python3 guard.py`
3. **0:25 Case 1 ALLOW_UNSIGNED.** 10 XLM testnet, valid G-address,
   memo decoded, root hash shown. "Agent proposes. Human signs exact hash."
4. **0:40 Case 2 BLOCK.** Same amount to remembered phishing destination.
   "Refusal memory: the no and why survived the session."
5. **0:55 Case 3 BLOCK.** 5,000 XLM mainnet. "Over cap + wrong network.
   Two reasons, no signature requested."
6. **1:10 Chain.** `refusal_chain_valid: true`. Tamper one why in tests,
   chain breaks. `python3 -m unittest -v` → 13 tests OK.
7. **1:25 Close.** "Root Guard: decode, remember the no, bind the hash.
   Agent never signs." Show repo + testnet tx hash once approved/done.

Fallback if no video: README demo output + test run is the proof.
Do not claim testnet tx until a real hash exists.
