"""Fault injection at the pre-write boundary. No real device, mount or service."""
import gzip
from pathlib import Path
import hashlib
import subprocess
import tempfile
import unittest

HERE = Path(__file__).parent


class Refusal(unittest.TestCase):
    def test_legacy_guards(self):
        helper = (HERE/'files/usr/sbin/pve-backup').read_text()
        # Only run the preflight. Hitting the service-stop boundary is a failure.
        guard = helper[:helper.index('for svc in cron')].replace('dst=/tmp/pve-upgrade','dst=$PWD/stage')
        stub = r'''
sysupgrade() { [ "$1" = -T ]; }
uci() { return 1; }
df() { echo "tmpfs 0 0 $FREE"; }
blkid() { printf '%b' "$LABELS"; }
mount() { exit 77; }
umount() { exit 77; }
'''
        for free,labels,digest,expected in [
            ('65536','','valid','pve-backup: tmp'),
            ('100000','','valid','first migration requires PVE-XFER'),
            ('100000',r'/dev/vda\n/dev/vdb','valid','ambiguous or partitioned'),
            ('100000','','invalid','pve-backup: image'),
        ]:
            with self.subTest(expected), tempfile.TemporaryDirectory() as tmp:
                fw=Path(tmp)/'fixture.gz'
                fw.write_bytes(gzip.compress(b'PVE43-TRANSFER-V1-FAT480\n'))
                sha=hashlib.sha256(fw.read_bytes()).hexdigest()
                result=subprocess.run(['sh','-c',stub+guard+'exit 77\n','sh','--legacy',fw,
                    sha if digest=='valid' else '0'*64],cwd=tmp,text=True,capture_output=True,
                    env=dict(PATH='/usr/bin:/bin',FREE=free,LABELS=labels))
                self.assertEqual(result.returncode,1,result.stderr)
                self.assertIn(expected,result.stderr)

    def test_copy_error_is_fatal(self):
        # Use the actual RAMFS transfer expression with an unwritable destination.
        code=(HERE/'patch-root.py').read_text()
        begin=code.index("'''cp \"$UPGRADE_BACKUP")+3
        copy=code[begin:code.index("'''",begin)]
        with tempfile.TemporaryDirectory() as tmp:
            script=copy.replace('/mnt/',tmp+'/').replace('/dev/console',tmp+'/console')
            script=script.replace('while :; do sleep 60; done','exit 73')
            src=Path(tmp)/'archive'
            src.write_bytes(b'fixture')
            (Path(tmp)/'sysupgrade.tgz.new').symlink_to('/dev/full')
            result=subprocess.run(['sh','-c',script],env=dict(UPGRADE_BACKUP=str(src),
                BACKUP_FILE='sysupgrade.tgz',PATH='/bin:/usr/bin'),capture_output=True)
            self.assertEqual(result.returncode,73)
            self.assertFalse((Path(tmp)/'sysupgrade.tgz').exists())
            self.assertIn('PVE STOP',(Path(tmp)/'console').read_text())
