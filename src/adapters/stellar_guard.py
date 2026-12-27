from .base import BaseRailAdapter
class StellarGuardAdapter(BaseRailAdapter):
    name = "stellar"
    def decode_intent(self, payload):
        return {"source": payload.get("source"), "destination": payload.get("destination") or payload.get("payTo"), "amount": str(payload.get("amount", "")), "asset": payload.get("asset", "XLM"), "network": payload.get("network", "testnet")}
