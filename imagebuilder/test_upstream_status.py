import unittest
from upstreams.status import compare

class Channels(unittest.TestCase):
    def test_distinct_channels(self):
        for installed,target,expected in [
            ('0.48.026','v0.48.002','禁止降级'),('0.48.026','0.48.027','较新候选'),
            ('1.38.1-r4','1.38.1-r3','禁止降级'),('3.10.0-r1','3.8.1','禁止降级'),
            ('4.2.10-r1','v4.2.10','相同版本'),('26.298.29275~c84adb9','1.1.3','待核实')]:
            self.assertEqual(compare(installed,target),expected)

    def test_lucky(self):
        from upstreams.watch import lucky
        self.assertEqual(lucky(['v3.8.1','v3.10.0beta'])['selected'],'v3.10.0beta')
        self.assertEqual(lucky(['v3.11.0','v3.10.0beta'])['selected'],'v3.11.0')
        self.assertEqual(lucky(['v3.11.0','v3.11.0beta2','v3.11.0beta11'])['selected'],'v3.11.0beta11')
        self.assertEqual(lucky(['v3.10.1','nightly'])['selected'],'v3.10.1')
        self.assertRaises(ValueError,lucky,['broken'])
