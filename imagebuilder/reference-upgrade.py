#!/usr/bin/env python3
import importlib
import os
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pexpect
from fixture import database

from build import RELEASE, checksum, download, fail_unless, run

QEMU = importlib.import_module('qemu-smoke')
ORIGINAL_URL = ('https://github.com/DHDAXCW/OpenWRT_x86_x64/releases/download/'
                '2026%E5%B9%B402%E6%9C%8823%E6%97%A5/immortalwrt-x86-64-generic-squashfs-combined-efi.img.gz')
ORIGINAL_SHA256 = 'ceb353a277f306b8571ceb020ff6f0603d2beda81f688955481dc3e733ff5445'
ORIGINAL_REVISION = 'r0-06337b5'


def upgrade(console, results, candidate, digest):
    QEMU.boot(console)
    QEMU.check(console, results, 'Original configuration initialized',
               'for n in $(seq 1 45); do uci -q get system.@system[0] >/dev/null && '
               'uci -q get network.lan >/dev/null && uci -q get luci.main >/dev/null && exit 0; '
               'sleep 1; done; exit 1')
    fail_unless(results['Original configuration initialized'] == 'pass', 'Original configuration unavailable')
    QEMU.check(console, results, 'Original revision, target hash and sysupgrade preflight',
               f'head -c {candidate.stat().st_size} /dev/vdb >/tmp/candidate.img.gz && '
               f'echo "{digest}  /tmp/candidate.img.gz" | sha256sum -c && '
               f'grep -Fq {ORIGINAL_REVISION} /etc/openwrt_release && sysupgrade -T /tmp/candidate.img.gz')
    fail_unless(all(outcome == 'pass' for outcome in results.values()), 'Reference preflight failed')
    QEMU.check(console, results, 'Save synthetic LAN, hostname, theme and ULA',
               'uci set network.lan.ipaddr=192.168.76.1 && uci set network.globals.ula_prefix=fd76:11:22::/48 && '
               'uci set system.@system[0].hostname=Preserved && uci set luci.main.mediaurlbase=/luci-static/bootstrap && '
               'uci commit && sync')
    fail_unless(all(outcome == 'pass' for outcome in results.values()), 'Synthetic configuration could not be saved')
    QEMU.check(console, results, 'Archive synthetic service data',
               'mkdir -p /etc/config/lucky.daji /etc/openclash/custom /etc/openlist && '
               'for d in /etc/config/lucky.daji /etc/openclash/custom /etc/openlist; do '
               'echo migration-probe > "$d/fixture.txt" && echo "$d/" >> /etc/sysupgrade.conf || exit 1; done; '
               'echo "bindPort = 17000" > /etc/config/frps-test.toml && '
               'sysupgrade -l >/tmp/backup-list && grep -q lucky.daji/fixture.txt /tmp/backup-list')
    fail_unless(all(value == 'pass' for value in results.values()), 'Backup preflight failed')
    QEMU.check(console, results, 'Save existing Smart core and model markers',
               'mkdir -p /etc/openclash/core && echo preserved-core > /etc/openclash/core/clash_meta && '
               'echo preserved-model > /etc/openclash/Model.bin && '
               'uci set openclash.config.enable=0 && uci set openclash.config.smart_enable=1 && uci commit openclash && '
               'echo /etc/openclash/core/ >> /etc/sysupgrade.conf && echo /etc/openclash/Model.bin >> /etc/sysupgrade.conf')
    QEMU.check(console, results, 'Synthetic Lucky data set',
               'for n in $(seq 1 56); do echo "fixture-$n" > /etc/config/lucky.daji/data-$n || exit 1; done')
    encoded = database()
    for offset in range(0, len(encoded), 320):
        QEMU.check(console, results, f'SQLite backup chunk {offset}',
                   f'echo {encoded[offset:offset+320]} >> /tmp/fixture.b64')
    QEMU.check(console, results, 'Prepare consistent legacy SQLite fixture',
               'base64 -d /tmp/fixture.b64 | gzip -dc > /etc/openlist/data.db && sync')
    fail_unless(all(value == 'pass' for value in results.values()), 'Database transfer failed')
    # BusyBox cron consumes cron.update asynchronously. Back up only after
    # initial service startup, then verify the actual tar member before flashing.
    QEMU.check(console, results, 'Wait for busybox cron to consume transient updates',
               'for i in $(seq 1 50); do pidof crond >/dev/null && test ! -e /etc/crontabs/cron.update && '
               'sleep 2 && test ! -e /etc/crontabs/cron.update && exit 0; sleep 1; done; exit 1')
    QEMU.check(console, results, 'Verify Cron and SQLite in sysupgrade backup',
               'echo "17 4 * * 1 /bin/true # pve-test" >> /etc/crontabs/root && '
               'sysupgrade -b /tmp/backup-test.tar.gz && gzip -t /tmp/backup-test.tar.gz && tar -tzf /tmp/backup-test.tar.gz >/tmp/members && '
               'grep -q "etc/crontabs/root$" /tmp/members && grep -q "etc/openlist/data.db$" /tmp/members && '
               'test "$(grep -c "etc/config/lucky.daji/data-" /tmp/members)" = 56 && '
               '! grep -E "(cron.update|lib/modules/|overlay/)" /tmp/members')
    fail_unless(all(v == 'pass' for v in results.values()), 'Source backup check failed')
    # Reuse exactly the inspected backup. A second walk races transient cron.update.
    console.sendline('sysupgrade -f /tmp/backup-test.tar.gz /tmp/candidate.img.gz')
    outcome = console.expect([pexpect.EOF, 'Failed to create the configuration backup'], timeout=240)
    fail_unless(outcome == 0, 'Source firmware could not create backup')


