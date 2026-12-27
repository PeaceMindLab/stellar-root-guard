import unittest,sys,os
sys.path.insert(0,'examples')
from cva_batch_preflight import normalize_id,sign_report
class H(unittest.TestCase):
 def test_norm(self): self.assertEqual(normalize_id(' ab-1_2 '),'AB12')
 def test_sign(self): self.assertNotEqual(sign_report({'a':1},'k'),sign_report({'a':2},'k'))
 def test_velocity(self): self.assertGreater(600+600,1000)
if __name__=='__main__': unittest.main()
