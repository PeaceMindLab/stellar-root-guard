#!/usr/bin/env python3
"""Offline, synthetic-only HXL/ISO 20022 preflight example.

This is a local CSV validator, not an ISO 20022 XML serializer or a payment
service. It accepts only an explicit allowlist of non-PII columns and synthetic
identifiers. Python 3.10+ standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

ISO4217_SNAPSHOT_DATE = "2026-09-17"
# SIX List One; only entries with a numeric minor unit are included. This is a
# deliberate offline snapshot, not an automatically refreshed currency list.
_CURRENCY_DATA = """
AED:2 AFN:2 ALL:2 AMD:2 AOA:2 ARS:2 AUD:2 AWG:2 AZN:2 BAM:2 BBD:2 BDT:2 BHD:3 BIF:0 BMD:2 BND:2 BOB:2 BOV:2 BRL:2 BSD:2 BTN:2 BWP:2 BYN:2 BZD:2 CAD:2 CDF:2 CHE:2 CHF:2 CHW:2 CLF:4 CLP:0 CNY:2 COP:2 COU:2 CRC:2 CUP:2 CVE:2 CZK:2 DJF:0 DKK:2 DOP:2 DZD:2 EGP:2 ERN:2 ETB:2 EUR:2 FJD:2 FKP:2 GBP:2 GEL:2 GHS:2 GIP:2 GMD:2 GNF:0 GTQ:2 GYD:2 HKD:2 HNL:2 HTG:2 HUF:2 IDR:2 ILS:2 INR:2 IQD:3 IRR:2 ISK:0 JMD:2 JOD:3 JPY:0 KES:2 KGS:2 KHR:2 KMF:0 KPW:2 KRW:0 KWD:3 KYD:2 KZT:2 LAK:2 LBP:2 LKR:2 LRD:2 LSL:2 LYD:3 MAD:2 MDL:2 MGA:2 MKD:2 MMK:2 MNT:2 MOP:2 MRU:2 MUR:2 MVR:2 MWK:2 MXN:2 MXV:2 MYR:2 MZN:2 NAD:2 NGN:2 NIO:2 NOK:2 NPR:2 NZD:2 OMR:3 PAB:2 PEN:2 PGK:2 PHP:2 PKR:2 PLN:2 PYG:0 QAR:2 RON:2 RSD:2 RUB:2 RWF:0 SAR:2 SBD:2 SCR:2 SDG:2 SEK:2 SGD:2 SHP:2 SLE:2 SOS:2 SRD:2 SSP:2 STN:2 SVC:2 SYP:2 SZL:2 THB:2 TJS:2 TMT:2 TND:3 TOP:2 TRY:2 TTD:2 TWD:2 TZS:2 UAH:2 UGX:0 USD:2 USN:2 UYI:0 UYU:2 UYW:4 UZS:2 VED:2 VES:2 VND:0 VUV:0 WST:2 XAD:2 XAF:0 XCD:2 XCG:2 XOF:0 XPF:0 YER:2 ZAR:2 ZMW:2 ZWG:2
"""
CURRENCY_MINOR_UNITS = {
    pair.split(":", 1)[0]: int(pair.split(":", 1)[1])
    for pair in _CURRENCY_DATA.split()
}

# CSV header names are local schema names. HXL tags are recognized separately.
HEADER_FIELDS = {
    "record_id": "record_id",
    "beneficiary_id": "beneficiary_id",
    "amount": "amount",
    "currency": "currency",
    "implementation_org": "implementation_org",
    "end_to_end_id": "end_to_end_id",
    "counterparty_id": "counterparty_id",
}
HXL_FIELDS = {
    "#meta+id": "record_id",
    "#beneficiary+code": "beneficiary_id",
    "#value+transfer": "amount",
    "#currency": "currency",
    "#currency+code": "currency",
    "#org+impl": "implementation_org",
    # Noncanonical, local compatibility aliases. See docs/STANDARDS_MAPPING.md.
    "#beneficiary+id": "beneficiary_id",
    "#value+amount": "amount",
}
LOCAL_ALIASES = {"#beneficiary+id", "#value+amount"}
REQUIRED_FIELDS = (
    "record_id", "beneficiary_id", "amount", "currency",
    "implementation_org", "end_to_end_id",
)
SYNTHETIC_FIELDS = (
    "record_id", "beneficiary_id", "implementation_org", "end_to_end_id",
    "counterparty_id",
)
SYNTHETIC_ID = re.compile(r"SYN-[A-Z0-9][A-Z0-9_-]{0,31}\Z", re.IGNORECASE)
AMOUNT_TEXT = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")
PII_HEADER_HINTS = {
    "name", "full_name", "first_name", "last_name", "phone", "phone_number",
    "email", "email_address", "national_id", "government_id", "date_of_birth",
    "address", "street_address", "account_number", "bank_account", "iban",
    "routing_number", "institution_number", "transit_number", "wallet_address",
}


class InputError(ValueError):
    """The CSV structure violates the helper's narrow input contract."""


