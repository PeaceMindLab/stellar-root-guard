"""Versioned, domain-separated digest and HMAC checkpoint binding."""
from __future__ import annotations
import hashlib, hmac, json
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "0.2"

def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()

def file_payload(path: str | Path) -> Any:
    p = Path(path)
    if p.suffix.lower() == ".csv":
        import csv
        with p.open(newline="", encoding="utf-8-sig") as f:
            return [{k: row[k] for k in sorted(row)} for row in csv.DictReader(f)]
    return json.loads(p.read_text(encoding="utf-8"))

def reviewed_digest(value: Any, policy_version: str, config: Any, mode: str) -> str:
    envelope = {"schema_version": SCHEMA_VERSION, "mode": mode, "policy_version": policy_version, "config": config, "reviewed": value}
    return sha256_bytes(canonical_json(envelope))

def checkpoint(input_digest: str, decision_log_digest: str, policy_version: str, timestamp_utc: str, key: str | bytes | None = None) -> dict:
    body = {"schema_version": SCHEMA_VERSION, "input_digest": input_digest, "decision_log_digest": decision_log_digest, "policy_version": policy_version, "timestamp_utc": timestamp_utc}
    if key is not None:
        raw = key.encode() if isinstance(key, str) else key
        body["hmac_sha256"] = hmac.new(raw, canonical_json(body), hashlib.sha256).hexdigest()
    body["checkpoint_digest"] = sha256_bytes(canonical_json(body))
    return body

def verify_checkpoint(body: dict, key: str | bytes, reviewed_digest_value: str | None = None) -> tuple[bool, str]:
    if not isinstance(body, dict) or "hmac_sha256" not in body:
        return False, "CHECKPOINT_HMAC_MISSING"
    expected_input = body.get("input_digest")
    if reviewed_digest_value is not None and expected_input != reviewed_digest_value:
        return False, "REVIEWED_DIGEST_MISMATCH"
    unsigned = {k: v for k, v in body.items() if k not in ("hmac_sha256", "checkpoint_digest")}
    raw = key.encode() if isinstance(key, str) else key
    expected = hmac.new(raw, canonical_json(unsigned), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, str(body.get("hmac_sha256"))), "OK" if hmac.compare_digest(expected, str(body.get("hmac_sha256"))) else "CHECKPOINT_HMAC_INVALID"
