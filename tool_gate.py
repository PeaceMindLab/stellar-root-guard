"""Pre-execution gate for Muse-style tool actions. Local simulated executor only."""
import copy, hashlib, json
from guard import evaluate, verify_verdict
def gate(action, refusals=None, cap_xlm="100"):
    if not isinstance(action,dict) or action.get("tool")!="stellar_payment" or not isinstance(action.get("intent"),dict):
        return {"decision":"block","exit_code":2,"reason_codes":["UNKNOWN_ACTION"],"executed":False}
    v=evaluate(action["intent"], refusals or [], cap_xlm=cap_xlm)
    return {**v,"exit_code":0 if v["decision"]=="allow" else 2,"executed":False}
def execute_if_allowed(action, executor, refusals=None, cap_xlm="100"):
    v=gate(action,refusals,cap_xlm)
    if v["decision"]!="allow": return {**v,"executed":False}
    # mutation check: executor receives exact approved intent only
    if not verify_verdict(action["intent"], v): return {"decision":"block","exit_code":2,"reason_codes":["PAYLOAD_MUTATED"],"executed":False}
    result=executor(copy.deepcopy(action["intent"]))
    return {**v,"executed":True,"result":result}
