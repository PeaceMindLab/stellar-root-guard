"""Conservative alias handling: ambiguity becomes review, never silent merging."""
from __future__ import annotations
import re, unicodedata

def normalize(value: str, rules: dict | None = None) -> str:
    if not isinstance(value, str): return ""
    rules = rules or {"unicode_nfkc": True, "casefold": True, "trim_whitespace": True}
    out = unicodedata.normalize("NFKC", value) if rules.get("unicode_nfkc", True) else value
    if rules.get("trim_whitespace", True): out = " ".join(out.strip().split())
    if rules.get("casefold", True): out = out.casefold()
    if rules.get("remove_punctuation", False): out = re.sub(r"[^\w\s]", "", out)
    return out

def collision_report(values: list[dict], field: str, rules: dict | None = None) -> list[dict]:
    buckets: dict[str, list[dict]] = {}
    for row in values:
        raw = row.get(field)
        buckets.setdefault(normalize(raw, rules), []).append({"raw": raw, "row_reference": row.get("row_reference", row.get("id", ""))})
    return [{"normalized": key, "values": members, "reason_code": "ALIAS_COLLISION"} for key, members in buckets.items() if len({str(x["raw"]) for x in members}) > 1]
