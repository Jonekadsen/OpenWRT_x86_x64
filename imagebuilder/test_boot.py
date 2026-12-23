import subprocess
import unittest

from build import HERE


class BootProbe(unittest.TestCase):
    def test_arbitrary_guid_and_ambiguous_disk(self):
        for devices, success in [('/dev/vda2', True),('/dev/nvme0n1p2', False),
                                 ('/dev/vda2\n/dev/vdb2', False),('', False)]:
            cmd = """ . ./boot-probe.sh
            blkid() { printf '%s\\n' "$devices"; }
            devices=$1
            gpt_match 23fbfa8c-efea-4dfe-93e2-1f11b0c28071 /dev/vda2"""
            run = subprocess.run(['sh','-c',cmd,'mock',devices],cwd=HERE)
            self.assertEqual(run.returncode == 0,success)

    def test_interleaved_kernel_log(self):
        import importlib
        import re
        pattern = importlib.import_module('qemu-smoke').STATUS
        self.assertEqual(re.findall(pattern,
            'printf "__QEMU_%s__"\r\n__QEMU_0__[   11.575091] br-lan: port 1(eth0)\r\n'
            '__QEMU_17__\r\n'), ['0','17'])
