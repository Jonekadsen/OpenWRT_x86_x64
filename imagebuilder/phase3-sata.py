"""KVM-only public Phase3 -> candidate -> same candidate, disposable SATA disk."""
import gzip
import importlib
import json
import os
import shutil
import struct
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path
from build import run, checksum, fail_unless
from fixture import database

q = importlib.import_module('qemu-smoke')
out = Path(sys.argv[1]).resolve()
target, = out.glob('*.img.gz')
source_sha = '7f44d0bf798e17ae8f6d3053576877eb21dbf33e7572cb75ee5475ab0d03882b'
digest = checksum(target)
report = dict(source=source_sha, target=digest, accelerator='kvm', controller='sata', cases={})
fail_unless(os.access('/dev/kvm', os.W_OK | os.R_OK), 'KVM required')


def inspect(raw, peer, factory=False):
    last = 4194303
    # Whole-disk rewrite restores the base GPT until the next preinit.
    with raw.open('rb') as f:
        assert_size = raw.stat().st_size == (last+1)*512
        fail_unless(assert_size and struct.unpack_from('<II', f.read(512),454)==(1,peer), 'PMBR')
        primary = bytearray(f.read(512))
        entries = f.read(16384)
        for a,b,t in [(1,peer,2),(peer,1,peer-32)]:
            f.seek(a*512)
            h = bytearray(f.read(512))
            f.seek(t*512)
            e = f.read(16384)
            if factory and a==peer:
                fail_unless(not any(h+e), 'Phase3 secondary is not blank')
                continue
            crc, = struct.unpack_from('<I',h,16)
            h[16:20] = bytes(4)
            fail_unless(h[:8]==b'EFI PART' and zlib.crc32(h[:92])==crc and
                        struct.unpack_from('<4Q',h,24)==(a,b,34,peer-33) and
                        struct.unpack_from('<QIII',h,72)==(t,128,128,zlib.crc32(e)) and
                        e==entries and h[56:72]==primary[56:72], 'GPT header or array')
        fail_unless(struct.unpack_from('<QQ',entries,160)==((66048,2163199) if factory else (1049088,4192255 if peer==last else 3146239)),'root')
        print('SATA verified peer',peer,'last',last,'CRC',primary[16:20].hex(),flush=True)
        return primary[56:72]+entries[:40]+entries[48:160]+entries[176:]


def check(c,r,key,cmd):
    q.check(c,r,key,cmd)
    fail_unless(r[key]=='pass',key)


def start(c,r,prefix):
    q.boot(c)
    check(c,r,prefix+'ready','for n in $(seq 1 80); do test "$(readlink /overlay/.fs_state)" = 2 && pidof dnsmasq && pidof dropbear && pidof lucky && exit 0; sleep 1; done; exit 1')
    if stage!='phase3':
        check(c,r,prefix+'capacity','test "$(cat /sys/class/block/sda2/size)" = 3143168 && grep -q " /overlay f2fs " /proc/mounts && pve-disk plan | grep "GPT_backup=4194303 .*write=0"')
        check(c,r,prefix+'data','sha256sum -c /etc/pve-sums && test "$(uci get openclash.config.enable)" = 0 && test "$(sqlite3 /etc/openlist/data.db "pragma integrity_check;select count(*) from x_storages;")" = "$(printf "ok\\n2")"')
        check(c,r,prefix+'modules','for m in e1000e i40e igc mlx4_core mlx4_en mlx5_core r8101 r8125 r8126 r8168 tg3; do test ! -d /sys/module/$m || exit 1; done; test -z "$(find /overlay/upper/lib/modules -type c 2>/dev/null)" && test -d /sys/module/igb')


