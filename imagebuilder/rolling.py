"""Eight real x86 sysupgrades using one VM without a transfer disk."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
from build import run, checksum, fail_unless
from fixture import database

q = importlib.import_module('qemu-smoke')
out = Path(sys.argv[1]).resolve()
image, = out.glob('*.qcow2')
fw, = out.glob('*.img.gz')
sizes = [1,8,24,32,58,60,128,256]
report = dict(target=checksum(fw), qcow2=checksum(image), cases={})


def verify(c,r,key,cmd,timeout=100):
    fail_unless(len(cmd.encode()) < 470,key)
    c.sendline(f"( {cmd} ); printf '\\n__QEMU_%s__\\n' \"$?\"")
    c.expect(q.STATUS,timeout=timeout)
    if int(c.match.group(1)):
        print(c.before, flush=True)
        raise ValueError(key)
    r[key]='pass'
    print(key,flush=True)


def exercise(c,r):
    q.boot(c)
    verify(c,r,'ready','for n in $(seq 1 75); do test "$(readlink /overlay/.fs_state)" = 2 && pidof dnsmasq && pidof lucky && pidof dropbear && pidof uhttpd && exit 0; sleep 1; done; exit 1')
    verify(c,r,'GPT and F2FS','pve-disk plan | grep "GPT_backup=4194303 .*write=0" && test ! -e /boot/pve.busy && test ! -e /boot/pve.restore && grep -q " /overlay f2fs " /proc/mounts')
    if index:
        verify(c,r,'previous records',f'sha256sum -c /etc/rolling.sums && grep -q roll{index} /etc/crontabs/root && test "$(uci get network.lan.ipaddr)" = 10.10.10.{index+2}/24 && test "$(uci get luci.main.mediaurlbase)" = /luci-static/argon && test "$(uci get openclash.config.enable)" = 0')
        verify(c,r,'SQLite',f'test "$(sqlite3 /etc/openlist/data.db "pragma quick_check;pragma integrity_check;pragma foreign_key_check;select count(*) from x_users;select count(*) from x_storages;select count(*) from x_setting_items;")" = "$(printf "ok\\nok\\n1\\n2\\n{index}")"')
    if index==len(sizes):
        c.sendline('poweroff')
        c.expect(q.pexpect.EOF,timeout=120)
        return
    if not index:
        verify(c,r,'config','mkdir -p /etc/openlist /etc/openclash /etc/config/lucky.daji && echo /etc/rolling.sums >>/etc/sysupgrade.conf && uci set openclash.config.enable=0 && uci commit openclash')
        data=database()
        for j in range(0,len(data),320):
            verify(c,r,f'database {j}',f'echo {data[j:j+320]} >>/tmp/db64')
        verify(c,r,'import','base64 -d /tmp/db64 | gzip -dc >/etc/openlist/data.db')
    if browser:
        verify(c,r,'rpcd bounded timeout',r'''for p in $(pidof rpcd); do tr '\000' ' ' </proc/$p/cmdline; done | grep -F -- '-t 240' ''')
        verify(c,r,'management LAN ready',f'for i in $(seq 1 55); do ip -4 addr show br-lan | grep -F "inet 10.10.10.{index+2}/24" && curl --noproxy "*" -sS -m 2 http://10.10.10.{index+2}/cgi-bin/luci/ | grep -q luci_username && exit 0; sleep 1; done; ip -4 addr; exit 1')
    n=index+1
    verify(c,r,'change settings',f'uci set network.lan.ipaddr=10.10.10.{n+2}/24 && uci commit network && echo "13 4 * * * /bin/true # roll{n}" >>/etc/crontabs/root && echo roll{n} >/etc/config/lucky.daji/fixture && sqlite3 /etc/openlist/data.db "insert into x_setting_items(key,value) values (\x27roll{n}\x27,\x27test\x27);"')
    length=60452391 if sizes[index]==58 else sizes[index]*1048576
    verify(c,r,'random data',f'head -c {length} /dev/urandom >/etc/openclash/roll.bin && test "$(wc -c </etc/openclash/roll.bin)" = {length} && sha256sum /etc/openclash/roll.bin /etc/config/lucky.daji/fixture >/etc/rolling.sums && sync')
    if browser:
        from luci_upgrade import upload
        verify(c,r,'isolated login',r"printf 'test-vm-only-43\ntest-vm-only-43\n' | passwd root && uci set luci.main.lang=auto && uci commit luci && df -k /tmp /boot && free")
        upload(18081,fw,report['target'],out/f'rolling-{index}-browser.txt')
        r['LuCI SHA256 and keep']='pass'
    else:
        verify(c,r,'firmware',f'head -c {fw.stat().st_size} /dev/vdb >/tmp/fw.img.gz && echo "{report["target"]}  /tmp/fw.img.gz" | sha256sum -c && sysupgrade -T /tmp/fw.img.gz')
        c.sendline('sysupgrade /tmp/fw.img.gz')
        c.expect_exact('/tmp/fw.img.gz',timeout=20)
        if c.expect(['Commencing upgrade',r'root@[^:]+:~# '],timeout=480):
            raise ValueError('sysupgrade aborted')
    # ubus can disconnect the shell while stage2 takes over.
    c.expect('Upgrade completed',timeout=720)
    c.expect(q.pexpect.EOF,timeout=120)
    r['upgrade']='pass'


with tempfile.TemporaryDirectory() as tmp:
    disk=Path(tmp)/'system.qcow2'
    for index,size in enumerate(sizes+[0]):
        browser=index in (0,4,7)
        log=out/f'rolling-{index}.log'
        result=q.run_guest(image,log,Path('/usr/share/OVMF'),exercise,disk=disk,
                           accelerator='kvm',browser_port=18081 if browser else None,browser_ip=index+2,
                           payload=fw if size and not browser else None,no_reboot=bool(size))
        report['cases'][str(size)]=result
        (out/'rolling.json').write_text(json.dumps(report,indent=2))
        fail_unless(result and set(result.values())=={'pass'} and ('upgrade' if size else 'SQLite') in result,str(size))