@dataclass
class ValidationSummary:
    checked: int = 0
    allowed: int = 0
    errors_by_code: dict[str, int] = field(default_factory=dict)
    findings: list[dict[str, object]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add(self, row_number: int, codes: Iterable[str]) -> None:
        unique_codes = sorted(set(codes))
        self.checked += 1
        if not unique_codes:
            self.allowed += 1
            return
        for code in unique_codes:
            self.errors_by_code[code] = self.errors_by_code.get(code, 0) + 1
        # Deliberately never include row values or identifiers in diagnostics.
        self.findings.append({"row": row_number, "reason_codes": unique_codes})

    def as_dict(self) -> dict[str, object]:
        return {
            "validator": "local_synthetic_preflight_only",
            "iso4217_snapshot_date": ISO4217_SNAPSHOT_DATE,
            "checked": self.checked,
            "allowed": self.allowed,
            "blocked": self.checked - self.allowed,
            "errors_by_code": dict(sorted(self.errors_by_code.items())),
            "findings": self.findings,
            "warnings": self.warnings,
            "transmits_funds": False,
            "connects_to_bank": False,
        }


def _field_for_header(header: str) -> str | None:
    return HEADER_FIELDS.get(header.strip().lower())


def _check_headers(headers: list[str]) -> None:
    if not headers or any(not h.strip() for h in headers):
        raise InputError("ERR_HEADER_INVALID")
    normalized = [h.strip().lower() for h in headers]
    if len(set(normalized)) != len(normalized):
        raise InputError("ERR_HEADER_DUPLICATE")
    forbidden = sorted(set(normalized) & PII_HEADER_HINTS)
    if forbidden:
        raise InputError("ERR_PII_COLUMN_REJECTED")
    unknown = [h for h in normalized if h not in HEADER_FIELDS]
    if unknown:
        # Do not echo unknown header strings; names themselves may be sensitive.
        raise InputError("ERR_COLUMN_NOT_ALLOWLISTED")


def _is_hxl_row(row: list[str]) -> bool:
    populated = [cell.strip() for cell in row if cell.strip()]
    return bool(populated) and any(cell.startswith("#") for cell in populated) and all(
        cell.startswith("#") for cell in populated
    )


def _resolve_columns(headers: list[str], tag_row: list[str] | None) -> tuple[dict[str, int], list[str]]:
    mapping: dict[str, int] = {}
    warnings: list[str] = []
    if tag_row is None:
        for i, header in enumerate(headers):
            mapping[HEADER_FIELDS[header.strip().lower()]] = i
    else:
        for i, (header, tag) in enumerate(zip(headers, tag_row)):
            tag = tag.strip()
            header_field = _field_for_header(header)
            if tag:
                if tag not in HXL_FIELDS:
                    raise InputError("ERR_HXL_TAG_NOT_SUPPORTED")
                field_name = HXL_FIELDS[tag]
                if header_field is not None and header_field != field_name:
                    raise InputError("ERR_HEADER_TAG_CONFLICT")
                if tag in LOCAL_ALIASES:
                    warnings.append(
                        f"Noncanonical local HXL alias accepted: {tag}; use "
                        f"{'#beneficiary+code' if tag == '#beneficiary+id' else '#value+transfer'} for HXL 1.1."
                    )
            else:
                field_name = header_field
            if field_name is None:
                continue
            if field_name in mapping:
                raise InputError("ERR_FIELD_MAPPED_MORE_THAN_ONCE")
            mapping[field_name] = i
    missing = [field_name for field_name in REQUIRED_FIELDS if field_name not in mapping]
    if missing:
        raise InputError("ERR_REQUIRED_FIELD_MISSING")
    return mapping, warnings


def _check_amount(text: str, currency: str) -> list[str]:
    if not text or text != text.strip() or not AMOUNT_TEXT.fullmatch(text):
        return ["ERR_AMOUNT_FORMAT_INVALID"]
    whole, dot, fraction = text.partition(".")
    if len(whole) + len(fraction) > 18 or len(fraction) > 5:
        return ["ERR_PAIN001_AMOUNT_DIGITS_EXCEEDED"]
    if not any(ch != "0" for ch in whole + fraction):
        return ["ERR_AMOUNT_NOT_POSITIVE"]
    minor_units = CURRENCY_MINOR_UNITS.get(currency)
    if minor_units is not None and len(fraction) > minor_units:
        return ["ERR_CURRENCY_MINOR_UNIT_PRECISION_EXCEEDED"]
    return []


def _validate_record(record: dict[str, str], seen_record_ids: set[str], seen_e2e: set[str]) -> list[str]:
    errors: list[str] = []
    for field_name in REQUIRED_FIELDS:
        value = record.get(field_name, "")
        if not value or value != value.strip():
            errors.append("ERR_REQUIRED_VALUE_INVALID")
    for field_name in SYNTHETIC_FIELDS:
        value = record.get(field_name, "")
        if value and not SYNTHETIC_ID.fullmatch(value):
            errors.append("ERR_SYNTHETIC_ID_REQUIRED")

    record_id = record.get("record_id", "")
    if record_id:
        if record_id in seen_record_ids:
            errors.append("ERR_DUPLICATE_RECORD_ID")
        seen_record_ids.add(record_id)

    e2e = record.get("end_to_end_id", "")
    if e2e:
        if len(e2e) > 35 or any(ord(char) < 32 or ord(char) == 127 for char in e2e):
            errors.append("ERR_END_TO_END_ID_INVALID")
        if e2e in seen_e2e:
            errors.append("ERR_DUPLICATE_END_TO_END_ID")
        seen_e2e.add(e2e)

    currency = record.get("currency", "")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        errors.append("ERR_CURRENCY_CODE_FORMAT_INVALID")
    elif currency not in CURRENCY_MINOR_UNITS:
        errors.append("ERR_CURRENCY_CODE_NOT_IN_SIX_SNAPSHOT")

    errors.extend(_check_amount(record.get("amount", ""), currency))
    return errors


def validate_csv(path: str | Path) -> ValidationSummary:
    """Validate one CSV without retaining records or exposing field values."""
    summary = ValidationSummary()
    seen_record_ids: set[str] = set()
    seen_e2e: set[str] = set()
    try:
        stream = Path(path).open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise InputError("ERR_INPUT_UNREADABLE") from exc

    with stream:
        reader = csv.reader(stream, strict=True)
        try:
            headers = next(reader)
        except StopIteration as exc:
            raise InputError("ERR_INPUT_EMPTY") from exc
        _check_headers(headers)
        try:
            first_row = next(reader)
        except StopIteration:
            mapping, _ = _resolve_columns(headers, None)
            summary.warnings.append("No HXL hashtag row was present; conventional allowlisted CSV headers were used.")
            return summary

        if _is_hxl_row(first_row):
            if len(first_row) != len(headers):
                raise InputError("ERR_HXL_ROW_WIDTH_INVALID")
            mapping, warnings = _resolve_columns(headers, first_row)
            summary.warnings.extend(warnings)
            data_rows = reader
            first_data_row_number = 3
        else:
            mapping, warnings = _resolve_columns(headers, None)
            summary.warnings.extend(warnings)
            summary.warnings.append("No HXL hashtag row was present; conventional allowlisted CSV headers were used.")
            data_rows = iter([first_row])
            first_data_row_number = 2
            # Chain the already-read row back onto the remaining CSV rows.
            from itertools import chain
            data_rows = chain(data_rows, reader)

        for row_number, row in enumerate(data_rows, start=first_data_row_number):
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) != len(headers):
                summary.add(row_number, ["ERR_ROW_WIDTH_INVALID"])
                continue
            record = {name: row[index] for name, index in mapping.items()}
            summary.add(row_number, _validate_record(record, seen_record_ids, seen_e2e))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", help="synthetic-only CSV input")
    args = parser.parse_args(argv)
    try:
        result = validate_csv(args.csv_file)
    except (InputError, csv.Error):
        # Generic error output prevents leaking sensitive column names or values.
        print(json.dumps({"error": "ERR_INPUT_REJECTED"}, sort_keys=True))
        return 2
    print(json.dumps(result.as_dict(), indent=2, sort_keys=True))
    return 0 if result.allowed == result.checked else 2


if __name__ == "__main__":
    raise SystemExit(main())
