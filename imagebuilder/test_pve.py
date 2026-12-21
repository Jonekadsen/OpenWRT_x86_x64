import json
import os
import struct
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import zlib

import propose
from build import HERE, POLICY
from pve_metrics import audit, complete_gpt, layout


class PVETests(unittest.TestCase):
    def test_policy(self):
        packages = dict(row.split(' - ') for row in (HERE/'pve/runtime.manifest').read_text().splitlines())
        removed = set((HERE/'pve/removed').read_text().split())
        world = set((HERE/'pve/world').read_text().split())
        self.assertEqual(world - packages.keys(), {'nftables','luci-app-argon-config'})
        self.assertFalse(packages.keys() & (removed | set(POLICY['excluded'])))
        self.assertTrue(set(POLICY['required']) <= packages.keys())
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            audit(out, packages, packages)
            for key in ('kmod-igb','coremark','luci-app-ramfree','qemu-ga','luci-i18n-autoreboot-zh-cn'):
                altered = packages.copy()
                del altered[key]
                with self.assertRaises(ValueError):
                    audit(out, altered, packages)
            for key in ('wireguard-tools','kmod-mlx4-core','haproxy','lib-new-dependency','luci-app-advanced-reboot','luci-i18n-advanced-reboot-zh-cn'):
                with self.assertRaises(ValueError):
                    audit(out, {**packages,key:'1'}, packages)
                self.assertEqual(json.loads((out/'pve-diff.json').read_text())['added'], [key])

    def test_missing_backup_and_damaged_table(self):
        data = bytearray(200*512)
        data[510:512] = b'\x55\xaa'
        data[450] = 238
        struct.pack_into('<II', data,454,1,169)
        struct.pack_into('<QQ',data,1184,64,136)
        data[64*512:64*512+4] = b'hsqs'
        struct.pack_into('<Q', data,64*512+40,500)
        struct.pack_into('<8sIIIIQQQQ16sQIII',data,512,b'EFI PART',65536,92,0,0,1,169,34,136,bytes(16),
                         2,128,128,zlib.crc32(data[1024:34*512]))
        struct.pack_into('<I',data,528,zlib.crc32(data[512:604]))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'image'
            data[-1] = 1
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                complete_gpt(path)
            data[-1] = 0
            path.write_bytes(data)
            self.assertEqual(complete_gpt(path)['backup_lba'],199)
            built = path.read_bytes()
            self.assertEqual(built[1024:137*512],data[1024:137*512])
            complete_gpt(path)
            self.assertEqual(built,path.read_bytes())
            path.write_bytes(built[:1024]+b'X'+built[1025:])
            with self.assertRaises(ValueError):
                layout(path)

    def test_size_review(self):
        from volume import compare_volume, KEYS
        base = dict.fromkeys(KEYS,100)
        base['sizes'] = {'one':10}
        packages = {'one':dict(size=12),'two':dict(size=30)}
        report = compare_volume(dict(base,apk_bytes=111),packages,base)
        self.assertEqual(report['review'], ['apk_bytes'])
        self.assertEqual(report['growth_bytes'], {'two':30,'one':2})
        self.assertFalse(compare_volume(base,packages,base)['review'])

    def test_propose(self):
        seen = []
        commit = '1'*40
        def request(*args):
            if 'POST' in args:
                seen.append(args[-3])
                return b'{"html_url":"new"}'
            if '/pulls?' in args[1]:
                return b'[{"html_url":"existing"}]' if len(seen) == 2 else b'[]'
            if 'matching-refs' in args[1]:
                if not seen:
                    return b'[]'
                return json.dumps([dict(ref='refs/heads/'+args[1].split('/heads/')[1],object=dict(sha=commit))])
            return b'{"tree":{"sha":"tree"}}'
        with patch.dict(os.environ,GITHUB_REF='refs/heads/main',GITHUB_RUN_ID='1'), \
                patch.object(propose,'gh',request), patch.object(propose.subprocess,'check_output') as git:
            git.return_value = ''
            self.assertIn('跳过',propose.propose('owner/project',commit))
            git.return_value = 'imagebuilder/build.py'
            with self.assertRaises(ValueError):
                propose.propose('owner/project',commit)
            git.side_effect = ['imagebuilder/plugins-lock.json',b'1',b'2',b'3','tree']*2
            self.assertEqual(propose.propose('owner/project',commit),'new')
            self.assertEqual(propose.propose('owner/project',commit),'existing')
            self.assertEqual(len(seen),2)
