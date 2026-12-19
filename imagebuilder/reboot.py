import importlib
import json
import sys
import tempfile
from pathlib import Path

from build import fail_unless, run

qemu = importlib.import_module('qemu-smoke')


def cycle(console, checks):
    qemu.boot(console)
    for index in range(2):
        qemu.check(console, checks, f'cold or warm {index} ready',
                   'for i in $(seq 1 45); do pidof netifd && pidof dnsmasq && exit 0; sleep 1; done; exit 1')
        console.sendline('reboot')
        qemu.boot(console)
        qemu.check(console, checks, f'warm {index+1}', 'test -d /sys/firmware/efi && uname -r | grep -Fx 6.12.103')


output = Path(sys.argv[1]).resolve()
ovmf = Path(sys.argv[2]) if len(sys.argv)>2 else Path('/usr/share/OVMF')
image, = output.glob('*squashfs-combined-efi.qcow2')
results = {'qemu':run('qemu-system-x86_64','--version',capture=True),'checks':{}}
for index in range(2):
    with tempfile.TemporaryDirectory() as tmp:
        result = qemu.run_guest(image,output/f'reboot-{index}.log',ovmf,cycle,disk=Path(tmp)/'test.qcow2')
        results['checks'][str(index)] = result
        (output/'reboot.json').write_text(json.dumps(results,indent=2))
fail_unless(all(len(row)==4 and set(row.values())=={'pass'} for row in results['checks'].values()),'Reboot regression')
