"""Dependency-free local pre-submission control engine."""
from __future__ import annotations
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
import hashlib, json
from .alias_collision import collision_report, normalize
from .digest_binding import canonical_json, reviewed_digest

REASON_TEXT = {"VENDOR_NOT_ALLOWLISTED":"vendor is not in the configured allowlist", "DUPLICATE_PAYMENT_ID":"payment or invoice ID repeats in this batch", "AMOUNT_OVER_CAP":"amount exceeds configured cap", "VENDOR_ROLLING_CAP":"vendor cumulative amount exceeds the configured window cap", "BUDGET_NOT_APPROVED":"budget/project reference is not approved", "MISSING_APPROVAL":"reviewed approval marker is missing", "ALIAS_COLLISION":"normalized aliases collide and require review", "ELIGIBILITY_FAILED":"beneficiary eligibility check failed", "ENTITLEMENT_EXCEEDED":"amount exceeds beneficiary entitlement", "DUPLICATE_BENEFIT_REVIEW":"possible duplicate benefit requires human review"}

def _dec(v):
    d = Decimal(str(v));
    if not d.is_finite(): raise InvalidOperation
    return d

def evaluate_batch(records: list[dict], policy: dict, mode: str = "vendor", history_rows: list[dict] | None = None) -> dict:
    codes_by_row=[]; seen=set(); totals=defaultdict(lambda: Decimal("0")); allowed=blocked=review=0
    aliases = policy.get("alias_map", {}) if isinstance(policy.get("alias_map", {}), dict) else {}
    collisions = collision_report(records, policy.get("identity_field", "vendor_id"), policy.get("normalization_rules")) if mode == "beneficiary_cva" else []
    collision_keys={x["normalized"] for x in collisions}
    for i, row in enumerate(records):
        codes=[]; reasons=[]; ref=str(row.get("payment_id", row.get("id", i+1)))
        vendor=str(row.get("vendor_id", "")); identity=str(row.get(policy.get("identity_field", "household_id"), ""))
        try: amount=_dec(row.get("amount", ""))
        except Exception: amount=Decimal("0"); codes.append("AMOUNT_MALFORMED")
        if mode == "vendor":
            if vendor not in policy.get("vendor_allowlist", policy.get("approved_vendor_ids", [])): codes.append("VENDOR_NOT_ALLOWLISTED")
            if ref in seen: codes.append("DUPLICATE_PAYMENT_ID")
            seen.add(ref); totals[vendor] += amount
            if amount > _dec(policy.get("max_single_payout", policy.get("max_amount", "0"))): codes.append("AMOUNT_OVER_CAP")
            if totals[vendor] > _dec(policy.get("max_vendor_batch_total", "1e999")): codes.append("VENDOR_ROLLING_CAP")
            if row.get("budget_ref") and row["budget_ref"] not in policy.get("approved_budget_refs", []): codes.append("BUDGET_NOT_APPROVED")
            if policy.get("require_reviewed", False) and not row.get("reviewed", False): codes.append("MISSING_APPROVAL")
        else:
            if normalize(identity, policy.get("normalization_rules")) in collision_keys: codes.append("ALIAS_COLLISION")
            if row.get("eligible") is False: codes.append("ELIGIBILITY_FAILED")
            if "entitlement" in row and amount > _dec(row["entitlement"]): codes.append("ENTITLEMENT_EXCEEDED")
            if row.get("possible_duplicate"): codes.append("DUPLICATE_BENEFIT_REVIEW")
        reasons.extend(REASON_TEXT.get(c, c.lower().replace("_", " ")) for c in codes)
        is_block=bool(codes) and mode == "vendor"; blocked += is_block; allowed += not is_block and not codes; review += int(bool(codes) and mode == "beneficiary_cva")
        codes_by_row.append({"row_reference": ref, "decision": "BLOCK" if is_block else "REVIEW" if codes else "ALLOW", "reason_codes": codes, "reasons": reasons})
    payload={"mode":mode,"policy_version":policy.get("policy_version","0.2.0"),"records":records,"decisions":codes_by_row,"collision_report":collisions}
    digest=hashlib.sha256(canonical_json(payload)).hexdigest()
    return {"mode":mode,"total":len(records),"allowed":allowed,"blocked":blocked,"review":review,"decisions":codes_by_row,"collision_report":collisions,"input_digest":reviewed_digest(records, policy.get("policy_version","0.2.0"), policy, mode),"decision_log_digest":digest,"generated_at_utc":datetime.now(timezone.utc).isoformat().replace("+00:00","Z")}

def load_records(path: str):
    from pathlib import Path
    p=Path(path)
    if p.suffix.lower()==".csv":
        import csv
        with p.open(newline="", encoding="utf-8-sig") as f: return list(csv.DictReader(f))
    data=json.loads(p.read_text(encoding="utf-8")); return data.get("records", data) if isinstance(data, dict) else data