def check_upgraded_guest(console, results):
    QEMU.boot(console)
    kernel = RELEASE['kernel'].split('~', 1)[0]
    QEMU.check(console, results, 'Boot the upgraded SquashFS in UEFI',
               f'test "$(uname -r)" = {kernel} && grep -Fq {RELEASE["revision"]} /etc/openwrt_release && '
               'test -d /sys/firmware/efi && grep -q " /rom squashfs " /proc/mounts')
    QEMU.check(console, results, 'First boot migration completed',
               'for n in $(seq 1 55); do test ! -e /etc/uci-defaults/zzzz-developer-core && '
               'ip addr show br-lan 2>/dev/null | grep -Fq 192.168.76.1 && exit 0; sleep 1; done; '
               'ls -l /etc/uci-defaults/; exit 1')
    QEMU.check(console, results, 'Retain LAN, hostname, theme and ULA through sysupgrade',
               'test "$(uci get network.lan.ipaddr)" = 192.168.76.1 && '
               'test "$(uci get network.globals.ula_prefix)" = fd76:11:22::/48 && '
               'test "$(uci get system.@system[0].hostname)" = Preserved && '
               'test "$(uci get luci.main.mediaurlbase)" = /luci-static/bootstrap')
    QEMU.check(console, results, 'Restored service files and FRPS validation',
               'for d in /etc/config/lucky.daji /etc/openclash/custom /etc/openlist; do '
               'grep -qx migration-probe "$d/fixture.txt" || exit 1; done; '
               'frps verify -c /etc/config/frps-test.toml')
    QEMU.check(console, results, 'Preserve disabled OpenClash UCI flag',
               'test "$(uci get openclash.config.enable)" = 0 && ! pidof clash')
    QEMU.check(console, results, 'Developer Alpha active and previous files backed up',
               'test "$(uci get openclash.config.smart_enable)" = 0 && '
               'test "$(uci get openclash.config.release_branch)" = dev && '
               'test "$(uci get openclash.config.core_version)" = linux-amd64-v3 && '
               'grep -qx preserved-core /etc/openclash/previous.*/clash_meta && '
               'grep -qx preserved-model /etc/openclash/previous.*/Model.bin && '
               '/etc/openclash/core/clash_meta -v | grep -F "Meta alpha-g"')
    for action in ['start', 'restart']:
        QEMU.check(console, results, 'OpenList TLS and HTTP ' + action,
                   'uci set openlist.@openlist[0].enabled=1 && '
                   'test "$(uci get openlist.@openlist[0].tls_insecure_skip_verify)" = 0 && '
                   f'/etc/init.d/openlist {action} || exit 1; '
                   'for n in $(seq 1 45); do curl -fsS -m 1 http://127.0.0.1:5244/ >/dev/null && break; sleep 1; done; '
                   'curl -fsS -m 3 http://127.0.0.1:5244/ >/dev/null')
        QEMU.check(console, results, 'OpenList SQLite integrity and records ' + action,
                   'test "$(sqlite3 /etc/openlist/data.db "pragma integrity_check; select username from x_users where id=81; '
                   'select mount_path from x_storages where id in (81,82) order by id;" | xargs)" = "ok migration_fixture /migration-fixture /migration-second"')
    QEMU.check(console, results, 'All 56 synthetic Lucky files retained',
               'for n in $(seq 1 56); do grep -Fxq "fixture-$n" /etc/config/lucky.daji/data-$n || exit 1; done')
    QEMU.check(console, results, 'Restored Cron task',
               'grep -Fq "/bin/true # pve-test" /etc/crontabs/root')
    QEMU.module_checks(console, results)
    QEMU.check(console, results, 'Core services in the upgraded APK database',
               'for pkg in upstream-luci-app-openclash lucky upstream-openlist luci-app-upstream upstream-set-adguardhome upstream-set-lucky upstream-set-openlist frps; do apk info -e "$pkg" || exit 1; done')


