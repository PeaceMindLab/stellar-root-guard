"""Tests for examples/hxl_iso_adapter.py; all rows are synthetic fixtures."""
import csv
import tempfile
import unittest
from pathlib import Path

from examples.hxl_iso_adapter import (
    CURRENCY_MINOR_UNITS,
    InputError,
    _check_amount,
    validate_csv,
)

HEADERS = [
    "record_id", "beneficiary_id", "amount", "currency",
    "implementation_org", "end_to_end_id",
]
CANONICAL_TAGS = [
    "#meta+id", "#beneficiary+code", "#value+transfer", "#currency",
    "#org+impl", "",
]
ALIAS_TAGS = [
    "#meta+id", "#beneficiary+id", "#value+amount", "#currency",
    "#org+impl", "",
]


def synthetic_row(**overrides):
    row = {
        "record_id": "SYN-REC-001",
        "beneficiary_id": "SYN-BEN-001",
        "amount": "12.50",
        "currency": "CAD",
        "implementation_org": "SYN-ORG-001",
        "end_to_end_id": "SYN-E2E-001",
    }
    row.update(overrides)
    return [row[name] for name in HEADERS]


def write_csv(rows, tags=CANONICAL_TAGS, headers=HEADERS):
    temp = tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8", suffix=".csv", delete=False)
    with temp:
        writer = csv.writer(temp)
        writer.writerow(headers)
        if tags is not None:
            writer.writerow(tags)
        writer.writerows(rows)
    return Path(temp.name)


