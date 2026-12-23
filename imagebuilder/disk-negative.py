"""Boot deliberately invalid derivatives and assert that they are left untouched."""
import importlib
import json
import struct
import sys
import tempfile
import uuid
import zlib
from pathlib import Path
from build import checksum, fail_unless, run

q=importlib.import_module('qemu-smoke')
source=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
ovmf=Path(sys.argv[3]).resolve()
report={'parent_qcow2':checksum(source),'accelerator':'tcg','cases':{}}


def mutate(raw,case):
    last=raw.stat().st_size//512-1
    with raw.open('r+b') as f:
        if case=='bad-backup':
            f.seek(last*512+16)
            f.write(b'BAD!')
        elif case in ('extra','divergent'):
            f.seek(1024)
            table=bytearray(f.read(16384))
            end=struct.unpack_from('<Q',table,168)[0]
            if case=='extra':
                struct.pack_into('<16s16sQQ',table,256,table[:16],uuid.uuid4().bytes_le,end+1,end+16)
            else:
                table[128+56] ^= 1
            for lba,pos in [(1,2),(last,last-32)]:
                if lba==1 and case=='divergent':
                    continue
                f.seek(lba*512)
                h=bytearray(f.read(512))
                struct.pack_into('<I',h,88,zlib.crc32(table))
                struct.pack_into('<I',h,16,0)
                struct.pack_into('<I',h,16,zlib.crc32(h[:92]))
                f.seek(lba*512)
                f.write(h)
                f.seek(pos*512)
                f.write(table)
        elif case=='unknown':
            f.seek(1049088*512+40)
            used=struct.unpack('<Q',f.read(8))[0]
            f.seek(1049088*512+((used+65535)//65536)*65536)
            f.write(b'unknown filesystem')
        else:
            raise ValueError(case)
        f.truncate(2<<30)


def stopped(c,r):
    c.expect('pve-disk STOP: mount_root blocked',timeout=180)
    r['guard']='pass' if 'pve-gpt: refused' in c.before and 'mount_root: switching' not in c.before else 'fail'


def grub(c,r):
    c.expect('Booting .ImmortalWrt',timeout=35)
    r['grub']='pass'


for case in ['divergent','extra','unknown','bad-backup']:
    with tempfile.TemporaryDirectory() as tmp:
        disk=Path(tmp)/'fixture.qcow2'
        raw=Path(tmp)/'fixture.raw'
        run('qemu-img','convert','-O','raw',source,raw)
        mutate(raw,case)
        run('qemu-img','convert','-O','qcow2',raw,disk)
        before=checksum(disk)
        if case=='bad-backup':
            result=q.run_guest(source,out/'ovmf-grub.log',ovmf,grub,disk=disk)
            expected=Path(tmp)/'intact.raw'
            run('qemu-img','convert','-O','raw',source,expected)
            with expected.open('r+b') as f:
                f.truncate(2<<30)
            run('qemu-img','compare',disk,expected)
            fail_unless(result=={'grub':'pass'},'No pre-kernel evidence')
            report['external_ovmf_repair_before_kernel']=True
            break
        result=q.run_guest(source,out/f'negative-{case}.log',ovmf,stopped,disk=disk)
        run('qemu-img','compare',disk,raw)
        report['cases'][case]=dict(fixture_sha256=before,unchanged=True,checks=result)
        (out/'disk-negative.json').write_text(json.dumps(report,indent=2))
(out/'disk-negative.json').write_text(json.dumps(report,indent=2))
fail_unless(len(report['cases'])==3 and all(x['checks']=={'guard':'pass'} for x in report['cases'].values()),'Negative boot test failed')
