import unittest
from guard import evaluate, RefusalMemory, root_hash, verify_verdict, verify_stellar_x402_intent, TESTNET_USDC_CONTRACT
try:
    import stellar_sdk; HAS_SDK=True
except Exception: HAS_SDK=False

GOOD = "G" + "B" * 55
BAD = "G" + "A" * 55
REFUSALS = [{"destination": BAD, "why": "phishing recovery lure"}]


def intent(**kw):
    base = {"destination": GOOD, "amount": "10", "asset": "XLM", "network": "testnet"}
    base.update(kw)
    return base


class TestGuard(unittest.TestCase):
    def test_allow_unsigned_testnet(self):
        v = evaluate(intent(), REFUSALS)
        self.assertEqual(v["verdict"], "ALLOW_UNSIGNED")
        self.assertEqual(v["reasons"], [])
        self.assertEqual(v["root_hash"], root_hash(intent()))

    def test_remembered_refusal_blocks(self):
        v = evaluate(intent(destination=BAD), REFUSALS)
        self.assertEqual(v["verdict"], "BLOCK")
        self.assertTrue(any("remembered refusal" in r for r in v["reasons"]))

    def test_over_cap_and_mainnet_block(self):
        v = evaluate(intent(amount="5000", network="public"), REFUSALS)
        self.assertEqual(v["verdict"], "BLOCK")
        self.assertTrue(any("exceeds cap" in r for r in v["reasons"]))
        self.assertTrue(any("not allowed" in r for r in v["reasons"]))

    def test_invalid_destination(self):
        self.assertEqual(evaluate(intent(destination="not-an-address"), [])["verdict"], "BLOCK")

    def test_zero_and_negative_amount(self):
        self.assertEqual(evaluate(intent(amount="0"), [])["verdict"], "BLOCK")
        self.assertEqual(evaluate(intent(amount="-5"), [])["verdict"], "BLOCK")

    def test_non_numeric_amount(self):
        self.assertEqual(evaluate(intent(amount="ten"), [])["verdict"], "BLOCK")

    def test_too_many_decimals(self):
        self.assertEqual(evaluate(intent(amount="0.00000001"), [])["verdict"], "BLOCK")
        self.assertEqual(evaluate(intent(amount="0.0000001"), [])["verdict"], "ALLOW_UNSIGNED")

    def test_issued_asset_blocked_without_issuer_decode(self):
        self.assertEqual(evaluate(intent(asset="USDC"), [])["verdict"], "BLOCK")

    def test_memo_too_long(self):
        self.assertEqual(evaluate(intent(memo="x" * 29), [])["verdict"], "BLOCK")
        self.assertEqual(evaluate(intent(memo="x" * 28), [])["verdict"], "ALLOW_UNSIGNED")

    def test_secret_shape_rejected(self):
        v = evaluate(intent(memo="S" + "A" * 55), [])
        self.assertEqual(v["verdict"], "BLOCK")
        self.assertIsNone(v["root_hash"])

    def test_hash_binds_exact_payload(self):
        self.assertNotEqual(root_hash(intent()), root_hash(intent(amount="11")))

    def test_refusal_memory_chain(self):
        m = RefusalMemory()
        m.remember_refusal(BAD, "phishing recovery lure")
        m.remember_refusal("G" + "C" * 55, "drainer, confirmed")
        self.assertTrue(m.verify_chain())
        m.entries[0]["why"] = "tampered"
        self.assertFalse(m.verify_chain())

    def test_refusal_memory_rejects_secret_and_bad_address(self):
        m = RefusalMemory()
        with self.assertRaises(ValueError):
            m.remember_refusal("nope", "why")
        with self.assertRaises(ValueError):
            m.remember_refusal(BAD, "seed S" + "A" * 55)

    def test_reason_codes_and_canonical(self):
        v=evaluate(intent(amount="10.5000000"),[])
        self.assertEqual(v["decision"],"allow")
        self.assertEqual(v["canonical"]["amount"],"10.5")
        self.assertEqual(v["canonical"]["amount_stroops"],105000000)
        self.assertEqual(v["reason_codes"],[])
    def test_unknown_field_fails_closed(self):
        v=evaluate(intent(extra="x"),[])
        self.assertIn("UNKNOWN_FIELD",v["reason_codes"])
    def test_payload_mutation_invalidates_verdict(self):
        v=evaluate(intent(),[])
        self.assertTrue(verify_verdict(intent(),v))
        self.assertFalse(verify_verdict(intent(amount="11"),v))
    def test_refusal_provenance_retained(self):
        m=RefusalMemory(); m.remember_refusal(BAD,"lure",scope="destination",provenance="synthetic")
        v=evaluate(intent(destination=BAD),m.as_refusals())
        self.assertEqual(v["refusal_outcomes"][0]["provenance"],"synthetic")
        self.assertIn("REMEMBERED_REFUSAL",v["reason_codes"])

    def test_x402_allow_and_mutation_block(self):
        ch={"accepts":[{"scheme":"exact","network":"stellar:testnet","asset":TESTNET_USDC_CONTRACT,"amount":"100000","payTo":"GAOWMQHRUB66LBQBHOOCLI5NYQ7NIKGMZFWWY5Q2NSKC2G4G7C6HXAHN"}]}
        self.assertEqual(verify_stellar_x402_intent(ch)["decision"],"allow")
        bad=dict(ch); bad["accepts"]=[dict(ch["accepts"][0],network="stellar:pubnet")]
        self.assertIn("NETWORK_NOT_ALLOWED",verify_stellar_x402_intent(bad)["reason_codes"])
    @unittest.skipUnless(HAS_SDK,"stellar-sdk optional")
    def test_xdr_matches_and_mutation_fails_closed(self):
        ch={"accepts":[{"scheme":"exact","network":"stellar:testnet","asset":TESTNET_USDC_CONTRACT,"amount":"100000","payTo":"GAOWMQHRUB66LBQBHOOCLI5NYQ7NIKGMZFWWY5Q2NSKC2G4G7C6HXAHN"}]}
        self.assertEqual(verify_stellar_x402_intent(ch,"AAAAAQAAAAAAAAAAQYfDfyIN5X73EW2hO9u+B3g0S2Z5ScjYwOgJ6+Ccj3UAAAAAAAAAAQAPQj8AAAABAAAAAAAAAAFQRc1ewHKado/VrQJQWFLfTwKNzoMOWsUiCbpISDsvAQAAAAh0cmFuc2ZlcgAAAAMAAAASAAAAAAAAAABBh8N/Ig3lfvcRbaE7274HeDRLZnlJyNjA6Anr4JyPdQAAABIAAAAAAAAAAB1mQPGgfeWGATucJaOtxD7UKMzJbWx2GmyULRuG+Lx7AAAACgAAAAAAAAAAAAAAAAABhqAAAAAA")["decision"],"allow")
        mut=dict(ch); mut["accepts"]=[dict(ch["accepts"][0],amount="999999")]
        v=verify_stellar_x402_intent(mut,"AAAAAQAAAAAAAAAAQYfDfyIN5X73EW2hO9u+B3g0S2Z5ScjYwOgJ6+Ccj3UAAAAAAAAAAQAPQj8AAAABAAAAAAAAAAFQRc1ewHKado/VrQJQWFLfTwKNzoMOWsUiCbpISDsvAQAAAAh0cmFuc2ZlcgAAAAMAAAASAAAAAAAAAABBh8N/Ig3lfvcRbaE7274HeDRLZnlJyNjA6Anr4JyPdQAAABIAAAAAAAAAAB1mQPGgfeWGATucJaOtxD7UKMzJbWx2GmyULRuG+Lx7AAAACgAAAAAAAAAAAAAAAAABhqAAAAAA",cap_usdc="10")
        self.assertEqual(v["exit_code"],2); self.assertIn("XDR_AMOUNT_MUTATED",v["reason_codes"])

