#!/usr/bin/env python3
import csv,json,hashlib,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent))
try:
 from cva_batch_preflight import evaluate
except Exception:
 evaluate=None
PII={'full_name','phone','national_id','account_number','approved_by'}
def main(p):
 rows=list(csv.DictReader(open(p,newline='',encoding='utf-8')))
 safe=[{k:v for k,v in r.items() if k not in PII} for r in rows]
 verdicts=evaluate(safe) if evaluate else {'records':safe}
 print(json.dumps({'verdicts':verdicts,'checkpoint':hashlib.sha256(json.dumps(safe,sort_keys=True).encode()).hexdigest()},indent=2))
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else 'synthetic.csv')
