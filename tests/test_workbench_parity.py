"""Browser CVA workbench parity and input-boundary tests (Python stdlib + Node runtime)."""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE_PATH = ROOT / "docs" / "workbench" / "engine.js"
FIXTURE_PATH = ROOT / "docs" / "workbench" / "fixtures.json"
RUNNER_PATH = ROOT / "examples" / "cva_batch_preflight.py"
NODE = shutil.which("node")

spec = importlib.util.spec_from_file_location("cva_batch_preflight_for_workbench", RUNNER_PATH)
runner = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(runner)

NODE_EVAL = (
    "let s='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>s+=x);"
    "process.stdin.on('end',()=>{const E=require(process.argv[1]);"
    "const v=JSON.parse(s);process.stdout.write(JSON.stringify(v.map(x=>{try{return E.evaluate(x)}catch(e){return {error:e.message}}})));});"
)


def base_input(**overrides):
    data = {
        "vendorId": "VND-1001",
        "recipientId": "SYN-RECIPIENT-01",
        "currentRecordId": "SYN-PAY-003",
        "previousRecordId": "SYN-PAY-002",
        "previousVendorId": "VND-1001",
        "previousRecipientId": "SYN-RECIPIENT-02",
        "previousAmount": "0.00",
        "currentAmount": "450.00",
        "maxSingle": "500.00",
        "maxCumulative": "750.00",
        "priorRefusal": False,
    }
    data.update(overrides)
    return data


def python_preflight(case, policy_recipients=None):
    policy = {
        "program_id": "SYN-PROGRAM-01",
        "currency": "CAD",
        "max_amount": case["maxSingle"],
        "max_vendor_batch_total": case["maxCumulative"],
        "approved_vendor_ids": ["VND1001"],
        "approved_recipient_ids": policy_recipients or ["SYN-RECIPIENT-01", "SYN-RECIPIENT-02"],
    }
    refusals = ([{"entity_type": "vendor", "entity_id": case["vendorId"], "why": "synthetic test refusal"}]
                if case.get("priorRefusal") else [])

    def payload(record_id, vendor_id, recipient_id, amount):
        return {
            "type": "cva_vendor_purchase_order",
            "purchase_order_id": "SYN-PO-" + runner.normalize_entity_id(record_id),
            "program_id": "SYN-PROGRAM-01",
            "recipient_id": recipient_id,
            "vendor_id": vendor_id,
            "amount": amount,
            "currency": "CAD",
            "purpose_code": "synthetic_example",
        }

    pairs = []
    if Decimal(case["previousAmount"]) > 0:
        pairs.append((case["previousRecordId"], payload(
            case["previousRecordId"], case["previousVendorId"], case["previousRecipientId"], case["previousAmount"]
        )))
    pairs.append((case["currentRecordId"], payload(
        case["currentRecordId"], case["vendorId"], case["recipientId"], case["currentAmount"]
    )))
    return runner.run_preflight(policy, refusals, pairs)


