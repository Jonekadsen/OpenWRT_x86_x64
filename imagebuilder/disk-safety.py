"""Only disposable copies. Check EFI disk paths and verify fail-closed startup."""
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path
from build import run, checksum, fail_unless

q=importlib.import_module('qemu-smoke')
image=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
ovmf=Path(sys.argv[3]) if len(sys.argv)>3 else Path('/usr/share/OVMF')
accel='kvm' if os.access('/dev/kvm',os.W_OK|os.R_OK) else 'tcg'
checks={}
report={'accelerator':accel,'qcow2_sha256':checksum(image),'checks':checks}


def normal(c,r):
    q.boot(c)
    q.check(c,r,'ready','for n in $(seq 1 55); do test "$(readlink /overlay/.fs_state)" = 2 && exit 0; sleep 1; done; exit 1')
    q.check(c,r,'mapping','pve-disk plan && grep -q " /overlay f2fs " /proc/mounts && test -e /boot/gpt.before && sync')
    c.sendline('poweroff')
    c.expect(q.pexpect.EOF,timeout=120)


def refusal(c,r):
    c.expect('pve-disk STOP: mount_root blocked', timeout=165)
    r['safe stop']='pass' if reason in c.before and 'mount_root: switching' not in c.before else 'fail'


def pending(c,r):
    q.boot(c)
    q.check(c,r,'set pending','for n in $(seq 1 55); do test "$(readlink /overlay/.fs_state)" = 2 && break; sleep 1; done; '
            'test "$(readlink /overlay/.fs_state)" = 2 && ln -sfn 1 /overlay/.fs_state && sync')
    c.sendline('poweroff')
    c.expect(q.pexpect.EOF,timeout=120)


def mark(c,r):
    q.boot(c)
    q.check(c,r,'stage','echo F2FS >/boot/pve.busy && sync')


def attempt(name,callback,**kwargs):
    checks[name]=q.run_guest(image,out/f'disk-{name}.log',ovmf,callback,
                             disk=work/(name+'.qcow2'),accelerator=accel,**kwargs)
    (out/'disk-safety.json').write_text(json.dumps(report,indent=2))


with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)
    reason='ambiguous root'
    attempt('duplicate',refusal,duplicate=True)
    for bus in ['sata','nvme']:
        attempt(bus,normal,controller=bus)
    attempt('snapshot',normal)
    run('qemu-img','create','-f','qcow2','-F','qcow2','-b',work/'snapshot.qcow2',work/'mark.qcow2')
    attempt('mark',mark)
    (work/'mark.qcow2').rename(work/'interrupted.qcow2')
    reason='unfinished transaction'
    attempt('interrupted',refusal)
    run('qemu-img','create','-f','qcow2','-F','qcow2','-b',work/'snapshot.qcow2',work/'pending.qcow2')
    attempt('pending',pending)
    (work/'pending.qcow2').rename(work/'guard.qcow2')
    reason='pending Overlay'
    attempt('guard',refusal)
    (work/'snapshot.qcow2').rename(work/'rollback.qcow2')
    attempt('rollback',normal)
fail_unless(len(checks)==9 and all(set(r.values())=={'pass'} for r in checks.values()),'Disk safety matrix')
