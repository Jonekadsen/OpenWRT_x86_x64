#!/usr/bin/env python3
import json
import shlex
import re
import socket
import shutil
import sys
import tempfile
from pathlib import Path

import pexpect

from build import HERE, RELEASE, fail_unless, run


def boot(console):
    result=console.expect([r'Please press Enter to activate this console',
                           'pve-disk STOP: mount_root blocked','PVE STOP: configuration restore incomplete'], timeout=240)
    if result:
        raise ValueError('Preinit refused disk or restore, inspect serial log')
    console.sendline('')
    # First prompt may interleave with module logs. Only send blank lines
    # until an actual root shell prompt is seen.
    for _ in range(6):
        if console.expect([r'root@[^:\r\n]+:[^\r\n]*# ',pexpect.TIMEOUT],timeout=10)==0:
            break
        console.sendline('')
    else:
        raise ValueError('Missing root prompt')


    # Kernel chatter around the first prompt can drop UART input. Retry only
    # this side-effect-free handshake, never an actual test or flash command.
    for attempt in range(3):
        console.sendline("        printf 'PVE%sOK\\n' SERIAL")
        if console.expect(['PVESERIALOK',pexpect.TIMEOUT],timeout=4)==0:
            return
    raise ValueError('No reliable serial command echo')


# Kernel messages may immediately follow the marker on the same serial line.
# The echoed printf template contains %s, never a numeric status.
STATUS = r'__QEMU_(\d+)__'


def check(console, results, label, command):
    fail_unless(len(command.encode()) < 470, 'BusyBox console command too long: ' + label)
    console.sendline(f'( {command} ); printf \'\\n__QEMU_%s__\\n\' "$?"')
    console.expect(STATUS, timeout=75)
    code = int(console.match.group(1))
    results[label] = 'pass' if code == 0 else f'fail ({code})'
    print(f'{label} {results[label]}', flush=True)
    if code:
        print(console.before, flush=True)


def file_command(path, *lines):
    return f'printf \'%s\\n\' {shlex.join(lines)} > {shlex.quote(path)}'


def module_checks(console, results):
    names = (HERE/'pve/retired-modules').read_text().split()
    fail_unless(all(re.fullmatch('[a-z0-9_]+', x) for x in names), 'Invalid driver name')
    check(console, results, 'No retired drivers in sysfs or lsmod',
          'lsmod >/tmp/lsmod-check && grep -q "^igb " /tmp/lsmod-check || exit 1; '
          f'for m in {" ".join(names)}; do test ! -d /sys/module/$m && '
          '! grep -q "^$m " /tmp/lsmod-check || exit 1; done')
    check(console, results, 'No module whiteouts or overlay module copies',
          'd=/overlay/upper/lib/modules; test ! -d "$d" || '
          '{ find "$d" -type c >/tmp/chars && find "$d" -name "*.ko*" >/tmp/kos && '
          'test ! -s /tmp/chars && test ! -s /tmp/kos; }')
    check(console, results, 'Fullcone NAT and firewall4',
          'fw4 check && apk info -e kmod-nft-fullcone && '
          'echo "table ip pveprobe { chain src { type nat hook postrouting priority 100; fullcone; }; }" | nft -c -f -')