@unittest.skipUnless(NODE, "Node.js is needed only to execute the zero-dependency browser JavaScript in this parity harness")
class TestWorkbenchParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def js_evaluate(self, cases):
        completed = subprocess.run(
            [NODE, "-e", NODE_EVAL, str(ENGINE_PATH)],
            input=json.dumps(cases), text=True, capture_output=True, check=False, cwd=ROOT,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def assert_core_parity(self, case):
        browser = self.js_evaluate([case])[0]
        core = python_preflight(case)
        self.assertEqual(browser["totals"]["total_checked"], core["total_checked"])
        self.assertEqual(browser["totals"]["allowed"], core["allowed"])
        self.assertEqual(browser["totals"]["blocked"], core["blocked"])
        self.assertEqual(browser["decision"], core["records"][-1]["decision"])
        self.assertEqual(browser["reason_codes"], core["records"][-1]["reason_codes"])
        self.assertEqual(
            [row["decision"] for row in browser["rows"]],
            [row["decision"] for row in core["records"]],
        )
        self.assertEqual(
            [row["reason_codes"] for row in browser["rows"]],
            [row["reason_codes"] for row in core["records"]],
        )
        self.assertEqual(
            browser["normalized_record_ids"],
            [runner.normalize_entity_id(row["record_id"]) for row in core["records"]],
        )
        self.assertEqual(browser["normalized_vendor_id"], runner.normalize_entity_id(case["vendorId"]))
        return browser, core

    def test_shared_fixtures_match_actual_core_decisions_and_reason_codes(self):
        self.assertEqual(len(self.fixtures["cases"]), 3)
        for fixture in self.fixtures["cases"]:
            with self.subTest(fixture=fixture["name"]):
                browser, _ = self.assert_core_parity(fixture["input"])
                self.assertEqual(browser["decision"], fixture["expected_current_decision"])
                self.assertEqual(browser["reason_codes"], fixture["expected_current_codes"])

    def test_record_id_normalization_collision_blocks_both_rows(self):
        case = base_input(previousAmount="50.00", previousRecordId="VND-1001", currentRecordId="vnd 1001", currentAmount="200.00")
        browser, _ = self.assert_core_parity(case)
        self.assertEqual(browser["normalized_record_ids"], ["VND1001", "VND1001"])
        self.assertEqual([row["reason_codes"] for row in browser["rows"]], [["DUPLICATE_BATCH_ID"], ["DUPLICATE_BATCH_ID"]])

    def test_individual_cap_below_equal_and_above_boundary(self):
        for amount, expected, code in (("499.99", "ALLOW", None), ("500.00", "ALLOW", None), ("500.01", "BLOCK", "AMOUNT_OVER_CAP")):
            with self.subTest(amount=amount):
                browser, _ = self.assert_core_parity(base_input(currentAmount=amount))
                self.assertEqual(browser["decision"], expected)
                self.assertEqual(browser["reason_codes"], [code] if code else [])

    def test_vendor_cumulative_cap_equal_and_one_cent_over_across_distinct_recipients(self):
        equal = base_input(previousAmount="350.00", currentAmount="400.00", maxCumulative="750.00", previousRecipientId="SYN-RECIPIENT-02", recipientId="SYN-RECIPIENT-01")
        over = dict(equal, previousAmount="350.01")
        browser_equal, _ = self.assert_core_parity(equal)
        browser_over, _ = self.assert_core_parity(over)
        self.assertEqual(browser_equal["decision"], "ALLOW")
        self.assertEqual(browser_equal["exposure_minor_units"]["accepted_prior"], 35000)
        self.assertEqual(browser_over["decision"], "BLOCK")
        self.assertEqual(browser_over["reason_codes"], ["ERR_VENDOR_VELOCITY_CAP_EXCEEDED"])
        self.assertEqual(browser_over["exposure_minor_units"]["total_proposed"], 75001)

    def test_multiple_simultaneous_findings_match_core_order(self):
        case = base_input(vendorId="VND-9999", recipientId="SYN-RECIPIENT-99", currentAmount="600.00", priorRefusal=True)
        browser, _ = self.assert_core_parity(case)
        self.assertEqual(browser["reason_codes"], [
            "AMOUNT_OVER_CAP", "VENDOR_NOT_ALLOWLISTED", "RECIPIENT_NOT_ALLOWLISTED", "REMEMBERED_REFUSAL"
        ])

    def test_refused_vendor_fails_closed_for_current_row(self):
        browser, _ = self.assert_core_parity(base_input(priorRefusal=True))
        self.assertEqual(browser["reason_codes"], ["REMEMBERED_REFUSAL"])

    def test_current_and_prior_row_share_vendor_total_but_not_recipient_total(self):
        case = base_input(previousAmount="400.00", currentAmount="400.00", maxCumulative="750.00", previousRecipientId="SYN-RECIPIENT-02")
        browser, _ = self.assert_core_parity(case)
        self.assertEqual(browser["rows"][0]["decision"], "ALLOW")
        self.assertEqual(browser["rows"][1]["decision"], "BLOCK")
        self.assertIn("ERR_VENDOR_VELOCITY_CAP_EXCEEDED", browser["rows"][1]["reason_codes"])
        self.assertEqual(browser["semantics"]["cumulative_grouping"], "normalized vendor ID, not recipient ID")

    def test_amount_precision_zero_negative_malformed_and_oversized_are_rejected(self):
        invalid = ["1.001", "0.00", "-1.00", "1e2", "1000000.01", "NaN", ""]
        for amount in invalid:
            with self.subTest(amount=amount):
                self.assertIn("error", self.js_evaluate([base_input(currentAmount=amount)])[0])

    def test_unsafe_identifiers_and_invalid_thresholds_are_rejected(self):
        invalid = [
            base_input(vendorId="VND/1001"),
            base_input(currentRecordId="  "),
            base_input(recipientId="RECIPIENT\n01"),
            base_input(maxSingle="0.00"),
            base_input(maxCumulative="1.001"),
        ]
        for case in invalid:
            with self.subTest(case=case):
                self.assertIn("error", self.js_evaluate([case])[0])

    def test_output_roundtrips_as_explicit_json_and_discloses_limits(self):
        result = self.js_evaluate([self.fixtures["cases"][0]["input"]])[0]
        decoded = json.loads(json.dumps(result))
        self.assertEqual(decoded["verdict"], "ALLOW_UNSIGNED")
        self.assertEqual(decoded["currency"], "CAD")
        self.assertEqual(decoded["rows"][0]["amount_minor_units"], 45000)
        self.assertIn("no transaction history is retrieved", decoded["semantics"]["cumulative_window"])
        self.assertIn("does not stop a bank", decoded["disclaimer"])


if __name__ == "__main__":
    unittest.main()
