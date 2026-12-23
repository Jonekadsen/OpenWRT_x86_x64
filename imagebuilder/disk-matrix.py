"""Destructive tests on temporary KVM copy-on-write disks only."""
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path
import pexpect
from build import checksum, fail_unless, run
from fixture import database

q = importlib.import_module('qemu-smoke')
out = Path(sys.argv[1]).resolve()
image, = out.glob('*.qcow2')
payload, = out.glob('*.img.gz')
digest = checksum(payload)
report = dict(qcow2=checksum(image), sha256=digest, cases={})
fail_unless(os.access('/dev/kvm', os.W_OK | os.R_OK), 'Disk matrix needs KVM')


def verify(c, r, name, cmd):
    q.check(c, r, name, cmd)
    if r[name] != 'pass':
        raise ValueError(name)


def boot(c, r, size, prefix=''):
    q.boot(c)
    verify(c,r,prefix+'ready',
           'for n in $(seq 1 50); do test "$(readlink /overlay/.fs_state)" = 2 && pidof dnsmasq && pidof dropbear && pidof lucky && '
           'ip link show br-lan && test -f /etc/config/network && exit 0; sleep 1; done; exit 1')
    verify(c,r,prefix+'capacity',
           f'pve-disk plan && test "$(cat /sys/class/block/vda2/size)" = {size*2097152-1051136} && '
           'test -d /sys/firmware/efi && grep -q " /overlay f2fs " /proc/mounts && '
           rf'df -k /overlay | awk "END{{exit !(\$2 > {(size-0.8)*900000:.0f})}}"')
    verify(c,r,prefix+'idempotent',
           'sha256sum /boot/gpt.before >/tmp/prev && pve-disk --dry-run | grep "write=0" && sha256sum -c /tmp/prev')


def seed(c,r):
    verify(c,r,'fixtures','mkdir -p /etc/config/lucky.daji /etc/openlist /etc/openclash /etc/crontabs && '
           'echo "13 4 * * * /bin/true # disk-test" >>/etc/crontabs/root && '
           'echo disk-test >/etc/openclash/pve-test && echo /etc/pve-sums >>/etc/sysupgrade.conf && '
           'for i in $(seq 1 56); do echo "disk-$i" >/etc/config/lucky.daji/pve-$i; done')
    data=database()
    for i in range(0,len(data),320):
        verify(c,r,f'SQLite {i}',f'echo {data[i:i+320]} >> /tmp/db64')
    verify(c,r,'SQLite import',
           'base64 -d /tmp/db64 | gzip -dc >/etc/openlist/data.db && '
           'sha256sum /etc/config/lucky.daji/pve-* /etc/openclash/pve-test >/etc/pve-sums && sync')


def records(c,r):
    verify(c,r,'data','sha256sum -c /etc/pve-sums && grep -q disk-test /etc/crontabs/root && '
           'test "$(sqlite3 /etc/openlist/data.db "pragma integrity_check;select count(*) from x_storages;")" = "$(printf "ok\\n2")"')