def smoke(console, results):
    boot(console)
    kernel = RELEASE['kernel'].split('~', 1)[0]
    check(console, results, 'UEFI, kernel and SquashFS',
          f'test -d /sys/firmware/efi && test "$(uname -r)" = {kernel} && '
          'grep -q " /rom squashfs " /proc/mounts')
    check(console, results, 'Fresh LAN, hostname and Argon defaults',
          'for n in $(seq 1 30); do ip -4 addr show br-lan | grep -q 10.10.10.2 && break; sleep 1; done; '
          'ip -4 addr show br-lan | grep -Fq 10.10.10.2/24 && '
          'test "$(uci get system.@system[0].hostname)" = OpenWrt && '
          'test "$(uci get luci.main.mediaurlbase)" = /luci-static/argon')
    check(console, results, 'VirtIO, igb and IPv6 ULA',
          'test "$(basename "$(readlink -f /sys/class/net/eth0/device/driver)")" = virtio_net && '
          'test "$(basename "$(readlink -f /sys/class/net/eth1/device/driver)")" = igb && '
          'test -n "$(uci get network.globals.ula_prefix)" && '
          'ip -6 addr show br-lan | grep -q inet6')
    check(console, results, 'Expected guest CPU and no inactive backup core in ROM',
          'grep -qw avx2 /proc/cpuinfo && test "$(find /rom/etc/openclash/core -type f | wc -l)" -eq 1')
    module_checks(console, results)
    check(console, results, 'No historical configs on clean boot',
          'for x in ddns passwall passwall_server mosdns nikki; do test ! -e /etc/config/$x || exit 1; done')
    check(console, results, 'Stock sysupgrade GPT detection',
          '. /lib/functions.sh && . /lib/upgrade/common.sh && export_bootdevice && '
          'export_partdevice diskdev 0 && export_partdevice rootdev 2 && test -b "/dev/$diskdev" && '
          'test "$diskdev" = vda && test "$rootdev" = vda2')
    check(console, results, 'Backup coverage and no module overlay',
          'dirs="/etc/openlist /etc/config/lucky.daji /etc/openclash/custom /etc/crontabs"; '
          'mkdir -p $dirs && for d in $dirs; do echo sample > "$d/pve-probe"; done; '
          'sysupgrade -l >/tmp/pve-list || exit 1; for d in $dirs; do '
          'grep -Fq "$d/pve-probe" /tmp/pve-list || exit 1; rm "$d/pve-probe"; done; '
          '! grep -E "^/?(overlay/|lib/modules/)" /tmp/pve-list')
    check(console, results, 'PPP, PPPoE, TUN and nftables',
          'test -c /dev/ppp && test -c /dev/net/tun && test -x /lib/netifd/ppp-up && '
          'ls /usr/lib/pppd/*/*pppoe*.so >/dev/null && '
          'nft list table inet fw4 >/dev/null && ip tuntap add dev smktun mode tun && ip link del smktun')
    check(console, results, 'LuCI LAN login page and authentication challenge',
          'for n in $(seq 1 15); do '
          'status=$(curl --noproxy "*" -sS -m 2 -D /tmp/luci.headers -o /tmp/luci.html '
          '-w "%{http_code}" http://10.10.10.2/cgi-bin/luci/); '
          'test "$status" = 403 && grep -iq "^X-LuCI-Login-Required: yes" /tmp/luci.headers && '
          'grep -q luci_username /tmp/luci.html && exit 0; sleep 1; done; '
          'echo "LuCI returned HTTP $status"; exit 1')
    check(console, results, 'Stable MAC and interface mapping',
          'test "$(cat /sys/class/net/eth0/address)" = 52:54:00:11:01:01 && '
          'test "$(cat /sys/class/net/eth1/address)" = 52:54:00:11:01:02 && '
          'test -e /sys/class/net/br-lan/brif/eth0 && test "$(uci get network.wan.device)" = eth1')
    check(console, results, 'DHCP listener on isolated LAN',
          'apk info -e dnsmasq-full && pidof dnsmasq || exit 1; '
          'for n in $(seq 1 25); do grep -q ":0043 " /proc/net/udp && exit 0; sleep 1; done; '
          'logread | grep dnsmasq | tail -20; exit 1')
    check(console, results, 'LAN pool and isolated WAN DHCP',
          'test "$(uci get dhcp.lan.start)" = 100 && test "$(uci get dhcp.lan.limit)" = 150 && '
          'test "$(uci get network.wan.proto)" = dhcp && '
          'for n in $(seq 1 20); do ip -4 addr show eth1 | grep -Fq "10.0.2.15/" && exit 0; sleep 1; done; exit 1')
    # Restricted slirp deliberately omits DHCP option 3. Supply a test gateway via netifd.
    check(console, results, 'Synthetic WAN gateway and default route',
          'uci set network.probe=route && uci set network.probe.interface=wan && '
          'uci set network.probe.target=0.0.0.0/0 && uci set network.probe.gateway=10.0.2.2 && '
          'uci commit network && ubus call network reload || exit 1; for n in $(seq 1 15); do '
          'ip route get 203.0.113.1 | grep -F "via 10.0.2.2 dev eth1" && exit 0; sleep 1; done; ip route; exit 1')
    check(console, results, 'Local DNS resolution',
          'nslookup localhost 10.10.10.2 | grep -F 127.0.0.1')
    check(console, results, 'SSH protocol banner on LAN',
          'port=$(uci -q get dropbear.@dropbear[0].Port || echo 22); '
          'pidof dropbear && (echo SSH-2.0-probe | nc 10.10.10.2 "$port" | head -1 | grep -q "^SSH-2.0-")')
    check(console, results, 'WAN IPv4 NAT',
          'nft list chain inet fw4 srcnat | grep -Fq \'oifname "eth1" jump srcnat_wan\' && '
          '(nft list chain inet fw4 srcnat_wan | grep -w masquerade || '
          '{ nft list chain inet fw4 srcnat_wan | grep -F "ipv4 fullcone" && '
          'nft list chain inet fw4 dstnat_wan | grep -F "ipv4 fullcone"; })')
    check(console, results, 'TProxy rule validation',
          'echo "table inet probe { chain pre { type filter hook prerouting priority mangle; '
          'meta l4proto tcp tproxy to :17890; }; }" | nft -c -f -')
    mihomo = '/etc/openclash/core/clash_meta'
    core_info = json.loads((Path(sys.argv[1])/'core.json').read_text())
    check(console, results, 'Chinese attended upgrade and no cellular or WireGuard menus',
          'apk info -e luci-i18n-attendedsysupgrade-zh-cn && '
          'ls /usr/lib/lua/luci/i18n/attendedsysupgrade.zh*.lmo && '
          'for p in modemmanager wireguard; do test ! -e /usr/share/luci/menu.d/luci-proto-$p.json && '
          'test ! -e /www/luci-static/resources/view/$p/status.js || exit 1; done')
    fail_unless(core_info['mode'] == 'Developer', 'Expected Developer image')
    check(console, results, 'OpenClash Developer amd64-v3 and alpha version',
              'test "$(uci get openclash.config.core_version)" = linux-amd64-v3 && '
              'test "$(uci get openclash.config.release_branch)" = dev && '
              'test ! -e /etc/openclash/Model.bin && test "$(uci get openclash.config.smart_enable)" = 0 && '
              f'{mihomo} -v | grep -F {shlex.quote(core_info["version"])}')
    rules = ['rules: ["MATCH,DIRECT"]']
    config = file_command('/tmp/migration-clash.yaml', 'mixed-port: 17890', 'mode: rule',
                          *rules)
    check(console, results, 'Upstream suites, AdGuard Home and update RPC',
          f'apk info -e upstream-luci-app-openclash && apk info -e upstream-set-adguardhome && '
          'apk info -e upstream-set-openlist && apk info -e upstream-set-lucky && '
          'apk info -e luci-app-upstream && test -s /rom/www/luci-static/resources/view/AdGuardHome/base.js && '
          'ubus call upstream status >/dev/null && ! apk info -e luci-app-adguardhome')
    check(console, results, 'AdGuard Home native service and language pack',
          'apk info -e adguardhome && test -x /rom/etc/init.d/adguardhome && '
          'apk info -e upstream-luci-i18n-adguardhome-zh-cn && '
          'ls /rom/usr/lib/lua/luci/i18n/*[Aa]d[Gg]uard[Hh]ome*.zh*.lmo && '
          'grep -qx upstream-set-adguardhome /etc/apk/world && '
          '! grep -E "^upstream-.*[=<>]" /etc/apk/world')
    check(console, results, 'OpenClash LuCI, init and Mihomo configuration',
          f'sh -n /etc/init.d/openclash && {config} && '
          f'{mihomo} -v && {mihomo} -t -d /tmp/migration-clash -f /tmp/migration-clash.yaml')
    check(console, results, 'Mihomo local proxy connection',
          f'{mihomo} -d /tmp/migration-clash -f /tmp/migration-clash.yaml >/tmp/core.log 2>&1 & '
          'core=$!; for n in $(seq 1 15); do '
          'curl --noproxy "" -fsS -m 2 -x http://127.0.0.1:17890 http://10.10.10.2/ -o /tmp/proxy.html && '
          'test -s /tmp/proxy.html && { kill "$core"; exit 0; }; sleep 1; done; kill "$core"; exit 1')
    plugins = json.loads((Path(sys.argv[1])/'plugins-lock.json').read_text())
    lucky = plugins['lucky']
    check(console, results, 'Signed Lucky executable equals official Linux archive',
          f'echo "{lucky["binary_sha256"]}  /usr/bin/lucky" | sha256sum -c && '
          f'apk info -e "lucky={lucky["minimum"]["lucky"]}"')
    check(console, results, 'Lucky procd service',
          'uci set lucky.@lucky[0].enabled=1 && '
          'uci set lucky.@lucky[0].configdir=/tmp/migration-lucky && /etc/init.d/lucky start && '
          'for n in $(seq 1 20); do pidof lucky && exit 0; sleep 1; done; exit 1')
    check(console, results, 'Lucky ACL, menu and web after restart',
          'test -s /usr/share/rpcd/acl.d/luci-app-lucky.json && '
          'test -s /usr/share/luci/menu.d/luci-app-lucky.json && '
          'test -x /usr/libexec/lucky-call && /etc/init.d/lucky restart || exit 1; '
          'for n in $(seq 1 25); do /usr/libexec/lucky-call status | grep -qx true && '
          'curl -fsS -m 2 http://127.0.0.1:16601/ -o /tmp/lucky.html && test -s /tmp/lucky.html && exit 0; '
          'sleep 1; done; exit 1')
    check(console, results, 'OpenList HTTP service with fresh database',
          f'openlist version | grep -F "Version: v{plugins["openlist"]["minimum"]["openlist"].split("-")[0]}" && uci set openlist.@openlist[0].enabled=1 && '
          'uci set openlist.@openlist[0].data_dir=/tmp/migration-openlist && /etc/init.d/openlist start && '
          'for n in $(seq 1 30); do wget -q -T 2 -O /dev/null http://127.0.0.1:5244/ && exit 0; '
          'sleep 1; done; exit 1')
    config = file_command('/tmp/migration-frps.toml', 'bindAddr = "127.0.0.1"', 'bindPort = 17000',
                          'proxyBindAddr = "127.0.0.1"', 'auth.token = "isolated-test"')
    check(console, results, 'FRPS configuration and TCP listener',
          f'{config} && frps verify -c /tmp/migration-frps.toml && '
          'frps -c /tmp/migration-frps.toml >/tmp/migration-frps.log 2>&1 & '
          'for n in $(seq 1 20); do grep -q "0100007F:4268.* 0A " /proc/net/tcp && exit 0; '
          'sleep 1; done; cat /tmp/migration-frps.log; exit 1')
    client = file_command('/tmp/client.toml', 'serverAddr = "127.0.0.1"', 'serverPort = 17000',
                          'auth.token = "isolated-test"', '[[proxies]]', 'name = "web"', 'type = "tcp"',
                          'localIP = "127.0.0.1"', 'localPort = 5244', 'remotePort = 17001')
    check(console, results, 'Authenticated FRPC to OpenList over FRPS',
          f'{client} && frpc -c /tmp/client.toml >/tmp/client.log 2>&1 & '
          'for n in $(seq 1 20); do curl -fsS -m 2 http://127.0.0.1:17001/ -o /tmp/forward.html && '
          'test -s /tmp/forward.html && exit 0; sleep 1; done; cat /tmp/client.log; exit 1')
    if RELEASE.get('netdata_native'):
        check(console,results,'Official Netdata lifecycle',
              '/etc/init.d/netdata start && sleep 5 && pidof netdata && /etc/init.d/netdata stop && '
              'sleep 4 && ! pidof netdata && ! dmesg | grep -Ei "METASYNC.*segfault" && '
              '/etc/init.d/netdata start && sleep 5 && pidof netdata')
    check(console, results, 'Guest agent and F2FS overlay',
          'for n in $(seq 1 30); do pidof qemu-ga && break; sleep 1; done; pidof qemu-ga && grep -q " /overlay f2fs " /proc/mounts && test -b /dev/vda2')
    check(console, results, 'Fresh OpenClash enabled, no profile, network intact',
          '/etc/init.d/openclash enabled && test "$(uci get openclash.config.enable)" = 1 && '
          '! pidof clash && pidof dnsmasq && pidof dropbear && pidof uhttpd && nft list table inet fw4 >/dev/null')
    fixture = file_command('/etc/openclash/config/pve.yaml', 'mode: rule',
                           'proxies: [{name: local, type: http, server: 127.0.0.1, port: 8080}]',
                           'proxy-groups: [{name: PVE, type: select, proxies: [DIRECT, local]}]',
                           'rules: ["MATCH,PVE"]')
    check(console, results, 'Local OpenClash boot profile',
          f'mkdir -p /etc/openclash/config && {fixture} && /etc/init.d/openclash enabled')
    check(console, results, 'Select synthetic OpenClash profile without changing the factory enable flag',
          'uci set openclash.config.config_path=/etc/openclash/config/pve.yaml && '
          'uci set openclash.config.china_ip_route=0 && uci set openclash.config.china_ip6_route=0 && '
          'uci set openclash.config.disable_udp_quic=0 && uci set openclash.config.delay_start=0 && '
          'uci commit openclash')
    check(console, results, 'Prepare saved configuration on disposable disk',
          'uci revert lucky; uci revert openlist; '
          'uci set network.lan.ipaddr=192.168.76.1 && uci set network.globals.ula_prefix=fd76:11:22::/48 && '
          'uci set system.@system[0].hostname=Preserved && uci set luci.main.mediaurlbase=/luci-static/bootstrap && '
          'uci commit && cp /rom/etc/uci-defaults/30_luci-theme-argon /etc/uci-defaults/ && sync')