class HxlIsoAdapterTests(unittest.TestCase):
    def tearDown(self):
        for path in getattr(self, "_paths", []):
            path.unlink(missing_ok=True)

    def csv_path(self, *args, **kwargs):
        path = write_csv(*args, **kwargs)
        if not hasattr(self, "_paths"):
            self._paths = []
        self._paths.append(path)
        return path

    def test_canonical_hxl_row_is_stripped_and_canonical_tags_map(self):
        summary = validate_csv(self.csv_path([synthetic_row()]))
        self.assertEqual(summary.checked, 1)
        self.assertEqual(summary.allowed, 1)
        self.assertFalse(summary.findings)
        self.assertFalse(summary.warnings)

    def test_noncanonical_requested_aliases_are_accepted_with_warning(self):
        summary = validate_csv(self.csv_path([synthetic_row()], tags=ALIAS_TAGS))
        self.assertEqual(summary.allowed, 1)
        self.assertEqual(len(summary.warnings), 2)
        self.assertTrue(all("Noncanonical local HXL alias" in warning for warning in summary.warnings))

    def test_currency_membership_uses_pinned_six_numeric_minor_unit_list(self):
        self.assertEqual(len(CURRENCY_MINOR_UNITS), 165)
        self.assertEqual(CURRENCY_MINOR_UNITS["CAD"], 2)
        self.assertEqual(CURRENCY_MINOR_UNITS["JPY"], 0)
        self.assertEqual(CURRENCY_MINOR_UNITS["KWD"], 3)
        summary = validate_csv(self.csv_path([synthetic_row(currency="ZZZ")]))
        self.assertIn("ERR_CURRENCY_CODE_NOT_IN_SIX_SNAPSHOT", summary.findings[0]["reason_codes"])

    def test_iso_currency_minor_unit_precision(self):
        self.assertEqual(_check_amount("1.23", "CAD"), [])
        self.assertIn("ERR_CURRENCY_MINOR_UNIT_PRECISION_EXCEEDED", _check_amount("1.234", "CAD"))
        self.assertEqual(_check_amount("1", "JPY"), [])
        self.assertIn("ERR_CURRENCY_MINOR_UNIT_PRECISION_EXCEEDED", _check_amount("1.0", "JPY"))
        self.assertEqual(_check_amount("1.234", "KWD"), [])
        self.assertIn("ERR_CURRENCY_MINOR_UNIT_PRECISION_EXCEEDED", _check_amount("1.2345", "KWD"))

    def test_pain001_decimal_digit_limits_and_malformed_forms(self):
        self.assertIn("ERR_PAIN001_AMOUNT_DIGITS_EXCEEDED", _check_amount("1.123456", "USD"))
        self.assertIn("ERR_PAIN001_AMOUNT_DIGITS_EXCEEDED", _check_amount("1234567890123456789", "USD"))
        for invalid in ("1e2", "1,000.00", "+1.00", "-1.00", "01.00", "0", "0.00", "1."):
            with self.subTest(amount=invalid):
                self.assertTrue(_check_amount(invalid, "USD"))

    def test_end_to_end_id_duplicate_is_batch_local_block(self):
        summary = validate_csv(self.csv_path([
            synthetic_row(),
            synthetic_row(record_id="SYN-REC-002", beneficiary_id="SYN-BEN-002"),
        ]))
        self.assertEqual(summary.checked, 2)
        self.assertEqual(summary.allowed, 1)
        self.assertEqual(summary.findings[0]["reason_codes"], ["ERR_DUPLICATE_END_TO_END_ID"])

    def test_end_to_end_id_must_be_present_synthetic_and_at_most_35_chars(self):
        too_long = "SYN-" + ("A" * 32)
        summary = validate_csv(self.csv_path([
            synthetic_row(end_to_end_id=""),
            synthetic_row(record_id="SYN-REC-002", beneficiary_id="SYN-BEN-002", end_to_end_id=too_long),
            synthetic_row(record_id="SYN-REC-003", beneficiary_id="SYN-BEN-003", end_to_end_id="NOT-SYNTHETIC"),
        ]))
        self.assertEqual(summary.allowed, 0)
        all_codes = {code for finding in summary.findings for code in finding["reason_codes"]}
        self.assertIn("ERR_REQUIRED_VALUE_INVALID", all_codes)
        self.assertIn("ERR_END_TO_END_ID_INVALID", all_codes)
        self.assertIn("ERR_SYNTHETIC_ID_REQUIRED", all_codes)

    def test_record_id_duplicate_is_rejected(self):
        summary = validate_csv(self.csv_path([
            synthetic_row(),
            synthetic_row(beneficiary_id="SYN-BEN-002", end_to_end_id="SYN-E2E-002"),
        ]))
        self.assertIn("ERR_DUPLICATE_RECORD_ID", summary.findings[0]["reason_codes"])

    def test_pii_column_is_rejected_before_any_record_is_processed(self):
        headers = HEADERS + ["full_name"]
        tags = CANONICAL_TAGS + [""]
        row = synthetic_row() + ["SYNTHETIC PERSON"]
        with self.assertRaisesRegex(InputError, "ERR_PII_COLUMN_REJECTED"):
            validate_csv(self.csv_path([row], tags=tags, headers=headers))

    def test_non_allowlisted_column_is_rejected(self):
        headers = HEADERS + ["extra_notes"]
        tags = CANONICAL_TAGS + [""]
        row = synthetic_row() + ["synthetic"]
        with self.assertRaisesRegex(InputError, "ERR_COLUMN_NOT_ALLOWLISTED"):
            validate_csv(self.csv_path([row], tags=tags, headers=headers))

    def test_csv_without_hxl_row_uses_allowlisted_headers(self):
        summary = validate_csv(self.csv_path([synthetic_row()], tags=None))
        self.assertEqual(summary.allowed, 1)
        self.assertTrue(summary.warnings)

    def test_summary_never_contains_cell_values(self):
        marker = "SYN-SECRET-MARKER"
        summary = validate_csv(self.csv_path([synthetic_row(end_to_end_id=marker, amount="not-an-amount")]))
        serialized = str(summary.as_dict())
        self.assertNotIn(marker, serialized)
        self.assertNotIn("not-an-amount", serialized)


if __name__ == "__main__":
    unittest.main()
