"""Exercise production archive validation against synthetic, disposable archives."""
from pathlib import Path
import gzip
import io
import subprocess
import tarfile
import tempfile
import unittest

HERE=Path(__file__).parent


class Transfer(unittest.TestCase):
    def test_archives(self):
        content=(HERE/'files/usr/sbin/pve-backup').read_text()
        check=content.split('dst=/tmp/pve-upgrade',1)[0]+'dst=$1\ncheck "$2"\n'
        with tempfile.TemporaryDirectory() as tmp:
            buf=io.BytesIO()
            with tarfile.open(fileobj=buf,mode='w') as tar:
                info=tarfile.TarInfo('etc/config/test')
                info.size=1234
                tar.addfile(info,io.BytesIO(b'x'*1234))
            data=buf.getvalue()
            for name,bytes_ in [('complete',gzip.compress(data)),('gzip',gzip.compress(data)[:-10]),
                                ('short',gzip.compress(data[:1000])),('no-trailer',gzip.compress(data[:2048]))]:
                path=Path(tmp)/name
                path.write_bytes(bytes_)
                r=subprocess.run(['sh','-c',check,'check',tmp,path],capture_output=True)
                self.assertEqual(r.returncode==0,name=='complete',(name,r.stderr))

    def test_volume_conflict(self):
        # One live FAT copy must never be enough to certify a target volume.
        import struct
        from pve_metrics import fat_budget
        with tempfile.NamedTemporaryFile() as fp:
            fp.truncate(33816576)
            fp.seek(512*512+11)
            fp.write(struct.pack('<HBHBHH',512,4,4,2,512,0))
            fp.seek(512*512+22)
            fp.write(struct.pack('<H',64))
            fp.seek(512*512+32)
            fp.write(struct.pack('<I',65536))
            fp.seek(33816000)
            fp.write(b'PVE42-TRANSFER-V1-FAT10')
            fp.flush()
            self.assertGreater(fat_budget(Path(fp.name)),10<<20)
            fp.seek(512*512+4*512+8)
            fp.write(b'X')
            fp.flush()
            with self.assertRaisesRegex(ValueError,'copies differ'):
                fat_budget(Path(fp.name))

if __name__=='__main__':
    unittest.main()