def check_preserved_config(console, results):
    boot(console)
    check(console, results, 'Preserved LAN, hostname, theme and IPv6 ULA after cold boot',
          'test "$(uci get network.lan.ipaddr)" = 192.168.76.1 && '
          'test "$(uci get network.globals.ula_prefix)" = fd76:11:22::/48 && '
          'test "$(uci get system.@system[0].hostname)" = Preserved && '
          'test "$(uci get luci.main.mediaurlbase)" = /luci-static/bootstrap')


    check(console, results, 'Restored OpenClash enable flag and profile',
          'test "$(uci get openclash.config.enable)" = 1 && test -s /etc/openclash/config/pve.yaml')
    console.expect(r'br-lan: port [0-9]+\(eth0\) entered forwarding state',timeout=150)
    check(console, results, 'OpenClash init reached',
          'for n in $(seq 1 55); do test -s /tmp/openclash.log && exit 0; sleep 1; done; exit 1')
    check(console, results, 'OpenClash automatic core startup after cold boot',
          'for n in $(seq 1 58); do pidof clash && exit 0; sleep 1; done; '
          'grep -E "Step [0-9]|Error" /tmp/openclash.log | tail -12; exit 1')


def run_guest(image, serial_log, ovmf, exercise, *, disk=None, payload=None, no_reboot=False, accelerator='tcg', controller='virtio', duplicate=False, vault=None, browser_port=None, browser_ip=2):
    code = ovmf / 'OVMF_CODE_4M.fd'
    vars_image = ovmf / 'OVMF_VARS_4M.fd'
    if not code.exists():
        code, vars_image = ovmf / 'OVMF_CODE.fd', ovmf / 'OVMF_VARS.fd'
    fail_unless(code.is_file() and vars_image.is_file(), 'UEFI firmware files are unavailable')
    results = {}
    with tempfile.TemporaryDirectory(prefix='immortalwrt-qemu-') as temp:
        disk = disk or Path(temp) / 'guest.qcow2'
        variables = Path(temp) / 'vars.fd'
        if not disk.exists():
            run('qemu-img', 'create', '-f', 'qcow2', '-F', 'qcow2', '-b', image, disk, '2G')
        shutil.copyfile(vars_image, variables)
        boot_device = {
            'virtio': 'virtio-blk-pci,drive=disk,bootindex=1',
            'scsi': 'scsi-hd,bus=scsi0.0,drive=disk,bootindex=1',
            'sata': 'ide-hd,bus=ide.0,drive=disk,bootindex=1',
            'nvme': 'nvme,drive=disk,serial=PVE41,bootindex=1',
        }[controller]
        arguments = ['-machine', 'q35', '-accel', accelerator, '-cpu', 'host' if accelerator == 'kvm' else 'Haswell-noTSX', '-smp', '4', '-m', '2048',
                     '-display', 'none', '-vga', 'none', '-monitor', 'none', '-serial', 'stdio',
                     '-drive', f'if=pflash,format=raw,readonly=on,file={code}',
                     '-drive', f'if=pflash,format=raw,file={variables}',
                     '-drive', f'if=none,id=disk,format=qcow2,file={disk}',
                     '-device', boot_device,
                     '-device', 'virtio-serial-pci', '-chardev', 'socket,path=' + temp + '/ga.sock,server=on,wait=off,id=ga',
                     '-device', 'virtserialport,chardev=ga,name=org.qemu.guest_agent.0',
                     '-netdev', 'user,id=lan,restrict=on,ipv4=off,ipv6=on', '-device', 'virtio-net-pci,netdev=lan,mac=52:54:00:11:01:01,romfile=',
                     '-netdev', 'user,id=wan,restrict=on', '-device', 'igb,netdev=wan,mac=52:54:00:11:01:02,romfile=']
        if browser_port:
            lan=arguments.index('user,id=lan,restrict=on,ipv4=off,ipv6=on')
            arguments[lan]=('user,id=lan,restrict=on,net=10.10.10.0/24,host=10.10.10.253,'
                            f'hostfwd=tcp:127.0.0.1:{browser_port}-10.10.10.{browser_ip}:80')
        if controller=='scsi':
            arguments[0:0]=['-device','virtio-scsi-pci,id=scsi0']
        if vault:
            arguments += ['-drive', f'if=none,id=vault,format=raw,file={vault}',
                          '-device', 'virtio-blk-pci,drive=vault']
        if duplicate:
            arguments += ['-drive', f'if=none,id=clone,format=qcow2,file={image},readonly=on',
                          '-device', 'virtio-blk-pci,drive=clone']
        if no_reboot:
            arguments.append('-no-reboot')
        if payload is not None:
            source = Path(temp) / 'upgrade.raw'
            shutil.copyfile(payload, source)
            with source.open('ab') as stream:
                stream.truncate((payload.stat().st_size + 511) // 512 * 512)
            arguments += ['-drive', f'if=none,id=upgrade,format=raw,readonly=on,file={source}',
                          '-device', 'virtio-blk-pci,drive=upgrade']
        with serial_log.open('w') as serial:
            console = pexpect.spawn('qemu-system-x86_64', arguments, encoding='utf-8', codec_errors='replace')
            console.logfile_read = serial
            try:
                exercise(console, results)
                if exercise is smoke:
                    with socket.socket(socket.AF_UNIX) as agent:
                        agent.settimeout(8)
                        agent.connect(temp + '/ga.sock')
                        agent.sendall(b'{"execute":"guest-ping"}\n')
                        response = json.loads(agent.makefile().readline())
                        results['Guest Agent ping'] = 'pass' if response.get('return') == {} else 'fail'
                    console.sendline('poweroff')
                    console.expect(pexpect.EOF, timeout=180)
            except (OSError, ValueError) as error:
                results['Guest I/O'] = 'fail (' + str(error) + ')'
            except (pexpect.EOF, pexpect.TIMEOUT) as error:
                results['Console'] = f'fail ({type(error).__name__})'
                print(f'QEMU console ended or timed out after {len(results) - 1} checks', flush=True)
            finally:
                console.close(force=True)
    if exercise in (smoke, check_preserved_config) or serial_log.name == 'reference-after-upgrade-serial.log':
        text = serial_log.read_text(errors='replace')
        errors = re.findall(r'kmodloader: failed to open .*?\.ko|mount_root: failed to launch kmodloader', text)
        results['Module scan ' + serial_log.stem] = 'fail' if errors else 'pass'
    return results


def main():
    output = Path(sys.argv[1]).resolve()
    image, = output.glob('*squashfs-combined-efi.qcow2')
    ovmf = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('/usr/share/OVMF')
    with tempfile.TemporaryDirectory(prefix='immortalwrt-smoke-disk-') as temporary:
        disk = Path(temporary) / 'guest.qcow2'
        results = run_guest(image, output / 'qemu-serial.log', ovmf, smoke, disk=disk)
        if 'Console' not in results and results.get('Prepare saved configuration on disposable disk') == 'pass':
            results.update(run_guest(image, output / 'qemu-cold-boot-serial.log', ovmf,
                                     check_preserved_config, disk=disk))
    (output / 'qemu-results.json').write_text(json.dumps({
        'checks': results,
        'outside_test_scope': ['ISP PPPoE authentication and delegated prefix', 'physical I210 passthrough',
                               'real subscriptions and service data', 'old-image sysupgrade'],
    }, indent=2) + '\n')
    fail_unless(results and all(status == 'pass' for status in results.values()), 'QEMU smoke test failed')


if __name__ == '__main__':
    main()
