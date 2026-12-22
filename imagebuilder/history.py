"""Real, pinned historical sources plus the repository's latest release. No live VM access."""
import base64
import gzip
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from build import checksum, fail_unless, run

q=importlib.import_module('qemu-smoke')
out=Path(sys.argv[1]).resolve()
fw,=out.glob('*.img.gz')
target=checksum(fw)
helper=Path(__file__).parent/'files/usr/sbin/pve-backup'
encoded=base64.b64encode(gzip.compress(helper.read_bytes())).decode()
sources={
    'phase42': (17531416410,'190f39ecbfb79ac604559555d4b65ee1f4612d21d7c083e42f1acc101a43c55c'),
    'phase3': (17349065752,'7f44d0bf798e17ae8f6d3053576877eb21dbf33e7572cb75ee5475ab0d03882b'),
    'phase4': (17373266613,'313abdb01e4dca783f704800584ea52e507e7171452bcaf18e7b0aa551375ab8'),
    'phase41': (17412111033,'74336e292f390e2c4fbff1001bd7829d4adc4023987aad80f2e89646a3670ea0'),
    'final': (17467638877,'3abda975e9b5b0b1a056f03960ef3bc1ec2676b6cf42c242f8515cb387d2a2d9'),
    'hotfix': (17491328668,'622bb7587abeba71f7dc4ed90b4f3d67e91b01e2515af24f2c684dded442626f'),
}
cache=Path(sys.argv[2]).resolve()
if sys.argv[3]=='fetch':
    cache.mkdir(exist_ok=True)
    api=['gh','api']
    repo='repos/'+os.environ['GITHUB_REPOSITORY']
    latest=json.loads(subprocess.check_output(api+[repo+'/releases/latest']))
    asset,=[a for a in latest['assets'] if a['name'].endswith('combined-efi.img.gz')]
    sources['release']=(asset['id'],asset['digest'].split(':')[1])
    if os.getenv('WEEKLY')=='true':
        sources={'release':sources['release']}
    for name,(id,digest) in sources.items():
        dest=cache/(name+'.gz')
        if name=='release':
            with dest.open('wb') as f:
                subprocess.run(api+['-H','Accept: application/octet-stream',repo+f'/releases/assets/{id}'],stdout=f,check=True)
        else:
            with tempfile.TemporaryFile() as tmp:
                subprocess.run(api+[repo+f'/actions/artifacts/{id}/zip'],stdout=tmp,check=True)
                with zipfile.ZipFile(tmp) as archive, archive.open(fw.name) as src, dest.open('wb') as dst:
                    shutil.copyfileobj(src,dst)
        fail_unless(checksum(dest)==digest,name)
    (cache/'sources.json').write_text(json.dumps(sources))
    sys.exit(0)

sources=json.loads((cache/'sources.json').read_text())
report=dict(target=target,helper=checksum(helper),sources=sources,cases={})
def verify(c,r,key,cmd):
    q.check(c,r,key,cmd)
    fail_unless(r[key]=='pass',key)