def exercise(c,r):
    start(c,r,'cold ')
    if stage=='phase3':
        check(c,r,'stop','/etc/init.d/lucky stop; /etc/init.d/openlist stop; ! pidof lucky && ! pidof openlist && uci set openclash.config.enable=0 && uci commit openclash')
        check(c,r,'fixtures','mkdir -p /etc/openclash /etc/config/lucky.daji /etc/openlist && echo fixture >/etc/openclash/pve-test && for i in $(seq 1 56); do echo "disk-$i" >/etc/config/lucky.daji/pve-$i; done')
        data=database()
        for i in range(0,len(data),320):
            check(c,r,f'database {i}',f'echo {data[i:i+320]} >> /tmp/db64')
        check(c,r,'backup','base64 -d /tmp/db64 | gzip -dc >/etc/openlist/data.db && sha256sum /etc/config/lucky.daji/pve-* /etc/openclash/pve-test >/etc/pve-sums && printf "/etc/pve-sums\\n/etc/openclash/pve-test\\n/etc/config/lucky.daji/\\n/etc/openlist/\\n" >>/etc/sysupgrade.conf && sysupgrade -u -b /tmp/save.tgz && gzip -t /tmp/save.tgz')
        check(c,r,'archive','wc -c /tmp/save.tgz && test "$(wc -c </tmp/save.tgz)" -le 8388608 && tar -tzf /tmp/save.tgz >/tmp/members && grep -q etc/openlist/data.db /tmp/members && grep -q etc/openclash/pve-test /tmp/members && test "$(grep -c etc/config/lucky.daji/pve- /tmp/members)" = 56')
        backup='/tmp/save.tgz'
    elif stage=='repeat':
        check(c,r,'backup','pve-backup --stop-services || { du -ak /etc/openclash | sort -nr | head; wc -c /tmp/pve-upgrade/config.tgz; exit 1; }')
        backup='/tmp/pve-upgrade/config.tgz'
    else:
        c.sendline('reboot')
        start(c,r,'warm ')
        c.sendline('poweroff')
        c.expect(q.pexpect.EOF,timeout=120)
        return
    check(c,r,'image',f'head -c {target.stat().st_size} /dev/vda >/tmp/fw.img.gz && echo "{digest}  /tmp/fw.img.gz" | sha256sum -c && sysupgrade -T /tmp/fw.img.gz')
    c.sendline(f'sysupgrade -f {backup} /tmp/fw.img.gz')
    c.expect('Upgrade completed',timeout=240)
    c.expect(q.pexpect.EOF,timeout=120)
    r['upgrade']='pass'


with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    raw=root/'disk.raw'
    disk=root/'disk.qcow2'
    source=root/'old.gz'
    with zipfile.ZipFile(sys.argv[2]) as archive:
        with archive.open(target.name) as src, source.open('wb') as dst:
            shutil.copyfileobj(src,dst)
    fail_unless(checksum(source)==source_sha,'Unverified Phase3 image')
    with gzip.open(source) as src, raw.open('wb') as dst:
        shutil.copyfileobj(src,dst)
        dst.truncate(2<<30)
    identity=inspect(raw,2163232,factory=True)
    run('qemu-img','convert','-f','raw','-O','qcow2',raw,disk)
    for stage in ['phase3','migrated','repeat','final']:
        upgrade=stage in ('phase3','repeat')
        result=q.run_guest(disk,out/f'sata-{stage}.log',Path('/usr/share/OVMF'),exercise,
                           disk=disk,accelerator='kvm',controller='sata',no_reboot=upgrade,
                           payload=target if upgrade else None)
        report['cases'][stage]=result
        fail_unless(result and set(result.values())=={'pass'} and ('upgrade' if upgrade else 'warm modules') in result,stage)
        run('qemu-img','convert','-O','raw',disk,raw)
        peer={'phase3':3146302,'migrated':4194303,'repeat':3146302,'final':4194303}[stage]
        fail_unless(inspect(raw,peer)==identity,'Partition identity changed')
        result[f'offline GPT peer {peer}']='pass'
        if stage=='phase3':
            # Before first boot of the candidate the new peer MUST still be
            # present with a valid, matching secondary. Exercise the inverse
            # on a separate copy with foreign data in the destination GPT.
            with raw.open('r+b') as f:
                f.seek(4194271*512)
                f.write(b'X')
            broken=root/'broken.qcow2'
            run('qemu-img','convert','-O','qcow2',raw,broken)
            def refuse(c,r):
                c.expect('pve-disk STOP: mount_root blocked',timeout=100)
                fail_unless('pve-gpt: refused' in c.before and 'mount_root: switching' not in c.before,'Expected GPT refusal')
                r['blocked']='pass'
            rejected=q.run_guest(broken,out/'sata-corrupt.log',Path('/usr/share/OVMF'),refuse,
                                 disk=broken,accelerator='kvm',controller='sata')
            fail_unless(rejected=={'blocked':'pass'},'Conflicting destination accepted')
            checkraw=root/'check.raw'
            run('qemu-img','convert','-O','raw',broken,checkraw)
            with raw.open('rb') as a, checkraw.open('rb') as b:
                for sector,count in [(0,34),(3146240,33),(4194271,33)]:
                    a.seek(sector*512)
                    b.seek(sector*512)
                    fail_unless(a.read(count*512)==b.read(count*512),'GPT modified on refusal')
            result['conflicting GPT tail refused without writes']='pass'
        (out/'phase3-sata.json').write_text(json.dumps(report,indent=2))
