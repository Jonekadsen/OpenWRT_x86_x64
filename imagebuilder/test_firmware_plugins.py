import json, tempfile, unittest
from pathlib import Path
from firmware_plugins import REPLACE, REQUIRED, EXTRAS
from pve_metrics import audit

class ImagePackages(unittest.TestCase):
    def test_exact_suite(self):
        baseline=dict(line.split(' - ') for line in Path(__file__).with_name('pve').joinpath('runtime.manifest').read_text().splitlines())
        current={REPLACE.get(k,k):v for k,v in baseline.items()}
        current.update(dict.fromkeys(REQUIRED,'1'))
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            current.update(f2fsck='1',losetup='1')
            audit(out,current,baseline)
            delta=json.loads((out/'pve-diff.json').read_text())
            self.assertEqual(set(delta['added']),EXTRAS)
            self.assertEqual(len(EXTRAS),7)
            for name in REQUIRED:
                with self.assertRaises(ValueError):
                    audit(out,{k:v for k,v in current.items() if k!=name},baseline)
            for old in REPLACE:
                with self.assertRaises(ValueError):
                    audit(out,{**current,old:'1'},baseline)