def exercise(c,r):
    q.boot(c)
    verify(c,r,'ready','for n in $(seq 1 60); do test "$(readlink /overlay/.fs_state)" = 2 && pidof dropbear && pidof dnsmasq && exit 0; sleep 1; done; exit 1')
    if before:
        for i in range(0,len(encoded),340):
            verify(c,r,'transfer helper',f'echo {encoded[i:i+340]} >>/tmp/helper64')
        verify(c,r,'verify helper',f'base64 -d /tmp/helper64 | gzip -dc >/tmp/helper && echo "{checksum(helper)}  /tmp/helper" | sha256sum -c')
        verify(c,r,'seed','mkdir -p /etc/openclash /etc/config/lucky.daji && echo keep >/etc/config/lucky.daji/test42 && dd if=/dev/urandom of=/etc/openclash/history.bin bs=1M count=60 && sha256sum /etc/openclash/history.bin /etc/config/lucky.daji/test42 >/etc/hsums && printf "/etc/hsums\\n/etc/openclash/history.bin\\n/etc/config/lucky.daji/test42\\n" >>/etc/sysupgrade.conf && uci set openclash.config.enable=0 && uci commit openclash')
        if name=='phase42-web':
            from luci_upgrade import upload
            verify(c,r,'old layout','test "$(cat /sys/class/block/sda1/size)" = 65536 && pve-disk plan | grep "sectors=4126208 .*write=0" && blkid -t LABEL=PVE-XFER -o device | grep -x /dev/vda')
            # Unmodified 4.2 timed out in rpcd on run 51075485166. Exercise
            # this alternative only with a temporary, uncommitted override.
            verify(c,r,'temporary rpcd timeout',r'''test -z "$(uci changes rpcd)" && uci set rpcd.@rpcd[0].timeout=240 && /etc/init.d/rpcd restart && sleep 3 && uci revert rpcd && test "$(uci get rpcd.@rpcd[0].timeout)" = 30 && tr '\000' ' ' </proc/$(pidof rpcd | cut -d' ' -f1)/cmdline | grep -F -- '-t 240' ''')
            verify(c,r,'test login',r"printf 'test-vm-only-43\ntest-vm-only-43\n' | passwd root && uci set luci.main.lang=en && uci commit luci && df -k /tmp /boot && free")
            upload(18082,fw,target,out/'history-web.txt')
            r['LuCI SHA256 and keep']='pass'
        else:
            verify(c,r,'read image',f'head -c {fw.stat().st_size} /dev/vdb >/tmp/fw.img.gz && echo "{target}  /tmp/fw.img.gz" | sha256sum -c')
            c.sendline(f'sh /tmp/helper --legacy /tmp/fw.img.gz {target}')
            c.expect_exact('/tmp/fw.img.gz',timeout=20)
            fail_unless(c.expect(['Commencing upgrade',r'root@[^:]+:~# '],timeout=360)==0,'legacy migration')
        # ubus can disconnect the shell while stage2 takes over.
        c.expect('Upgrade completed',timeout=540)
        c.expect(q.pexpect.EOF,timeout=120)
        r['upgrade']='pass'
    else:
        verify(c,r,'restored','sha256sum -c /etc/hsums && test "$(uci get openclash.config.enable)" = 0 && pve-disk plan | grep "GPT_backup=4194303 .*write=0" && test ! -e /boot/pve.restore && test ! -e /boot/pve.busy')
        if detached:
            c.sendline('reboot')
            q.boot(c)
            verify(c,r,'warm services','for i in $(seq 1 45); do pidof dnsmasq && pidof dropbear && pidof lucky && exit 0; sleep 1; done; exit 1')
            verify(c,r,'warm','sha256sum -c /etc/hsums && pve-disk plan | grep "write=0" && pidof procd')
        c.sendline('poweroff')
        c.expect(q.pexpect.EOF,timeout=120)

if 'phase42' in sources:
    sources={'phase42-web':sources['phase42'],**sources}
for name,(_,digest) in sources.items():
    with tempfile.TemporaryDirectory() as tmp:
        src=cache/(name.removesuffix('-web')+'.gz')
        fail_unless(checksum(src)==digest,name)
        d=Path(tmp)
        disk=d/'guest.qcow2'
        vault=d/'vault'
        with gzip.open(src) as f,(d/'raw').open('wb') as dst:
            shutil.copyfileobj(f,dst)
        run('qemu-img','convert','-O','qcow2',d/'raw',disk)
        run('qemu-img','resize',disk,'2G')
        run('truncate','-s','1G',vault)
        run('mkfs.ext4','-q','-F','-L','PVE-XFER',vault)
        for before,detached in [(True,False),(False,False)]+([(False,True)] if name.startswith('phase42') else []):
            key=name+('-old' if before else '-detached' if detached else '-new')
            result=q.run_guest(disk,out/f'history-{key}.log',Path('/usr/share/OVMF'),exercise,disk=disk,
                               vault=None if detached else vault,accelerator='kvm',controller='sata',browser_port=18082 if before and name.endswith("-web") else None,
                               payload=fw if before and not name.endswith("-web") else None,no_reboot=before)
            report['cases'][key]=result
            (out/'history.json').write_text(json.dumps(report,indent=2))
            if not result or set(result.values())!={'pass'} or ('upgrade' if before else 'restored') not in result:
                break
for scenario in ('phase42','phase42-web'):
    if scenario not in sources:
        continue
    detached=report['cases'].get(scenario+'-detached',{})
    fail_unless({'ready','restored','warm'}<=detached.keys() and set(detached.values())=={'pass'},
                'Detached cold and warm boot failed')
fail_unless(len(report['cases'])==2*len(sources)+2*int("phase42" in sources) and all('restored' in report['cases'].get(n+'-new',{}) and
            set(report['cases'][n+'-new'].values())=={'pass'} for n in sources),'Historical upgrade matrix')
