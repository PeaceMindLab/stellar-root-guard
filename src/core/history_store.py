"""Local SQLite decision history; never a permanent humanitarian blocklist."""
from __future__ import annotations
import hashlib, json, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from .digest_binding import canonical_json

EVENTS = {"ALLOW", "BLOCK", "EXCEPTION", "REVIEW", "APPEAL", "EXPIRY", "CORRECTION"}

class HistoryStore:
    def __init__(self, path: str | Path = "decision_history.db", retention_days: int = 365):
        self.path = str(path); self.retention_days = retention_days
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL"); self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("""CREATE TABLE IF NOT EXISTS events (
          event_id TEXT PRIMARY KEY, timestamp_utc TEXT NOT NULL, mode TEXT NOT NULL,
          batch_id TEXT, file_digest_sha256 TEXT, policy_version TEXT, reason_code TEXT,
          row_reference TEXT, alias_collision_ref TEXT, reviewer_placeholder TEXT,
          expiry_timestamp TEXT, parent_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
          event_type TEXT NOT NULL, decision TEXT, details_json TEXT NOT NULL)""")
        self.db.commit()

    def append(self, event_type: str, *, mode: str, batch_id: str = "", file_digest_sha256: str = "", policy_version: str = "0.2.0", reason_code: str = "", row_reference: str = "", alias_collision_ref: str = "", reviewer_placeholder: str = "unassigned", expiry_timestamp: str | None = None, decision: str = "", details: dict[str, Any] | None = None) -> dict[str, Any]:
        if event_type not in EVENTS: raise ValueError(f"unsupported event type: {event_type}")
        if mode == "beneficiary_cva" and event_type == "BLOCK" and not expiry_timestamp:
            raise ValueError("beneficiary_cva blocks require an expiry timestamp; use EXCEPTION/REVIEW for unresolved cases")
        prev = self.db.execute("SELECT event_hash FROM events ORDER BY rowid DESC LIMIT 1").fetchone()
        parent = prev[0] if prev else "GENESIS"
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        event = {"event_id": str(uuid.uuid4()), "timestamp_utc": now, "mode": mode, "batch_id": batch_id, "file_digest_sha256": file_digest_sha256, "policy_version": policy_version, "reason_code": reason_code, "row_reference": row_reference, "alias_collision_ref": alias_collision_ref, "reviewer_placeholder": reviewer_placeholder, "expiry_timestamp": expiry_timestamp, "parent_hash": parent, "event_type": event_type, "decision": decision, "details": details or {}}
        event["event_hash"] = hashlib.sha256(canonical_json(event)).hexdigest()
        self.db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", tuple(event[k] if k != "details" else json.dumps(event[k], sort_keys=True) for k in ("event_id","timestamp_utc","mode","batch_id","file_digest_sha256","policy_version","reason_code","row_reference","alias_collision_ref","reviewer_placeholder","expiry_timestamp","parent_hash","event_hash","event_type","decision","details")))
        self.db.commit(); return event

    def list(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT * FROM events ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def verify_chain(self) -> bool:
        rows = self.db.execute("SELECT * FROM events ORDER BY rowid").fetchall(); parent = "GENESIS"
        for row in rows:
            d = dict(row); stored = d.pop("event_hash"); d["details"] = json.loads(d.pop("details_json")); d["parent_hash"] = d["parent_hash"]
            if d["parent_hash"] != parent or hashlib.sha256(canonical_json(d)).hexdigest() != stored: return False
            parent = stored
        return True

    def close(self): self.db.close()
