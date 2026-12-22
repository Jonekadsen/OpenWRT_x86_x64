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

    def layout(self, size=2, extra=False, end=2163199, tail=2163262, start=66048):
        disk = self.root/'disk'
        entries = bytearray(16384)
        linux = uuid.UUID('0fc63daf-8483-4772-8e79-3d69d8477de4').bytes_le
        bios = uuid.UUID('21686148-6449-6e6f-744e-656564454649').bytes_le
        for i,begin,stop in [(0,512,start-1),(1,start,end),(127,34,511)]:
            struct.pack_into('<16s16sQQ',entries,128*i,bios if i==127 else linux,
                             uuid.uuid4().bytes_le,begin,stop)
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
            f.truncate((end-start+1)*512)
            f.write(b'hsqs')
            f.seek(40)
            f.write(struct.pack('<Q',1<<20))
            if end>start+2097151:
                for n in (1024,5120):
                    f.seek((1<<20)+n)
                    f.write(struct.pack('<I32xQ',0xf2f52010,((end-start+1)*512-(1<<20))//4096))
        return disk

    def plan(self,mode='auto',reject=False):
        before=[(self.root/name).stat().st_mtime_ns for name in ('disk','part')]
        r=subprocess.run(['./gpt','plan','disk','part',mode],cwd=self.root,capture_output=True)
        self.assertEqual(before,[(self.root/name).stat().st_mtime_ns for name in ('disk','part')])
        self.assertEqual(r.returncode,1 if reject else 0,r.stderr)
        return list(map(int,r.stdout.split()))

    def test_large_efi(self):
        for size in (2,4,8,16):
            self.layout(size=size, start=1049088, end=3146239, tail=3146302)
            self.assertEqual(self.plan()[2:4],[2097152,(size<<21)-1051136])
        self.layout(start=1049089,end=3146240,tail=3146303)
        self.plan(reject=True)

    def test_stream_candidate(self):
        # Real C parser, no block device. 512 MiB FAT32 including two copies.
        disk=self.layout(start=1049088,end=3146239,tail=3146302)
        with disk.open('r+b') as f:
            f.truncate(3146303*512)
            b=bytearray(512)
            struct.pack_into('<HBHB',b,11,512,8,32,2)
            struct.pack_into('<II',b,32,1048572,1024)
            b[510:]=b'\x55\xaa'
            f.seek(512*512)
            f.write(b)
            f.seek(4096*512)
            f.write(b'PVE43-TRANSFER-V1-FAT480')
            f.seek(1049088*512)
            f.write(b'hsqs')
        def check():
            with disk.open('rb') as f:
                return subprocess.run([self.root/'gpt','candidate'],stdin=f,capture_output=True)
        ok=check()
        self.assertEqual(ok.returncode,0,ok.stderr)
        self.assertGreater(int(ok.stdout),480<<20)
        for pos in [528,(512+32)*512+16,4096*512,1049088*512,3146302*512]:
            with disk.open('r+b') as f:
                f.seek(pos)
                original=f.read(1)
                f.seek(pos)
                f.write(bytes([original[0]^1]))
            self.assertNotEqual(check().returncode,0,pos)
            with disk.open('r+b') as f:
                f.seek(pos)
                f.write(original)
        with disk.open('r+b') as f:
            for start in (544,1568):
                f.seek(start*512)
                f.write(b'\xff'*(16384*4))
        self.assertNotEqual(check().returncode,0)

    def test_stage2_readback(self):
        disk=self.layout(start=1049088,end=3146239,tail=3146302)
        with disk.open('r+b') as f:
            f.truncate(3146303*512)
        def check(mode):
            with disk.open('rb') as f:
                return subprocess.run([self.root/'gpt','verify-'+mode,copy],stdin=f,capture_output=True).returncode
        copy=self.root/'written'
        subprocess.run(['cp','--sparse=always',disk,copy],check=True)
        self.assertEqual(check('full'),0)
        with copy.open('r+b') as f:
            f.seek(520)
            f.write(b'X')
        self.assertNotEqual(check('full'),0)
        self.assertEqual(check('parts'),0)
        with copy.open('r+b') as f:
            f.seek(1049088*512+8192)
            f.write(b'X')
        self.assertNotEqual(check('parts'),0)

    def historical(self):
        disk=self.layout(tail=2163232)
        with disk.open('r+b') as f:
            f.seek(512)
            h=bytearray(f.read(512))
            entries=bytearray(f.read(16384))
            guid=uuid.UUID('9584269a-58c6-4b58-8a91-5e94c95ce400').bytes_le
            h[56:72]=guid
            for i in (0,1,127):
                entries[i*128+16:i*128+32]=guid[:-1]+bytes([i+1])
            entries[48]=4
            struct.pack_into('<I',h,88,zlib.crc32(entries))
            h[16:20]=bytes(4)
            struct.pack_into('<I',h,16,zlib.crc32(h[:92]))
            f.seek(512)
            f.write(h+entries)
            f.seek(2163200*512)
            f.write(bytes(33*512))
        return disk

    def test_phase3_blank_secondary(self):
        disk=self.historical()
        self.assertEqual(self.plan(),[4194304,2163232,2097152,4126208,1048576,0,1])
        self.assertEqual(self.plan('disabled')[-1],0)
        self.assertEqual(self.plan('gpt-only')[3],2097152)
        for pos in [458,528,1024,2163200*512,2163232*512,2163262*512,3000000*512,(2<<30)-512]:
            with disk.open('r+b') as f:
                f.seek(pos)
                saved=f.read(1)
                f.seek(pos)
                f.write(bytes([saved[0]^1]))
            self.plan(reject=True)
            with disk.open('r+b') as f:
                f.seek(pos)
                f.write(saved)
        # Unrelated GUIDs with correct CRCs cannot invoke blank-copy recovery.
        with self.layout(tail=2163232).open('r+b') as f:
            f.seek(2163200*512)
            f.write(bytes(33*512))
        self.plan(reject=True)
        self.layout(tail=2163232)
        self.assertEqual(self.plan()[1],2163232)
        self.layout(tail=2163233)
        self.plan(reject=True)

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
