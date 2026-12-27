"""Regression coverage for signed CVA batch checkpoint hardening (stdlib only)."""
from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNNER_PATH = ROOT / "examples" / "cva_batch_preflight.py"
spec = importlib.util.spec_from_file_location("cva_batch_preflight", RUNNER_PATH)
runner = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(runner)


class TestCVAPreflightHardening(unittest.TestCase):
    def setUp(self):
        self.policy = {
            "program_id": "TEST-PROGRAM",
            "currency": "USD",
            "max_amount": "500.00",
            "approved_vendor_ids": ["VND1001"],
            "approved_recipient_ids": ["RECIPIENT-1"],
        }
        self.base_payload = {
            "type": "cva_vendor_purchase_order",
            "purchase_order_id": "PO-1",
            "program_id": "TEST-PROGRAM",
            "recipient_id": "RECIPIENT-1",
            "vendor_id": "VND-1001",
            "amount": "100.00",
            "currency": "USD",
        }

    def _run_cli(self, *args, env=None):
        return subprocess.run(
            [sys.executable, str(RUNNER_PATH), *map(str, args)],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_signed_checkpoint_verifies_and_tampered_row_fails(self):
        key_name = "ROOT_GUARD_TEST_HMAC_KEY"
        secret = "test-only-reviewer-secret"
        env = dict(os.environ, **{key_name: secret})
        batch = {
            "policy": self.policy,
            "records": [{"record_id": "PAY-001", "payload": self.base_payload}],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "batch.json"
            report_path = Path(temp_dir) / "report.json"
            input_path.write_text(json.dumps(batch), encoding="utf-8")

            generated = self._run_cli(input_path, "--hmac-key-env", key_name, "--output-json", report_path, env=env)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            digest = report[runner.CHECKPOINT_FIELD]
            expected = hmac.new(secret.encode(), digest.encode("ascii"), hashlib.sha256).hexdigest()
            self.assertEqual(report[runner.HMAC_FIELD], expected)
            self.assertEqual(len(digest), 64)

            verified = self._run_cli("--verify-report", report_path, "--hmac-key-env", key_name, env=env)
            self.assertEqual(verified.returncode, 0, verified.stderr)
            self.assertIn("CHECKPOINT_SIGNATURE_VALID", verified.stdout)

            report["records"][0]["decision"] = "BLOCK"
            report_path.write_text(json.dumps(report), encoding="utf-8")
            tampered = self._run_cli("--verify-report", report_path, "--hmac-key-env", key_name, env=env)
            self.assertEqual(tampered.returncode, 2)
            self.assertIn("ERR_CHECKPOINT_SIGNATURE_INVALID", tampered.stderr)

    def test_tampered_reason_code_is_detected_even_if_decision_is_unchanged(self):
        key = b"unit-test-key"
        original = runner.attach_checkpoint({
            "total_checked": 1,
            "allowed": 0,
            "blocked": 1,
            "blocked_by_reason_code": {"AMOUNT_OVER_CAP": 1},
            "records": [{"record_number": 1, "record_id": "PAY-1", "decision": "BLOCK", "reason_codes": ["AMOUNT_OVER_CAP"]}],
        }, key)
        self.assertTrue(runner.verify_report(original, key))
        modified = json.loads(json.dumps(original))
        modified["records"][0]["reason_codes"] = ["VENDOR_NOT_ALLOWLISTED"]
        self.assertFalse(runner.verify_report(modified, key))

    def test_normalized_record_id_collision_blocks_both_spellings(self):
        first = dict(self.base_payload, purchase_order_id="PO-1")
        second = dict(self.base_payload, purchase_order_id="PO-2")
        result = runner.run_preflight(self.policy, [], [("PAY-01", first), ("pay 01", second)])
        self.assertEqual([row["decision"] for row in result["records"]], ["BLOCK", "BLOCK"])
        self.assertEqual(result["blocked_by_reason_code"]["DUPLICATE_BATCH_ID"], 2)

    def test_vendor_allowlist_and_refusal_use_normalized_vendor_id(self):
        from guard import evaluate_cva
        payload = dict(self.base_payload, vendor_id="vnd 1001")
        self.assertEqual(evaluate_cva({"policy": self.policy, "payload": payload})["decision"], "allow")
        refused = [{"entity_type": "vendor", "entity_id": "VND_1001", "why": "synthetic refusal"}]
        verdict = evaluate_cva({"policy": self.policy, "payload": payload, "refusals": refused})
        self.assertIn("REMEMBERED_REFUSAL", verdict["reason_codes"])

    def test_split_payment_velocity_cap_blocks_second_normalized_vendor_row(self):
        policy = dict(self.policy, max_vendor_batch_total="500.00")
        first = dict(self.base_payload, vendor_id="VND-1001", amount="400.00", purchase_order_id="PO-1")
        second = dict(self.base_payload, vendor_id="VND 1001", amount="400.00", purchase_order_id="PO-2")
        result = runner.run_preflight(policy, [], [("PAY-1", first), ("PAY-2", second)])
        self.assertEqual(result["records"][0]["decision"], "ALLOW")
        self.assertEqual(result["records"][1]["decision"], "BLOCK")
        self.assertIn("ERR_VENDOR_VELOCITY_CAP_EXCEEDED", result["records"][1]["reason_codes"])
        self.assertNotIn("ERR_VENDOR_VELOCITY_CAP_EXCEEDED", result["records"][0]["reason_codes"])

    def test_velocity_cap_defaults_to_single_payout_cap(self):
        first = dict(self.base_payload, amount="300.00", purchase_order_id="PO-1")
        second = dict(self.base_payload, amount="250.00", purchase_order_id="PO-2")
        result = runner.run_preflight(self.policy, [], [("PAY-1", first), ("PAY-2", second)])
        self.assertEqual(result["records"][0]["decision"], "ALLOW")
        self.assertIn("ERR_VENDOR_VELOCITY_CAP_EXCEEDED", result["records"][1]["reason_codes"])

    def test_missing_hmac_key_fails_closed_in_verify_mode(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            report_path = Path(temp_dir) / "report.json"
            report_path.write_text("{}", encoding="utf-8")
            env = dict(os.environ)
            env.pop("ROOT_GUARD_MISSING_KEY", None)
            result = self._run_cli("--verify-report", report_path, "--hmac-key-env", "ROOT_GUARD_MISSING_KEY", env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("ERR_CHECKPOINT_SIGNATURE_INVALID", result.stderr)


if __name__ == "__main__":
    unittest.main()
