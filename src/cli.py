from __future__ import annotations
import argparse, csv, json, sys, hashlib
from datetime import datetime, timezone, timedelta
from pathlib import Path
from .core.engine import evaluate_batch, load_records
from .core.history_store import HistoryStore
from .core.digest_binding import file_payload, reviewed_digest, checkpoint, verify_checkpoint

def _obj(path):
    return json.loads(Path(path).read_text())
def cmd_preflight(a):
    data=load_records(a.input); policy=_obj(a.policy); result=evaluate_batch(data, policy, a.mode)
    if a.history_db:
        h=HistoryStore(a.history_db)
        for d in result["decisions"]:
            ev="ALLOW" if d["decision"]=="ALLOW" else "EXCEPTION" if a.mode=="beneficiary_cva" else "BLOCK"
            expiry=(datetime.now(timezone.utc)+timedelta(days=policy.get("exception_days",30))).isoformat().replace("+00:00","Z") if ev in ("BLOCK","EXCEPTION") else None
            h.append(ev, mode=a.mode, batch_id=a.batch_id, file_digest_sha256=result["input_digest"], policy_version=policy.get("policy_version","0.2.0"), reason_code=(d["reason_codes"] or [""])[0], row_reference=d["row_reference"], expiry_timestamp=expiry, decision=d["decision"], details=d)
        h.close()
    print(json.dumps(result, indent=2, sort_keys=True)); return 2 if result["blocked"] else 0
def cmd_history(a):
    h=HistoryStore(a.db); print(json.dumps({"chain_valid":h.verify_chain(),"events":h.list(a.limit)},indent=2)); h.close(); return 0
def cmd_reconcile(a):
    sent=load_records(a.sent); returned=load_records(a.returned); key=a.key
    s={str(x.get(key)):x for x in sent}; r={str(x.get(key)):x for x in returned}; rows=[]
    for k,x in s.items():
        if k not in r: rows.append({"reference":k,"status":"UNMATCHED_SENT"}); continue
        y=r[k]; status="MATCHED"
        if str(x.get("amount")) != str(y.get("amount")): status="AMOUNT_MISMATCH"
        if y.get("status","").lower() in ("failed","returned"): status="FAILED_PAYMENT"
        rows.append({"reference":k,"status":status})
    for k in r.keys()-s.keys(): rows.append({"reference":k,"status":"ORPHAN_RETURN"})
    out={"matched":sum(x["status"]=="MATCHED" for x in rows),"rows":rows,"unmatched":sum(x["status"]=="UNMATCHED_SENT" for x in rows),"orphan_returns":sum(x["status"]=="ORPHAN_RETURN" for x in rows),"failed_payments":sum(x["status"]=="FAILED_PAYMENT" for x in rows),"amount_mismatch":sum(x["status"]=="AMOUNT_MISMATCH" for x in rows)}
    print(json.dumps(out,indent=2)); return 2 if out["unmatched"] or out["orphan_returns"] or out["failed_payments"] or out["amount_mismatch"] else 0
def cmd_verify(a):
    reviewed=file_payload(a.reviewed); policy=_obj(a.policy); digest=reviewed_digest(reviewed, policy.get("policy_version","0.2.0"), policy, a.mode); body=_obj(a.checkpoint); ok,code=verify_checkpoint(body,a.hmac_key,digest)
    exported_digest=hashlib.sha256(Path(a.exported).read_bytes()).hexdigest() if a.exported else None
    if ok and body.get("exported_digest") and body.get("exported_digest") != exported_digest: ok,code=False,"EXPORTED_DIGEST_MISMATCH"
    print(json.dumps({"verified":ok,"code":code,"reviewed_digest":digest,"exported_digest":exported_digest},indent=2)); return 0 if ok else 2
def cmd_generate(a):
    rows=[{"payment_id":f"P{i}","vendor_id":"V1" if i%4 else "VX","amount":"25.00","budget_ref":"PROG-2026-A","reviewed":True} for i in range(a.rows)]
    if a.output: Path(a.output).write_text(json.dumps({"records":rows},indent=2))
    else: print(json.dumps({"records":rows},indent=2))
    return 0
def main(argv=None):
    p=argparse.ArgumentParser(prog="stellar-root-guard"); sub=p.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("preflight"); q.add_argument("--input",required=True); q.add_argument("--policy",required=True); q.add_argument("--mode",choices=["vendor","beneficiary_cva"],default="vendor"); q.add_argument("--history-db"); q.add_argument("--batch-id",default="local"); q.set_defaults(fn=cmd_preflight)
    q=sub.add_parser("history"); q.add_argument("--db",default="decision_history.db"); q.add_argument("--limit",type=int,default=100); q.set_defaults(fn=cmd_history)
    q=sub.add_parser("reconcile-return"); q.add_argument("--sent",required=True); q.add_argument("--returned",required=True); q.add_argument("--key",default="payment_id"); q.set_defaults(fn=cmd_reconcile)
    q=sub.add_parser("verify-export"); q.add_argument("--reviewed",required=True); q.add_argument("--exported",required=False); q.add_argument("--checkpoint",required=True); q.add_argument("--policy",required=True); q.add_argument("--mode",default="vendor"); q.add_argument("--hmac-key",required=True); q.set_defaults(fn=cmd_verify)
    q=sub.add_parser("generate-synthetic"); q.add_argument("--rows",type=int,default=20); q.add_argument("--output"); q.set_defaults(fn=cmd_generate)
    q=sub.add_parser("benchmark"); q.add_argument("--rows",type=int,default=1000); q.set_defaults(fn=lambda a: cmd_generate(argparse.Namespace(rows=a.rows,output=None)))
    a=p.parse_args(argv); return a.fn(a)
if __name__ == "__main__": raise SystemExit(main())
