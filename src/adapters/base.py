from abc import ABC, abstractmethod
class BaseRailAdapter(ABC):
    name = "base"
    @abstractmethod
    def decode_intent(self, payload): ...
    def evaluate_local(self, payload, policy):
        return {"adapter": self.name, "decoded": self.decode_intent(payload), "network_contacted": False, "signed": False, "submitted": False}