def exercise(c,r,size,phase):
    boot(c,r,size)
    if phase=='restored' and size==4:
        verify(c,r,'disabled restored','test "$(uci get openclash.config.enable)" = 0 && ! /etc/init.d/openclash enabled && ! pidof clash')
    else:
        verify(c,r,'enabled without profile','test "$(uci get openclash.config.enable)" = 1 && /etc/init.d/openclash enabled && ! pidof clash && nft list table inet fw4 >/dev/null')
    if phase=='initial':
        seed(c,r)
        verify(c,r,'large write','dd if=/dev/zero of=/overlay/probe bs=1M count=1050 && sync && '
               'sha256sum /overlay/probe >/overlay/sums && sha256sum -c /overlay/sums')
    else:
        records(c,r)
        if phase!='restored':
            verify(c,r,'large read','sha256sum -c /overlay/sums')
    if phase=='upgrade':
        verify(c,r,'check image',f'head -c {payload.stat().st_size} /dev/vdb >/tmp/fw.img.gz && '
               f'echo "{digest}  /tmp/fw.img.gz" | sha256sum -c && sysupgrade -T /tmp/fw.img.gz')
        if size==4:
            verify(c,r,'disable before upgrade','uci set openclash.config.enable=0 && uci commit openclash && /etc/init.d/openclash disable')
        verify(c,r,'backup','pve-backup --stop-services')
        c.sendline('sysupgrade -f /tmp/pve-upgrade/config.tgz /tmp/fw.img.gz')
        c.expect(pexpect.EOF, timeout=240)
        r['sysupgrade exit']='pass'
        return
    if phase=='restored' or size==16:
        if size==16:
            profile=q.file_command('/etc/openclash/config/pve.yaml','mode: rule',
                'proxies: [{name: local, type: http, server: 127.0.0.1, port: 8080}]',
                'proxy-groups: [{name: PVE, type: select, proxies: [DIRECT, local]}]',
                'rules: ["MATCH,PVE"]')
            verify(c,r,'warm fixture','mkdir -p /etc/openclash/config && '+profile)
            verify(c,r,'warm selection','uci set openclash.config.config_path=/etc/openclash/config/pve.yaml && '
                   'uci set openclash.config.china_ip_route=0 && uci set openclash.config.china_ip6_route=0 && '
                   'uci set openclash.config.disable_udp_quic=0 && uci commit openclash && sync')
        c.sendline('reboot')
        boot(c,r,size,'warm ')
        if phase=='restored':
            expected=0 if size==4 else 1
            verify(c,r,'warm switch',f'test "$(uci get openclash.config.enable)" = {expected} && '+
                   ('! /etc/init.d/openclash enabled' if size==4 else '/etc/init.d/openclash enabled'))
            verify(c,r,'warm records','sha256sum -c /etc/pve-sums')
        else:
            verify(c,r,'warm Alpha autostart',
                   'for n in $(seq 1 55); do /etc/init.d/openclash enabled && pidof clash && exit 0; sleep 1; done; exit 1')
            verify(c,r,'warm read','sha256sum -c /overlay/sums')
    c.sendline('poweroff')
    c.expect(pexpect.EOF,timeout=120)
    r['poweroff']='pass'


def guest(disk,size,phase):
    tag=f'{disk.stem}-{size}-{phase}'
    result=q.run_guest(image,out/f'disk-{tag}.log',Path('/usr/share/OVMF'),
                       lambda c,r: exercise(c,r,size,phase),disk=disk,accelerator='kvm',
                       payload=payload if phase=='upgrade' else None,no_reboot=phase=='upgrade')
    report['cases'][tag]=result
    (out/'disk-matrix.json').write_text(json.dumps(report,indent=2))
    return bool(result) and set(result.values())=={'pass'}



def policy_test(tmp):
    disk=Path(tmp)/'policy.qcow2'
    run('qemu-img','create','-f','qcow2','-F','qcow2','-b',image,disk,'2G')

    def policy(c,r):
        q.boot(c)
        verify(c,r,'ready','for n in $(seq 1 45); do test "$(readlink /overlay/.fs_state)" = 2 && pidof dnsmasq && exit 0; sleep 1; done; exit 1')
        verify(c,r,'policy',f'pve-disk plan && test "$(cat /sys/class/block/vda2/size)" = {expected} && '
               f'pve-disk plan | grep -q "GPT_backup={backup} " && pve-disk {mode}')
        c.sendline('poweroff')
        c.expect(pexpect.EOF,timeout=120)
        r['poweroff']='pass'

    for i,(mode,expected,backup) in enumerate([
            ('disabled',3143168,4194303), ('gpt-only',3143168,4194303),
            ('auto',3143168,8388607), ('auto',7337472,8388607)]):
        if i==1:
            run('qemu-img','resize',disk,'4G')
        tag=f'policy-{i}'
        r=q.run_guest(image,out/f'disk-{tag}.log',Path('/usr/share/OVMF'),policy,
                      disk=disk,accelerator='kvm')
        report['cases'][tag]=r
        (out/'disk-matrix.json').write_text(json.dumps(report,indent=2))
        if not r or set(r.values())!={'pass'}:
            break


with tempfile.TemporaryDirectory() as tmp:
    for size in (2,4,8,16):
        disk=Path(tmp)/f'fresh{size}.qcow2'
        run('qemu-img','create','-f','qcow2','-F','qcow2','-b',image,disk,f'{size}G')
        if not guest(disk,size,'initial'):
            continue
        if size==2:
            grow=Path(tmp)/'grow.qcow2'
            run('qemu-img','create','-f','qcow2','-F','qcow2','-b',disk,grow,'4G')
            if guest(grow,4,'dynamic'):
                run('qemu-img','resize',grow,'8G')
                guest(grow,8,'dynamic')
            grow.unlink()
        if size!=16 and guest(disk,size,'upgrade'):
            guest(disk,size,'restored')
        disk.unlink()
    policy_test(tmp)
fail_unless(len(report['cases'])==16 and all(set(x.values())=={'pass'} for x in report['cases'].values()),
            'Incomplete disk matrix or assertion failure')