if __name__ == "__main__":
    unittest.main()

class TestToolGate(unittest.TestCase):
    def test_tool_gate(self):
        from tool_gate import gate, execute_if_allowed
        ran=[]
        ok={"tool":"stellar_payment","intent":{"destination":"G"+"B"*55,"amount":"1","asset":"XLM","network":"testnet"}}
        self.assertTrue(execute_if_allowed(ok, lambda i: ran.append(i) or "simulated")["executed"])
        bad=dict(ok); bad["intent"]=dict(ok["intent"],network="public")
        self.assertFalse(execute_if_allowed(bad, lambda i: ran.append(i))["executed"])
        over=dict(ok); over["intent"]=dict(ok["intent"],amount="9999")
        self.assertIn("AMOUNT_OVER_CAP",gate(over)["reason_codes"])
        self.assertEqual(gate({"tool":"unknown"})["reason_codes"],["UNKNOWN_ACTION"])
        refusal=[{"destination":"G"+"B"*55,"why":"refused before","evidence_tier":"confirmed","scope":"destination","provenance":"test"}]
        self.assertIn("REMEMBERED_REFUSAL",gate(ok,refusal)["reason_codes"])
        self.assertEqual(len(ran),1)

class TestCVAPolicy(unittest.TestCase):
    def setUp(self):
        import json, os
        path=os.path.join(os.path.dirname(__file__),"examples","ngo_cva_disbursement.json")
        with open(path,encoding="utf-8") as f: self.example=json.load(f)

    def test_authorized_vendor_purchase_order_allows(self):
        from guard import evaluate_cva
        v=evaluate_cva(self.example)
        self.assertEqual(v["decision"],"allow")
        self.assertEqual(v["exit_code"],0)
        self.assertEqual(v["reason_codes"],[])

    def test_over_cap_unapproved_vendor_blocks_with_refusal_record(self):
        from guard import evaluate_cva
        p=__import__("copy").deepcopy(self.example)
        p["payload"]["amount"]="900.00"
        p["payload"]["vendor_id"]="VENDOR-UNAPPROVED-999"
        v=evaluate_cva(p)
        self.assertEqual(v["decision"],"block")
        self.assertEqual(v["exit_code"],2)
        self.assertEqual(v["reason_codes"],["AMOUNT_OVER_CAP","VENDOR_NOT_ALLOWLISTED"])
        self.assertEqual(v["refusal_memory_entry"]["reason_codes"],v["reason_codes"])
        self.assertEqual(len(v["refusal_memory_entry"]["hash"]),64)
        self.assertEqual(v["persistence"],"emitted record only; not written to durable storage")

    def test_unknown_cva_field_fails_closed(self):
        from guard import evaluate_cva
        p=__import__("copy").deepcopy(self.example)
        p["payload"]["unreviewed_override"]=True
        v=evaluate_cva(p)
        self.assertEqual(v["decision"],"block")
        self.assertIn("UNKNOWN_FIELD",v["reason_codes"])

    def test_unapproved_recipient_blocks(self):
        from guard import evaluate_cva
        p=__import__("copy").deepcopy(self.example)
        p["payload"]["recipient_id"]="RECIPIENT-NOT-APPROVED"
        v=evaluate_cva(p)
        self.assertIn("RECIPIENT_NOT_ALLOWLISTED",v["reason_codes"])

    def test_malformed_allowlist_fails_closed_without_crashing(self):
        from guard import evaluate_cva
        p=__import__("copy").deepcopy(self.example)
        p["policy"]["approved_vendor_ids"]="not-a-list"
        v=evaluate_cva(p)
        self.assertEqual(v["decision"],"block")
        self.assertIn("INVALID_POLICY",v["reason_codes"])
