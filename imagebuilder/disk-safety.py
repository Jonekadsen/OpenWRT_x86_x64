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


def shortage(c,r):
    q.boot(c)
    q.check(c,r,'ready','for n in $(seq 1 55); do test "$(readlink /overlay/.fs_state)" = 2 && pidof lucky && pidof dnsmasq && exit 0; sleep 1; done; exit 1')
    q.check(c,r,'fixture','dd if=/dev/vda bs=512 count=34 2>/dev/null | sha256sum >/tmp/gpt.hash && head -c 35000000 /dev/urandom >/etc/openclash/large.bin && sha256sum /etc/openclash/large.bin >/tmp/data.hash')
    q.check(c,r,'space refusal','! pve-backup --stop-services >/tmp/rejection 2>&1 && cat /tmp/rejection && grep -Ei "no space|write error|failed to create|verification space" /tmp/rejection && test ! -e /tmp/pve-upgrade/config.tgz')
    q.check(c,r,'unchanged','sha256sum -c /tmp/data.hash && dd if=/dev/vda bs=512 count=34 2>/dev/null | sha256sum >/tmp/after && cmp /tmp/gpt.hash /tmp/after && pve-disk plan')
    c.sendline('poweroff')
    c.expect(q.pexpect.EOF,timeout=120)


def services(c,r):
    q.boot(c)
    q.check(c,r,'Netdata HTTP','for n in $(seq 1 50); do curl -fsS -m 2 http://127.0.0.1:19999/api/v1/info >/tmp/nd && grep -q version /tmp/nd && exit 0; sleep 1; done; exit 1')
    q.check(c,r,'Samba daemon','for n in $(seq 1 20); do pidof smbd && exit 0; sleep 1; done; exit 1')
    q.check(c,r,'LuCI menus and CoreMark','test -x /bin/coremark && for svc in ramfree autoreboot; do test -s /usr/share/luci/menu.d/luci-app-$svc.json && test -s /usr/share/rpcd/acl.d/luci-app-$svc.json || exit 1; done')
    c.sendline('poweroff')
    c.expect(q.pexpect.EOF,timeout=120)


def attempt(name,callback,**kwargs):
    checks[name]=q.run_guest(image,out/f'disk-{name}.log',ovmf,callback,
                             disk=work/(name+'.qcow2'),accelerator=accel,**kwargs)
    (out/'disk-safety.json').write_text(json.dumps(report,indent=2))


with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)
    vault=work/'small.raw'
    run('truncate','-s','24M',vault)
    run('mkfs.ext4','-q','-F','-L','PVE-XFER',vault)
    attempt('shortage',shortage,vault=vault)
    attempt('services',services)
    reason='ambiguous root'
    attempt('duplicate',refusal,duplicate=True)
    for bus in ['sata','nvme','scsi']:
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
    for name,cmd,reason in [
        ('empty',': >/boot/pve.busy','unfinished transaction'),
        ('gpt','echo PVE42:GPT >/boot/pve.busy','unfinished transaction'),
        ('fs','echo PVE42:F2FS >/boot/pve.busy','unfinished transaction'),
        ('restore','echo restoring >/boot/pve.restore','unfinished configuration restore'),
        ('prepare','echo PVE42:prepare >/boot/pve.busy',None),
        ('verified','echo PVE42:verified >/boot/pve.busy',None),
        ('full','dd if=/dev/zero of=/boot/filler bs=64k count=8192 2>/dev/null; test "$(df -k /boot | awk \'END {print $4}\')" -lt 256',None),
    ]:
        run('qemu-img','create','-f','qcow2','-F','qcow2','-b',work/'snapshot.qcow2',work/(name+'.qcow2'))
        def fault(c,r):
            q.boot(c)
            q.check(c,r,'inject',cmd+' && sync')
            c.sendline('reboot')
            if reason:
                refusal(c,r)
            else:
                q.boot(c)
                q.check(c,r,'recover','test ! -e /boot/pve.busy && pve-disk plan | grep write=0')
        attempt(name,fault)
    (work/'snapshot.qcow2').rename(work/'rollback.qcow2')
    attempt('rollback',normal)
fail_unless(len(checks)==19 and all(set(r.values())=={'pass'} for r in checks.values()),'Disk safety matrix')
