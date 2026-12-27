from .base import BaseRailAdapter
class RippleXrplGuardAdapter(BaseRailAdapter):
    name = "ripple_xrpl"
    def decode_intent(self, payload):
        return {"account": payload.get("Account"), "destination": payload.get("Destination"), "amount": payload.get("Amount"), "currency": payload.get("Currency", "XRP"), "issuer": payload.get("Issuer")}
