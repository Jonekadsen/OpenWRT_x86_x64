"""TCG negative check using temporary disk files only. Supply the compressed image and its trusted digest."""
from pathlib import Path
import gzip
import importlib
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from build import checksum, fail_unless

q=importlib.import_module('qemu-smoke')
image=Path(sys.argv[1]).resolve()
fail_unless(image.is_file() and checksum(image)==sys.argv[2],'image digest')
ovmf=Path(sys.argv[3]).resolve()
log=Path(sys.argv[4]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    raw=root/'guest.raw'
    disk=root/'guest.qcow2'
    vault=root/'vault'
    fat=root/'efi'
    ticket=root/'sysupgrade.tgz'
    device_id=str(uuid.uuid4())
    source=root/'src'
    data=source/'transfer.ABC123'
    data.mkdir(parents=True)
    (root/'etc').mkdir()
    def run(*cmd):
        subprocess.run(cmd,cwd=root,check=True)
    (root/'etc/pve-transfer').write_text(f"{device_id} {data.name} {'0'*64} 10240\n")
    run('tar','czf',ticket,'etc/pve-transfer')
    run('tar','czf',data/'config.tgz','etc/pve-transfer')
    run('truncate','-s','96M',vault)
    run('mkfs.ext4','-q','-F','-U',device_id,'-L','PVE-XFER','-d',source,vault)
    with gzip.open(image) as src, raw.open('w+b') as f:
        shutil.copyfileobj(src,f)
        f.truncate(2<<30)
        f.seek(512*512)
        fat.write_bytes(f.read(1048576*512))
        run('mcopy','-i',fat,ticket,'::/sysupgrade.tgz')
        f.seek(512*512)
        f.write(fat.read_bytes())
    run('qemu-img','convert','-O','qcow2',raw,disk)
    def negative(c,r):
        c.expect('PVE STOP: configuration restore incomplete',timeout=180)
        fail_unless('config.tgz: FAILED' in c.before and '- config restore -' not in c.before,'wrong refusal')
        r['digest mismatch']='pass'
    result=q.run_guest(disk,log,ovmf,negative,disk=disk,accelerator='tcg',vault=vault)
    print(result)
    fail_unless(result=={'digest mismatch':'pass'},'wrong outcome')
