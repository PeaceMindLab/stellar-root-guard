#!/usr/bin/env python3
"""Synthetic-only batch preflight for the local CVA policy example.

No network access, signing, custody, payment initiation, or file uploads.
Never use beneficiary personal data or production payout files.
Python 3.10+ standard library only.

JSON input schema:
{
  "policy": { ... },
  "refusals": [{"entity_type": "vendor", "entity_id": "V-9", "why": "..."}],
  "records": [{"record_id": "PAY-001", "payload": { ... }}]
}
Each record may use record_id or legacy batch_id as its unique row identifier.
CSV input needs one of those ID columns and approved CVA payload columns.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import json
import os
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from guard import evaluate_cva, normalize_entity_id  # noqa: E402

PAYLOAD_FIELDS = {"type", "purchase_order_id", "program_id", "recipient_id", "vendor_id", "amount", "currency", "purpose_code"}
RECORD_FIELDS = {"record_id", "batch_id", "payload"}
CONTEXT_FIELDS = {"policy", "refusals", "payload"}
CHECKPOINT_FIELD = "tamper_evident_checkpoint_sha256"
HMAC_FIELD = "checkpoint_hmac_sha256"
INVALID_SIGNATURE = "ERR_CHECKPOINT_SIGNATURE_INVALID"


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def checkpoint_digest(report: dict[str, Any]) -> str:
    """Hash all report content except the digest and its HMAC envelope fields."""
    body = {key: value for key, value in report.items() if key not in (CHECKPOINT_FIELD, HMAC_FIELD)}
    return hashlib.sha256(_canonical_json(body)).hexdigest()


def _key_from_environment(env_name: str | None) -> bytes | None:
    if not env_name:
        return None
    secret = os.environ.get(env_name)
    if not secret:
        raise ValueError(f"{INVALID_SIGNATURE}: signing key environment variable is missing or empty")
    return secret.encode("utf-8")


def attach_checkpoint(report: dict[str, Any], key: bytes | None) -> dict[str, Any]:
    signed = dict(report)
    signed[CHECKPOINT_FIELD] = checkpoint_digest(signed)
    signed[HMAC_FIELD] = hmac.new(key, signed[CHECKPOINT_FIELD].encode("ascii"), hashlib.sha256).hexdigest() if key else None
    return signed


def verify_report(report: Any, key: bytes | None) -> bool:
    if not isinstance(report, dict) or not key:
        return False
    digest = report.get(CHECKPOINT_FIELD)
    signature = report.get(HMAC_FIELD)
    if not isinstance(digest, str) or not isinstance(signature, str):
        return False
    if len(digest) != 64 or len(signature) != 64 or any(ch not in "0123456789abcdef" for ch in digest + signature):
        return False
    try:
        expected_digest = checkpoint_digest(report)
    except (TypeError, ValueError, UnicodeError):
        return False
    if not hmac.compare_digest(digest, expected_digest):
        return False
    expected_signature = hmac.new(key, digest.encode("ascii"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected_signature)


def _read_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as stream:
            return json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON file {path}: {exc}") from exc


def _validate_context(context: Any) -> tuple[dict[str, Any], list[Any]]:
    if not isinstance(context, dict):
        raise ValueError("context must be a JSON object")
    unknown = set(context) - CONTEXT_FIELDS
    if unknown:
        raise ValueError("unknown context field(s): " + ", ".join(sorted(unknown)))
    policy, refusals = context.get("policy"), context.get("refusals", [])
    if not isinstance(policy, dict) or not isinstance(refusals, list):
        raise ValueError("context.policy must be an object and context.refusals an array")
    return policy, refusals


def _records_from_json(document: Any) -> tuple[dict[str, Any], list[Any], list[tuple[Any, Any]]]:
    if not isinstance(document, dict):
        raise ValueError("batch JSON must be an object")
    unknown = set(document) - {"policy", "refusals", "records"}
    if unknown:
        raise ValueError("unknown batch field(s): " + ", ".join(sorted(unknown)))
    policy, refusals = _validate_context({k: v for k, v in document.items() if k in {"policy", "refusals"}})
    records = document.get("records")
    if not isinstance(records, list):
        raise ValueError("batch.records must be a JSON array")
    pairs = []
    for record in records:
        if not isinstance(record, dict):
            pairs.append((None, None)); continue
        unknown_record = set(record) - RECORD_FIELDS
        if unknown_record or "payload" not in record or ("record_id" in record and "batch_id" in record):
            pairs.append((record.get("record_id", record.get("batch_id")), None)); continue
        pairs.append((record.get("record_id", record.get("batch_id")), record.get("payload")))
    return policy, refusals, pairs


def _records_from_csv(path: Path) -> list[tuple[Any, Any]]:
    try:
        stream = path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise ValueError(f"cannot read CSV file {path}: {exc}") from exc
    with stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError("CSV needs a header row")
        headers = set(reader.fieldnames)
        ids = headers & {"record_id", "batch_id"}
        if len(ids) != 1:
            raise ValueError("CSV header must include exactly one of record_id or batch_id")
        unknown = headers - ids - PAYLOAD_FIELDS
        if unknown:
            raise ValueError("unknown CSV column(s): " + ", ".join(sorted(unknown)))
        id_field = next(iter(ids))
        pairs = []
        for row in reader:
            if None in row:
                pairs.append((None, None)); continue
            if not any((v or "").strip() for v in row.values()):
                continue
            record_id = row.pop(id_field, None)
            payload = {k: (v or "").strip() for k, v in row.items()}
            pairs.append((record_id.strip() if isinstance(record_id, str) else record_id, payload))
        return pairs


def _demo_input() -> tuple[dict[str, Any], list[Any], list[tuple[Any, Any]]]:
    fixture = _read_json(REPO_ROOT / "examples" / "ngo_cva_disbursement.json")
    policy, _ = _validate_context(fixture)
    policy = dict(policy)
    policy["max_vendor_batch_total"] = policy.get("max_amount", "250.00")
    policy["approved_vendor_ids"] = list(policy.get("approved_vendor_ids", [])) + ["VENDOR-REFUSED-DEMO"]
    refusals = [{"entity_type": "vendor", "entity_id": "VENDOR-REFUSED-DEMO", "why": "synthetic prior refusal example", "evidence_tier": "synthetic", "provenance": "built-in demo"}]
    def payload(po: str, vendor: str = "VENDOR-DEMO-001", amount: str = "125.00") -> dict[str, str]:
        return {"type": "cva_vendor_purchase_order", "purchase_order_id": po, "program_id": "DEMO-CVA-2026", "recipient_id": "RECIPIENT-DEMO-001", "vendor_id": vendor, "amount": amount, "currency": "USD", "purpose_code": "synthetic_demo"}
    pairs = [("DEMO-PAY-001", payload("PO-DEMO-001")), ("DEMO-PAY-002", payload("PO-DEMO-002", amount="100.00")), ("DEMO-PAY-003", payload("PO-DEMO-003", "VENDOR-NOT-APPROVED")), ("DEMO-DUP-004", payload("PO-DEMO-004")), ("DEMO-DUP-004", payload("PO-DEMO-005")), ("DEMO-PAY-006", payload("PO-DEMO-006", "VENDOR-REFUSED-DEMO"))]
    return policy, refusals, pairs


def _amount_as_decimal(payload: Any) -> Decimal | None:
    if not isinstance(payload, dict):
        return None
    try:
        amount = Decimal(str(payload.get("amount", "")))
        return amount if amount.is_finite() and amount > 0 else None
    except (InvalidOperation, ValueError):
        return None


def run_preflight(policy: dict[str, Any], refusals: list[Any], pairs: list[tuple[Any, Any]]) -> dict[str, Any]:
    id_counts = Counter(normalize_entity_id(record_id) for record_id, _ in pairs if normalize_entity_id(record_id))
    vendor_totals: defaultdict[str, Decimal] = defaultdict(Decimal)
    try:
        vendor_cap = Decimal(str(policy.get("max_vendor_batch_total", policy.get("max_amount", ""))))
        if not vendor_cap.is_finite() or vendor_cap <= 0:
            vendor_cap = None
    except (InvalidOperation, ValueError):
        vendor_cap = None
    reason_counts: Counter[str] = Counter()
    lines: list[dict[str, Any]] = []
    allowed = 0
    for index, (record_id, payload) in enumerate(pairs, start=1):
        codes: list[str] = []
        normalized_record_id = normalize_entity_id(record_id)
        if not normalized_record_id:
            codes.append("MISSING_RECORD_ID")
        elif id_counts[normalized_record_id] > 1:
            codes.append("DUPLICATE_BATCH_ID")
        if not isinstance(payload, dict):
            codes.append("MALFORMED_RECORD")
        else:
            try:
                verdict = evaluate_cva({"policy": policy, "payload": payload, "refusals": refusals})
                for code in verdict.get("reason_codes", []):
                    if code not in codes:
                        codes.append(code)
            except Exception:
                codes.append("EVALUATION_ERROR")
            # Accumulate only otherwise-valid instructions: rejected rows cannot
            # inflate this batch's executed-intent velocity calculation.
            vendor_key = normalize_entity_id(payload.get("vendor_id"))
            amount = _amount_as_decimal(payload)
            if not codes and vendor_key and amount is not None:
                vendor_totals[vendor_key] += amount
                if vendor_cap is not None and vendor_totals[vendor_key] > vendor_cap:
                    codes.append("ERR_VENDOR_VELOCITY_CAP_EXCEEDED")
        is_allowed = not codes
        if is_allowed:
            allowed += 1
        else:
            reason_counts.update(codes)
        lines.append({"record_number": index, "record_id": record_id, "decision": "ALLOW" if is_allowed else "BLOCK", "reason_codes": codes})
    total = len(pairs)
    return {"total_checked": total, "allowed": allowed, "blocked": total - allowed, "blocked_by_reason_code": dict(sorted(reason_counts.items())), "records": lines}


def print_report(report: dict[str, Any]) -> None:
    print("SYNTHETIC-ONLY LOCAL PREFLIGHT — no network access or funds movement")
    for row in report["records"]:
        print(f"Record {row['record_number']:03d}: {row['decision']} | reason_codes: {', '.join(row['reason_codes']) or 'none'}")
    print("\nSummary")
    for label, key in (("Total checked", "total_checked"), ("Allowed", "allowed"), ("Blocked", "blocked")):
        print(f"  {label + ':':16s}{report[key]}")
    print("  Blocked by reason code:")
    codes = set(report["blocked_by_reason_code"]) | {"AMOUNT_OVER_CAP", "VENDOR_NOT_ALLOWLISTED", "DUPLICATE_BATCH_ID", "REMEMBERED_REFUSAL", "ERR_VENDOR_VELOCITY_CAP_EXCEEDED"}
    for code in sorted(codes):
        print(f"    {code}: {report['blocked_by_reason_code'].get(code, 0)}")
    if CHECKPOINT_FIELD in report:
        print(f"  {CHECKPOINT_FIELD}: {report[CHECKPOINT_FIELD]}")
        print(f"  {HMAC_FIELD}: {report[HMAC_FIELD] or 'not signed'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a standard-library-only local CVA payout-batch preflight.")
    parser.add_argument("input", nargs="?", help="batch JSON or CSV file")
    parser.add_argument("--context", help="JSON policy/refusals file required for CSV input")
    parser.add_argument("--demo", action="store_true", help="run built-in synthetic cases")
    parser.add_argument("--hmac-key-env", metavar="ENV_NAME", help="environment variable holding the reviewer HMAC key; never stored in the report")
    parser.add_argument("--output-json", metavar="PATH", help="write the complete checkpoint report as JSON")
    parser.add_argument("--verify-report", metavar="PATH", help="verify a previously saved signed JSON report (requires --hmac-key-env)")
    args = parser.parse_args(argv)

    if args.verify_report:
        if args.input or args.context or args.demo or args.output_json:
            parser.error("--verify-report cannot be combined with input, --context, --demo, or --output-json")
        if not args.hmac_key_env:
            parser.error("--verify-report requires --hmac-key-env")
        try:
            key = _key_from_environment(args.hmac_key_env)
            report = _read_json(Path(args.verify_report))
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        if verify_report(report, key):
            print("CHECKPOINT_SIGNATURE_VALID")
            return 0
        print(INVALID_SIGNATURE, file=sys.stderr)
        return 2

    try:
        key = _key_from_environment(args.hmac_key_env)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.demo:
        if args.input or args.context:
            parser.error("--demo cannot be combined with input or --context")
        policy, refusals, pairs = _demo_input()
    else:
        if not args.input:
            parser.error("provide an input file or use --demo")
        path = Path(args.input)
        try:
            if path.suffix.lower() == ".json":
                if args.context:
                    parser.error("--context is only used with CSV input")
                policy, refusals, pairs = _records_from_json(_read_json(path))
            elif path.suffix.lower() == ".csv":
                if not args.context:
                    parser.error("CSV input requires --context with policy and optional refusals")
                policy, refusals = _validate_context(_read_json(Path(args.context)))
                pairs = _records_from_csv(path)
            else:
                parser.error("input file must end in .json or .csv")
        except ValueError as exc:
            print(f"Input error: {exc}", file=sys.stderr)
            return 2

    report = attach_checkpoint(run_preflight(policy, refusals, pairs), key)
    if args.output_json:
        try:
            with Path(args.output_json).open("w", encoding="utf-8") as stream:
                json.dump(report, stream, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
                stream.write("\n")
        except OSError as exc:
            print(f"Output error: {exc}", file=sys.stderr)
            return 2
    print_report(report)
    return 0 if report["blocked"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
