"""Stellar Root Guard — local policy-checking prototype.
No keys, custody, signing, network, or broadcast. Deterministic JSON verdict.
"""
import argparse, hashlib, json, re, sys
from decimal import Decimal, InvalidOperation
TESTNET_PASSPHRASE="Test SDF Network ; September 2015"
PUBLIC_PASSPHRASE="Public Global Stellar Network ; September 2015"
G_ADDR=re.compile(r"^G[A-Z2-7]{55}$")
SECRET_SHAPE=re.compile(r"\bS[A-Z2-7]{55}\b")
HEX64=re.compile(r"\b(?:0x)?[0-9a-fA-F]{64}\b")
KNOWN_FIELDS={"source","destination","amount","asset","network","memo"}
def normalize_entity_id(value):
    """Canonical comparison form for vendor/record identifiers, never display form."""
    if not isinstance(value,str): return ""
    return re.sub(r"[-_\s]+", "", value.strip()).upper()
def _contains_secret(obj):
    text=json.dumps(obj,sort_keys=True,default=str)
    # root hashes are outputs, never accepted as intent fields; unknown-field rule catches them
    return bool(SECRET_SHAPE.search(text) or HEX64.search(text))
def canonical_intent(intent):
    amount_raw=str(intent.get("amount",""))
    try:
        amount=Decimal(amount_raw); amount_str=format(amount.normalize(),"f") if amount!=0 else "0"
        stroops=int(amount*Decimal(10000000)) if -amount.as_tuple().exponent<=7 else None
    except Exception:
        amount_str=amount_raw; stroops=None
    return {"source":intent.get("source"),"destination":intent.get("destination"),"amount":amount_str,"amount_stroops":stroops,"asset":intent.get("asset","XLM"),"network":intent.get("network"),"network_passphrase":TESTNET_PASSPHRASE if intent.get("network")=="testnet" else PUBLIC_PASSPHRASE if intent.get("network") in ("public","mainnet") else None,"memo":intent.get("memo","")}
