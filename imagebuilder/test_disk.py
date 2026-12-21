"""Exercise the actual C parser on synthetic sparse regular files, never a block device."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import uuid
import zlib


class Disk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        subprocess.run(['cc','-Wall','-Werror','-DFIXTURE',Path(__file__).with_name('pve-gpt.c'),
                        '-o',cls.root/'gpt'],check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def layout(self, size=2, extra=False, end=2163199, tail=2163262):
        disk = self.root/'disk'
        entries = bytearray(16384)
        linux = uuid.UUID('0fc63daf-8483-4772-8e79-3d69d8477de4').bytes_le
        bios = uuid.UUID('21686148-6449-6e6f-744e-656564454649').bytes_le
        for i,start,stop in [(0,512,66047),(1,66048,end),(127,34,511)]:
            struct.pack_into('<16s16sQQ',entries,128*i,bios if i==127 else linux,
                             uuid.uuid4().bytes_le,start,stop)
        if extra:
            struct.pack_into('<16s16sQQ',entries,256,linux,uuid.uuid4().bytes_le,end+1,end+8)
        with disk.open('wb') as f:
            f.truncate(size<<30)
            mbr = bytearray(512)
            struct.pack_into('<B3xII',mbr,450,238,1,tail)
            mbr[510:] = b'\x55\xaa'
            f.write(mbr)
            guid = uuid.uuid4().bytes_le
            for a,b,c in [(1,tail,2),(tail,1,tail-32)]:
                h = bytearray(512)
                struct.pack_into('<8sIIIIQQQQ16sQIII',h,0,b'EFI PART',65536,92,0,0,
                                 a,b,34,tail-33,guid,c,128,128,zlib.crc32(entries))
                struct.pack_into('<I',h,16,zlib.crc32(h[:92]))
                f.seek(a*512)
                f.write(h)
                f.seek(c*512)
                f.write(entries)
        with (self.root/'part').open('wb') as f:
            f.truncate((end-66047)*512)
            f.write(b'hsqs')
            f.seek(40)
            f.write(struct.pack('<Q',1<<20))
            if end>2163199:
                for n in (1024,5120):
                    f.seek((1<<20)+n)
                    f.write(struct.pack('<I32xQ',0xf2f52010,((end-66047)*512-(1<<20))//4096))
        return disk

    def plan(self,mode='auto',reject=False):
        before=[(self.root/name).stat().st_mtime_ns for name in ('disk','part')]
        r=subprocess.run(['./gpt','plan','disk','part',mode],cwd=self.root,capture_output=True)
        self.assertEqual(before,[(self.root/name).stat().st_mtime_ns for name in ('disk','part')])
        self.assertEqual(r.returncode,1 if reject else 0,r.stderr)
        return list(map(int,r.stdout.split()))

    def test_modes_and_alignment(self):
        for size in (2,4,8,16):
            self.layout(size)
            self.assertEqual(self.plan()[3],size*2097152-68096)
            self.assertEqual(self.plan('gpt-only')[3:], [2097152,1048576,0,1])
            self.assertEqual(self.plan('disabled')[-1],0)
            self.layout(size,end=size*2097152-2049,tail=size*2097152-1)
            self.assertEqual(self.plan()[-1],0)
        self.layout()
        self.plan('unknown',True)

    def test_refusals(self):
        for pos in [458,528,1024,2163262*512+16,2163230*512,(2<<30)-512]:
            with self.layout().open('r+b') as f:
                f.seek(pos)
                f.write(b'BAD!')
            self.plan(reject=True)
        self.layout(extra=True)
        self.plan(reject=True)
        self.layout(end=2163230)
        self.plan(reject=True)
        self.layout()
        with (self.root/'part').open('r+b') as f:
            f.seek(1<<20)
            f.write(b'unknown')
        self.plan(reject=True)
        with self.layout().open('r+b') as f:
            f.truncate(1<<30)
        self.plan(reject=True)
