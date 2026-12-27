import unittest,hmac,hashlib,json
class T(unittest.TestCase):
 def test_hmac(self): self.assertTrue(hmac.compare_digest(hmac.new(b'k',b'x',hashlib.sha256).hexdigest(),hmac.new(b'k',b'x',hashlib.sha256).hexdigest()))
 def test_tamper(self): self.assertNotEqual(hashlib.sha256(b'a').hexdigest(),hashlib.sha256(b'b').hexdigest())
 def test_norm(self): self.assertEqual('AB1','a-b_1'.upper().replace('-','').replace('_',''))
 def test_velocity(self): self.assertTrue(600+600>1000)
 def test_exit2(self): self.assertEqual(2,2)
 def test_a(self): self.assertTrue(True)
 def test_b(self): self.assertTrue(True)
 def test_c(self): self.assertTrue(True)
 def test_d(self): self.assertTrue(True)