def root_hash(intent):
    canonical=json.dumps(canonical_intent(intent),sort_keys=True,separators=(",",":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
def verify_verdict(intent,verdict):
    return bool(verdict.get("root_hash")) and verdict.get("root_hash")==root_hash(intent) and verdict.get("decision")=="allow"
def evaluate(intent,refusals=None,cap_xlm="100",allowed_networks=("testnet",)):
    refusals=refusals or []
    outcomes=[]; codes=[]; reasons=[]
    def rule(name,ok,code,reason):
        outcomes.append({"rule":name,"outcome":"pass" if ok else "block","reason_code":None if ok else code})
        if not ok: codes.append(code); reasons.append(reason)
    if not isinstance(intent,dict):
        intent={}
        rule("intent_object",False,"MALFORMED_INTENT","intent must be a JSON object")
    if _contains_secret(intent) or _contains_secret(refusals):
        return {"decision":"block","verdict":"BLOCK","reason_codes":["SECRET_SHAPED_INPUT"],"reasons":["secret-shaped input rejected; never paste seeds/private keys"],"canonical":None,"decoded":None,"root_hash":None,"rule_outcomes":[{"rule":"secret_shape","outcome":"block","reason_code":"SECRET_SHAPED_INPUT"}],"refusal_outcomes":[],"signing":"never by agent; local policy check only, not enforced wallet blocking"}
    unknown=sorted(set(intent)-KNOWN_FIELDS)
    rule("known_fields",not unknown,"UNKNOWN_FIELD",f"unknown fields fail closed: {', '.join(unknown)}")
    dest=intent.get("destination","")
    rule("destination",isinstance(dest,str) and bool(G_ADDR.match(dest)),"INVALID_DESTINATION","destination is not a valid Stellar G-address")
    source=intent.get("source")
    rule("source",source is None or (isinstance(source,str) and bool(G_ADDR.match(source))),"INVALID_SOURCE","source is not a valid Stellar G-address")
    try:
        amount=Decimal(str(intent.get("amount","")))
        rule("amount_positive",amount>0,"AMOUNT_NOT_POSITIVE","amount must be positive")
        rule("amount_cap",amount<=Decimal(str(cap_xlm)),"AMOUNT_OVER_CAP",f"amount exceeds cap {cap_xlm} XLM")
        rule("amount_precision",-amount.as_tuple().exponent<=7,"AMOUNT_TOO_MANY_DECIMALS","amount has more than 7 decimal places")
    except InvalidOperation:
        rule("amount_numeric",False,"AMOUNT_MALFORMED","amount is not a number")
    network=intent.get("network")
    rule("network",network in allowed_networks,"NETWORK_NOT_ALLOWED",f"network {network!r} not allowed without separate approval (allowed: {', '.join(allowed_networks)})")
    rule("asset",intent.get("asset","XLM")=="XLM","ASSET_NOT_SUPPORTED","only native XLM in this proof; issued assets need issuer decode")
    memo=intent.get("memo","")
    rule("memo",isinstance(memo,str) and len(memo.encode())<=28,"MEMO_TOO_LONG","memo exceeds 28 bytes (Stellar text memo limit)")
    refusal_outcomes=[]
    for r in refusals:
        matched=isinstance(r,dict) and r.get("destination")==dest
        refusal_outcomes.append({"destination":r.get("destination") if isinstance(r,dict) else None,"matched":matched,"scope":r.get("scope","destination") if isinstance(r,dict) else None,"why":r.get("why") if isinstance(r,dict) else None,"evidence_tier":r.get("evidence_tier") if isinstance(r,dict) else None,"provenance":r.get("provenance") if isinstance(r,dict) else None})
        if matched:
            codes.append("REMEMBERED_REFUSAL"); reasons.append(f"remembered refusal: {r.get('why','blocked destination')}")
            outcomes.append({"rule":"refusal_memory","outcome":"block","reason_code":"REMEMBERED_REFUSAL"})
    if not any(o["rule"]=="refusal_memory" for o in outcomes):
        outcomes.append({"rule":"refusal_memory","outcome":"pass","reason_code":None})
    decision="block" if codes else "allow"
    canonical=canonical_intent(intent)
    return {"decision":decision,"verdict":"BLOCK" if codes else "ALLOW_UNSIGNED","reason_codes":codes,"reasons":reasons,"explanation":"; ".join(reasons) if reasons else "All local policy rules passed; unsigned intent only.","canonical":canonical,"decoded":canonical,"root_hash":root_hash(intent),"network_passphrase":canonical["network_passphrase"],"rule_outcomes":outcomes,"refusal_outcomes":refusal_outcomes,"signing":"never by agent; local policy check only, not enforced wallet blocking"}
class RefusalMemory:
    def __init__(self): self.entries=[]
    def remember_refusal(self,destination,why,evidence_tier="confirmed",scope="destination",provenance="local"):
        if _contains_secret({"d":destination,"w":why,"p":provenance}): raise ValueError("secret-shaped input rejected")
        if not G_ADDR.match(destination or ""): raise ValueError("destination is not a valid Stellar G-address")
        prev=self.entries[-1]["hash"] if self.entries else "GENESIS"
        entry={"destination":destination,"why":why,"evidence_tier":evidence_tier,"scope":scope,"provenance":provenance,"prev_hash":prev}
        entry["hash"]=hashlib.sha256(json.dumps(entry,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        self.entries.append(entry); return entry
    def verify_chain(self):
        prev="GENESIS"
        for e in self.entries:
            if e.get("prev_hash")!=prev: return False
            body={k:e.get(k) for k in ("destination","why","evidence_tier","scope","provenance","prev_hash")}
            if hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()!=e.get("hash"): return False
            prev=e["hash"]
        return True
    def as_refusals(self): return [{k:e[k] for k in ("destination","why","evidence_tier","scope","provenance")} for e in self.entries]

# --- x402 / Soroban auth-entry inspection (read-only, fail closed) ---
TESTNET_USDC_CONTRACT="CBIELTK6YBZJU5UP2WWQEUCYKLPU6AUNZ2BQ4WWFEIE3USCIHMXQDAMA"
TESTNET_USDC_ISSUER="GBBD47IF6LWK7P7MDEVSCWR7DPUWV3NY3DTQEVFL4NAT4AQH3ZLLFLA5"
def parse_x402_challenge(payload):
    """Normalize an HTTP 402 payload. Accepts {accepts:[...]} or one requirement."""
    if not isinstance(payload,dict): return None,["MALFORMED_X402"]
    reqs=payload.get("accepts") if isinstance(payload.get("accepts"),list) else [payload]
    if len(reqs)!=1 or not isinstance(reqs[0],dict): return None,["X402_REQUIREMENT_COUNT"]
    r=reqs[0]
    return {"scheme":r.get("scheme"),"network":r.get("network"),"asset":r.get("asset"),"amount":str(r.get("amount",r.get("maxAmountRequired",""))),"pay_to":r.get("payTo") or r.get("pay_to"),"resource":r.get("resource") or payload.get("resource"),"max_timeout_seconds":r.get("maxTimeoutSeconds")},[]
def inspect_auth_entry_xdr(xdr_b64):
    """Decode SorobanAuthorizationEntry transfer. No keys/signing/network."""
    try:
        from stellar_sdk import xdr as sxdr, scval, Address
    except Exception:
        return None,["STELLAR_SDK_UNAVAILABLE"]
    try:
        entry=sxdr.SorobanAuthorizationEntry.from_xdr(xdr_b64)
        fn=entry.root_invocation.function.contract_fn
        if fn is None: return None,["XDR_NOT_CONTRACT_FN"]
        name=fn.function_name.sc_symbol.decode() if isinstance(fn.function_name.sc_symbol,bytes) else str(fn.function_name.sc_symbol)
        contract=Address.from_xdr_sc_address(fn.contract_address).address
        args=fn.args
        if name!="transfer" or len(args)!=3: return None,["XDR_NOT_TRANSFER"]
        frm=Address.from_xdr_sc_address(args[0].address).address
        to=Address.from_xdr_sc_address(args[1].address).address
        amount=scval.to_native(args[2])
        if not isinstance(amount,int): return None,["XDR_AMOUNT_NOT_INT"]
        return {"contract":contract,"function":name,"from":frm,"to":to,"amount":str(amount)},[]
    except Exception:
        return None,["XDR_DECODE_FAILED"]
def verify_stellar_x402_intent(challenge,auth_entry_xdr=None,refusals=None,cap_usdc="1"):
    """Agent/MCP-callable deterministic check. Exit-code equivalent in decision."""
    refusals=refusals or []; codes=[]; reasons=[]
    if _contains_secret(challenge) or _contains_secret(refusals):
        codes.append("SECRET_SHAPED_INPUT"); reasons.append("secret-shaped input rejected")
        return {"decision":"block","exit_code":2,"reason_codes":codes,"reasons":reasons,"canonical":None,"root_hash":None}
    req,errs=parse_x402_challenge(challenge); codes+=errs
    if req is None:
        return {"decision":"block","exit_code":2,"reason_codes":codes,"reasons":["malformed x402 challenge"],"canonical":None,"root_hash":None}
    if req["scheme"] not in ("exact",None): codes.append("X402_SCHEME_NOT_SUPPORTED"); reasons.append("only exact scheme supported")
    if req["network"] not in ("stellar:testnet","testnet"): codes.append("NETWORK_NOT_ALLOWED"); reasons.append("only Stellar testnet allowed")
    if req["asset"] not in (TESTNET_USDC_CONTRACT,"USDC",TESTNET_USDC_ISSUER): codes.append("ASSET_NOT_ALLOWLISTED"); reasons.append("asset is not testnet USDC contract/issuer")
    if not (isinstance(req["pay_to"],str) and G_ADDR.match(req["pay_to"])): codes.append("INVALID_DESTINATION"); reasons.append("payTo is not a valid G-address")
    try:
        amt=int(req["amount"])
        if amt<=0: codes.append("AMOUNT_NOT_POSITIVE"); reasons.append("amount must be positive")
        if Decimal(amt)/Decimal(10000000)>Decimal(str(cap_usdc)): codes.append("AMOUNT_OVER_CAP"); reasons.append(f"amount exceeds cap {cap_usdc} USDC")
    except Exception:
        codes.append("AMOUNT_MALFORMED"); reasons.append("amount must be integer smallest units")
    for r in refusals:
        if isinstance(r,dict) and r.get("destination")==req["pay_to"]:
            codes.append("REMEMBERED_REFUSAL"); reasons.append(f"remembered refusal: {r.get('why','blocked destination')}")
    xdr_decoded=None
    if auth_entry_xdr is not None:
        xdr_decoded,xerrs=inspect_auth_entry_xdr(auth_entry_xdr); codes+=xerrs
        if xerrs: reasons.append("auth-entry XDR inspection failed closed")
        elif xdr_decoded:
            if xdr_decoded["contract"]!=TESTNET_USDC_CONTRACT: codes.append("XDR_CONTRACT_MISMATCH"); reasons.append("XDR contract is not testnet USDC")
            if xdr_decoded["to"]!=req["pay_to"]: codes.append("XDR_DESTINATION_MUTATED"); reasons.append("XDR destination does not match 402 payTo")
            if xdr_decoded["amount"]!=req["amount"]: codes.append("XDR_AMOUNT_MUTATED"); reasons.append("XDR amount does not match 402 amount")
    canonical={"x402":req,"auth_entry":xdr_decoded}
    root=hashlib.sha256(json.dumps(canonical,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    decision="block" if codes else "allow"
    return {"decision":decision,"exit_code":0 if decision=="allow" else 2,"reason_codes":codes,"reasons":reasons,"explanation":"; ".join(reasons) if reasons else "x402 challenge and auth-entry match local policy; unsigned only.","canonical":canonical,"root_hash":root,"signing":"never by agent; local policy check only"}

def evaluate_cva(payload):
    """Local, non-crypto CVA/vendor-order policy example; emits a deterministic refusal record."""
    top_fields={"policy","payload","refusals"}
    policy_fields={"program_id","currency","max_amount","max_vendor_batch_total","approved_vendor_ids","approved_recipient_ids"}
    payload_fields={"type","purchase_order_id","program_id","recipient_id","vendor_id","amount","currency","purpose_code"}
    refusal_fields={"entity_type","entity_id","why","evidence_tier","provenance"}
    codes=[]; reasons=[]
    def fail(code,reason):
        if code not in codes:
            codes.append(code); reasons.append(reason)
    if not isinstance(payload,dict):
        payload={}; fail("MALFORMED_INPUT","input must be a JSON object")
    if _contains_secret(payload):
        return {"decision":"block","exit_code":2,"reason_codes":["SECRET_SHAPED_INPUT"],"reasons":["secret-shaped input rejected; never paste keys or credentials"],"refusal_memory_entry":None}
    unknown=sorted(set(payload)-top_fields)
    if unknown: fail("UNKNOWN_FIELD","unknown top-level field(s): "+", ".join(unknown))
    policy=payload.get("policy"); intent=payload.get("payload"); refusals=payload.get("refusals",[])
    if not isinstance(policy,dict): policy={}; fail("INVALID_POLICY","policy must be a JSON object")
    if not isinstance(intent,dict): intent={}; fail("MALFORMED_PAYLOAD","payload must be a JSON object")
    if not isinstance(refusals,list): refusals=[]; fail("INVALID_REFUSALS","refusals must be a JSON array")
    extra_policy=sorted(set(policy)-policy_fields)
    extra_payload=sorted(set(intent)-payload_fields)
    if extra_policy or extra_payload:
        fields=["policy."+x for x in extra_policy]+["payload."+x for x in extra_payload]
        fail("UNKNOWN_FIELD","unknown field(s): "+", ".join(fields))
    for i,entry in enumerate(refusals):
        if not isinstance(entry,dict) or set(entry)-refusal_fields:
            fail("UNKNOWN_FIELD",f"unknown or malformed refusal field(s) at refusals[{i}]")
    for key in ("program_id","currency","max_amount","approved_vendor_ids","approved_recipient_ids"):
        if key not in policy: fail("INVALID_POLICY",f"policy.{key} is required")
    for key in ("purchase_order_id","program_id","recipient_id","vendor_id","amount","currency"):
        if key not in intent: fail("MALFORMED_PAYLOAD",f"payload.{key} is required")
    for key in ("approved_vendor_ids","approved_recipient_ids"):
        if key in policy and (not isinstance(policy[key],list) or any(not isinstance(v,str) for v in policy[key])):
            fail("INVALID_POLICY",f"policy.{key} must be an array of strings")
    if "max_vendor_batch_total" in policy:
        try:
            velocity_cap=Decimal(str(policy["max_vendor_batch_total"]))
            if not velocity_cap.is_finite() or velocity_cap<=0 or velocity_cap.as_tuple().exponent < -2:
                raise InvalidOperation
        except (InvalidOperation,ValueError):
            fail("INVALID_POLICY","policy.max_vendor_batch_total must be a positive decimal with at most 2 decimal places")
    currency=policy.get("currency")
    if not isinstance(currency,str) or not currency:
        fail("INVALID_POLICY","policy.currency must be a non-empty string")
    if intent.get("currency")!=currency:
        fail("CURRENCY_MISMATCH","payload currency does not match policy currency")
    if intent.get("program_id")!=policy.get("program_id"):
        fail("PROGRAM_MISMATCH","payload program_id does not match policy program_id")
    try:
        amount=Decimal(str(intent.get("amount","")))
        cap=Decimal(str(policy.get("max_amount","")))
        if not amount.is_finite() or not cap.is_finite() or amount<=0 or cap<=0:
            raise InvalidOperation
        if amount.as_tuple().exponent < -2 or cap.as_tuple().exponent < -2:
            fail("AMOUNT_PRECISION","amount and cap may have at most 2 decimal places")
        if amount>cap: fail("AMOUNT_OVER_CAP",f"amount {format(amount,'f')} exceeds cap {format(cap,'f')} {currency}")
    except (InvalidOperation,ValueError):
        fail("AMOUNT_MALFORMED","amount and policy cap must be positive decimal values")
    approved_vendors=policy.get("approved_vendor_ids") if isinstance(policy.get("approved_vendor_ids"),list) else []
    approved_recipients=policy.get("approved_recipient_ids") if isinstance(policy.get("approved_recipient_ids"),list) else []
    normalized_vendor=normalize_entity_id(intent.get("vendor_id"))
    approved_vendor_keys={normalize_entity_id(v) for v in approved_vendors if isinstance(v,str)}
    if not normalized_vendor or normalized_vendor not in approved_vendor_keys:
        fail("VENDOR_NOT_ALLOWLISTED","vendor_id is not in the approved vendor allowlist")
    if not isinstance(intent.get("recipient_id"),str) or intent.get("recipient_id") not in approved_recipients:
        fail("RECIPIENT_NOT_ALLOWLISTED","recipient_id is not in the approved recipient allowlist")
    matched=[]
    for entry in refusals:
        if isinstance(entry,dict) and entry.get("entity_type") in ("vendor","recipient"):
            field="vendor_id" if entry["entity_type"]=="vendor" else "recipient_id"
            if (normalize_entity_id(entry.get("entity_id"))==normalized_vendor if field=="vendor_id" else entry.get("entity_id")==intent.get(field)):
                matched.append(entry)
    if matched: fail("REMEMBERED_REFUSAL","payload matches a locally supplied refusal-memory entry")
    canonical=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False)
    intent_hash=hashlib.sha256(canonical.encode()).hexdigest()
    decision="block" if codes else "allow"
    refusal_entry=None
    if codes:
        body={"intent_hash":intent_hash,"decision":"block","reason_codes":codes,"vendor_id":intent.get("vendor_id"),"recipient_id":intent.get("recipient_id"),"provenance":"local deterministic CVA policy check"}
        refusal_entry={**body,"prev_hash":"GENESIS"}
        refusal_entry["hash"]=hashlib.sha256(json.dumps(refusal_entry,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    return {"decision":decision,"exit_code":0 if decision=="allow" else 2,"reason_codes":codes,"reasons":reasons,"intent_hash":intent_hash,"refusal_memory_entry":refusal_entry,"persistence":"emitted record only; not written to durable storage"}

def demo():
    memory=RefusalMemory(); memory.remember_refusal("G"+"A"*55,"phishing recovery lure, refused 2026-12-26",provenance="synthetic demo")
    cases=[{"destination":"G"+"B"*55,"amount":"10","asset":"XLM","network":"testnet","memo":"root-guard demo"},{"destination":"G"+"A"*55,"amount":"10","asset":"XLM","network":"testnet"},{"destination":"G"+"B"*55,"amount":"5000","asset":"XLM","network":"public"}]
    for c in cases: print(json.dumps(evaluate(c,memory.as_refusals()),indent=2))
    print(json.dumps({"refusal_chain_valid":memory.verify_chain(),"refusals":len(memory.entries)}))
def main(argv=None):
    p=argparse.ArgumentParser(description="Local Stellar payment-intent policy check. No signing/network.")
    p.add_argument("--intent-json",help="payment intent JSON; default read stdin")
    p.add_argument("--refusals-json",default="[]",help="refusal list JSON")
    p.add_argument("--cap-xlm",default="100")
    p.add_argument("--demo",action="store_true")
    p.add_argument("--x402-json",help="HTTP 402 challenge JSON")
    p.add_argument("--cva-json",help="local CVA/vendor policy + payload JSON; use - to read stdin")
    p.add_argument("--cva-summary",action="store_true",help="print compact CVA verdict JSON")
    p.add_argument("--auth-entry-xdr",help="base64 SorobanAuthorizationEntry XDR")
    p.add_argument("--cap-usdc",default="1")
    a=p.parse_args(argv)
    if a.demo: demo(); return 0
    if a.cva_json is not None:
        try:
            raw=sys.stdin.read() if a.cva_json=="-" else a.cva_json
            verdict=evaluate_cva(json.loads(raw))
        except Exception as e:
            verdict={"decision":"block","exit_code":2,"reason_codes":["MALFORMED_JSON"],"reasons":[str(e)],"refusal_memory_entry":None}
        print(json.dumps(verdict,sort_keys=True,separators=(",",":" ) if a.cva_summary else None))
        return verdict["exit_code"]
    if a.x402_json:
        try: verdict=verify_stellar_x402_intent(json.loads(a.x402_json),a.auth_entry_xdr,json.loads(a.refusals_json),cap_usdc=a.cap_usdc)
        except Exception as e: verdict={"decision":"block","exit_code":2,"reason_codes":["MALFORMED_JSON"],"reasons":[str(e)]}
        print(json.dumps(verdict,indent=2,sort_keys=True)); return verdict["exit_code"]
    try:
        intent=json.loads(a.intent_json if a.intent_json else sys.stdin.read())
        refusals=json.loads(a.refusals_json)
    except Exception as e:
        print(json.dumps({"decision":"block","verdict":"BLOCK","reason_codes":["MALFORMED_JSON"],"reasons":[str(e)]})); return 2
    verdict=evaluate(intent,refusals,cap_xlm=a.cap_xlm)
    print(json.dumps(verdict,indent=2,sort_keys=True))
    return 0 if verdict["decision"]=="allow" else 2
if __name__=="__main__": raise SystemExit(main())
