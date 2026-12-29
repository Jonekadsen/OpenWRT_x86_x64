"""Run three cold starts and three consecutive warm resets per accelerator."""
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path

from build import RELEASE, checksum, fail_unless, run

qemu = importlib.import_module('qemu-smoke')


def cycle(console, checks, resets):
    for index in range(resets + 1):
        # The early console is available before even kmodloader on a cold start.
        # Wait for the kernel bridge event before starting service assertions.
        if console.expect(['Please press Enter to activate this console','pve-disk STOP:','PVE STOP:'],timeout=240):
            raise ValueError('Preinit refused startup')
        console.expect(r'br-lan: port [0-9]+\(eth0\) entered forwarding state', timeout=180)
        console.sendline('')
        console.expect(r'root@[^:\r\n]+:[^\r\n]*# ', timeout=60)
        label = 'cold' if index == 0 else f'warm {index}'
        # The bridge can be up before procd starts the management services.
        qemu.check(console, checks, label+' services',
                   'for i in $(seq 1 55); do test "$(readlink /overlay/.fs_state)" = 2 && pidof uhttpd && pidof dnsmasq && pidof dropbear && exit 0; '
                   'sleep 1; done; uptime; ls -l /overlay/.fs_state; grep -E "/rom|/overlay" /proc/mounts; ip a show br-lan; exit 1')
        if checks.pop(label+' services') != 'pass':
            checks[label]='fail (services not ready)'
            raise ValueError('Management services failed to start')
        qemu.check(console, checks, label,
                   'for i in $(seq 1 25); do test -d /sys/firmware/efi && test "$(readlink /overlay/.fs_state)" = 2 && '
                   f'grep -q " /rom squashfs " /proc/mounts && test "$(uname -r)" = {RELEASE["kernel"].split("~")[0]} && '
                   'ip addr show br-lan | grep -Fq 10.10.10.2/24 && pidof dnsmasq && pidof dropbear && '
                   'pidof uhttpd && nft list table inet fw4 >/dev/null && exit 0; sleep 1; done; exit 1')
        if checks[label] != 'pass':
            qemu.check(console, checks, 'diagnosis', 'uptime; ls -ld /sys/firmware/efi /overlay/.fs_state; grep -E "/rom|/overlay" /proc/mounts; uname -r; ip a show br-lan; nft list tables')
            raise ValueError('Incomplete system initialization, refusing premature reset')
        if index < resets:
            console.sendline('reboot')


output = Path(sys.argv[1]).resolve()
ovmf = Path(sys.argv[2]) if len(sys.argv)>2 else Path('/usr/share/OVMF')
image, = output.glob('*squashfs-combined-efi.qcow2')
kvm = os.access('/dev/kvm',os.R_OK | os.W_OK)
# Recheck the same four-vCPU guest with serialized TCG translation on replay.
# Retain multithreaded TCG for normal builds and keep both logs for diagnosis.
modes = ['tcg,thread=single' if kvm and os.getenv('SERIAL_TCG') == 'true' else 'tcg',
         'kvm' if kvm else 'tcg,thread=single']
if os.getenv('PVE_WEEKLY') == 'true':
    fail_unless(kvm, 'PVE release requires KVM')
    modes = ['kvm']
results = {'qemu':run('qemu-system-x86_64','--version',capture=True),'checks':{},
           'qcow2_sha256':checksum(image),'kvm':kvm,'machine':'q35','disk':'virtio-blk-pci',
           'ovmf':{f.name:checksum(f) for f in ovmf.glob('OVMF_*4M.fd')}}
for mode in modes:
    for index in range(3):
        label = f'{mode}-{index}'
        with tempfile.TemporaryDirectory() as tmp:
            result = qemu.run_guest(image,output/f'reboot-{label}.log',ovmf,
                                    lambda c,r: cycle(c,r,3 if index == 0 else 0),
                                    disk=Path(tmp)/'test.qcow2',accelerator=mode)
            print(label, result, flush=True)
            results['checks'][label] = result
            (output/'reboot.json').write_text(json.dumps(results,indent=2))
fail_unless(all(len(row)==(4 if key.endswith('-0') else 1) and set(row.values())=={'pass'}
                for key,row in results['checks'].items()),'Reboot regression')
