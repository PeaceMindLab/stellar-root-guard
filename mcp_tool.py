"""MCP-ready wrapper. No signing/network. Import verify_stellar_x402_intent or run stdio JSON-lines."""
import json,sys
from guard import verify_stellar_x402_intent
TOOL={"name":"verify_stellar_x402_intent","description":"Deterministic pre-sign policy check for Stellar testnet x402 payment intent and optional Soroban auth-entry XDR. Fails closed. Never signs.","inputSchema":{"type":"object","required":["challenge"],"properties":{"challenge":{"type":"object"},"auth_entry_xdr":{"type":"string"},"refusals":{"type":"array"},"cap_usdc":{"type":"string"}}}}
def call_tool(arguments):
    return verify_stellar_x402_intent(arguments["challenge"],arguments.get("auth_entry_xdr"),arguments.get("refusals",[]),cap_usdc=arguments.get("cap_usdc","1"))
if __name__=="__main__":
    for line in sys.stdin:
        if line.strip(): print(json.dumps(call_tool(json.loads(line))),flush=True)