def main():
    output = Path(sys.argv[1]).resolve()
    ovmf = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('/usr/share/OVMF')
    candidate, = output.glob('*squashfs-combined-efi.img.gz')
    digest = checksum(candidate)
    accel = 'kvm' if os.access('/dev/kvm', os.R_OK | os.W_OK) else 'tcg'
    print('Reference upgrade accelerator', accel, flush=True)
    with tempfile.TemporaryDirectory(prefix='immortalwrt-reference-') as temporary:
        work = Path(temporary)
        if len(sys.argv) > 3:
            original = Path(sys.argv[3])
            fail_unless(checksum(original) == ORIGINAL_SHA256, 'Reference digest mismatch')
        else:
            original = download(ORIGINAL_URL, work / 'original.img.gz', ORIGINAL_SHA256)
        raw = work / 'original.img'
        with raw.open('wb') as disk:
            decoded = subprocess.run(['gzip', '-dc', original], stdout=disk, stderr=subprocess.PIPE, text=True)
        # This checked release asset has firmware metadata after the gzip member.
        fail_unless(decoded.returncode == 0 or (decoded.returncode == 2 and
                    'decompression OK, trailing garbage ignored' in decoded.stderr), decoded.stderr)
        reference = work / 'original.qcow2'
        run('qemu-img', 'convert', '-f', 'raw', '-O', 'qcow2', raw, reference)
        raw.unlink()
        disk = work / 'guest.qcow2'
        results = QEMU.run_guest(reference, output / 'reference-upgrade-serial.log', ovmf,
                                 lambda console, checks: upgrade(console, checks, candidate, digest),
                                 accelerator=accel, disk=disk, payload=candidate, no_reboot=True)
        if results and all(status == 'pass' for status in results.values()):
            results.update(QEMU.run_guest(reference, output / 'reference-after-upgrade-serial.log', ovmf,
                                          check_upgraded_guest, accelerator=accel, disk=disk))
    (output / 'reference-upgrade.json').write_text(json.dumps({
        'accelerator': accel,
        'original_release_revision': ORIGINAL_REVISION,
        'target_sha256': digest,
        'checks': results,
    }, indent=2) + '\n')
    fail_unless(results and all(status == 'pass' for status in results.values()), 'Reference sysupgrade test failed')


if __name__ == '__main__':
    main()
