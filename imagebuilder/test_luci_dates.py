import unittest
from luci_dates import format_change


class TranslationTests(unittest.TestCase):
    def test_formats(self):
        name = 'luci-i18n-lucky-zh-cn'
        old = '26.046.33260~c173056'
        self.assertTrue(format_change(name, old, '0.261104.04254'))
        self.assertTrue(format_change('luci-i18n-openlist-zh-cn','26.204.48225~a35ea91','0.261119.12481'))
        for value in ['0.260214.33260','0.260215.33259','0.261332.00000','0.261104.86400','0.261104.04254-r2']:
            self.assertFalse(format_change(name, old, value))
        self.assertFalse(format_change('lucky', old, '0.261104.04254'))
