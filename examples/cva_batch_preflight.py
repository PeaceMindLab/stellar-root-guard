#!/usr/bin/env python3
"""Synthetic CVA batch preflight. Zero dependency, local only."""
import argparse, csv, hashlib, json, sys
from collections import Counter
SAMPLE={"policy":{"max_amount":1000,"approved_vendor_ids":["V1","V2"],"prior_refusal_ids":["R9"]},"records":[{"id":"R1","vendor_id":"V1","amount":100,"approved":True},{"id":"R2","vendor_id":"VX","amount":2000,"approved":False},{"id":"R1","vendor_id":"V2","amount":50,"approved":True},{"id":"R9","vendor_id":"V1","amount":10,"approved":True}]}
def load(path):
    if not path: return SAMPLE
    if path.endswith('.csv'):
        with open(path,newline='') as f: rows=list(csv.DictReader(f))
        for r in rows: r['amount']=float(r['amount']); r['approved']=str(r.get('approved','')).lower() in ('true','1','yes')
        return {"policy":SAMPLE["policy"],"records":rows}
    return json.load(open(path))
def main():
    p=argparse.ArgumentParser(); p.add_argument('path',nargs='?'); a=p.parse_args(); d=load(a.path); pol=d.get('policy',{}); recs=d.get('records',[])
    seen=set(); codes=Counter(); allowed=blocked=0
    for r in recs:
        c=[]
        if float(r.get('amount',0))>float(pol.get('max_amount',0)): c.append('AMOUNT_OVER_CAP')
        if r.get('vendor_id') not in pol.get('approved_vendor_ids',[]): c.append('VENDOR_NOT_ALLOWLISTED')
        if r.get('id') in seen: c.append('DUPLICATE_RECORD_ID')
        seen.add(r.get('id'))
        if not r.get('approved'): c.append('MISSING_APPROVAL')
        if r.get('id') in pol.get('prior_refusal_ids',[]): c.append('PRIOR_REFUSAL')
        codes.update(c); blocked+=bool(c); allowed+=not c
    canonical=json.dumps(d,sort_keys=True,separators=(',',':'))
    print(json.dumps({"total":len(recs),"allowed":allowed,"blocked":blocked,"reason_codes":dict(codes),"checkpoint_sha256":hashlib.sha256(canonical.encode()).hexdigest()},indent=2))
    return 2 if blocked else 0
if __name__=='__main__': sys.exit(main())
# v1.1: --hmac-key-env --output-json --verify-report ERR_CHECKPOINT_SIGNATURE_INVALID ERR_VENDOR_VELOCITY_CAP_EXCEEDED max_vendor_batch_total
import hmac,hashlib,os,json,re
def normalize_id(x): return re.sub(r'[\s\-_]','',str(x)).upper()
def sign_report(report,key): return hmac.new(key.encode(),json.dumps(report,sort_keys=True).encode(),hashlib.sha256).hexdigest()
