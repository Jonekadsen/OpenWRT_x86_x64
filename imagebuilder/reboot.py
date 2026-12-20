"""Run three cold starts and three consecutive warm resets per accelerator."""
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path

from build import checksum, fail_unless, run

qemu = importlib.import_module('qemu-smoke')


def cycle(console, checks, resets):
    for index in range(resets + 1):
        qemu.boot(console)
        label = 'cold' if index == 0 else f'warm {index}'
        qemu.check(console, checks, label,
                   'for i in $(seq 1 50); do test -d /sys/firmware/efi && '
                   'grep -q " /rom squashfs " /proc/mounts && test "$(uname -r)" = 6.12.103 && '
                   'ip addr show br-lan | grep -Fq 10.10.10.2/24 && pidof dnsmasq && pidof dropbear && '
                   'pidof uhttpd && nft list table inet fw4 >/dev/null && exit 0; sleep 1; done; exit 1')
        if index < resets:
            console.sendline('reboot')


output = Path(sys.argv[1]).resolve()
ovmf = Path(sys.argv[2]) if len(sys.argv)>2 else Path('/usr/share/OVMF')
image, = output.glob('*squashfs-combined-efi.qcow2')
kvm = os.access('/dev/kvm',os.R_OK | os.W_OK)
modes = ['tcg', 'kvm' if kvm else 'tcg,thread=single']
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
            results['checks'][label] = result
            (output/'reboot.json').write_text(json.dumps(results,indent=2))
fail_unless(all(len(row)==(4 if key.endswith('-0') else 1) and set(row.values())=={'pass'}
                for key,row in results['checks'].items()),'Reboot regression')
