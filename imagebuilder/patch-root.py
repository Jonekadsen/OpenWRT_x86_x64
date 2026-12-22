"""Apply narrow, checked patches to the assembled, signed-package root."""
from pathlib import Path
import hashlib
import sys

root = Path(sys.argv[1])
def patch(name, old, new):
    p = root / name
    s = p.read_text()
    if s.count(old) != 1:
        raise ValueError(f'Upstream changed: {name}: {old}')
    p.write_text(s.replace(old, new))

css = 'www/luci-static/resources/openclash/css/oc-client.css'
html = 'usr/lib/lua/luci/view/openclash/status.htm'
for name, expected in [(css,'05aadf354ef2dd8ea945dfe163f87efde7cdfc56b430c892bb40c1ab3f8d8439'),
                       (html,'d97e6295647f1e66a6873b2fc432a624bf7b0577aaa60fe1ab49dea6d2776e99')]:
    if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:
        raise ValueError('Review OpenClash UI before patching '+name)
with (root/css).open('a') as f:
    f.write(Path(__file__).with_name('openclash-center.css').read_text())

patch('sbin/sysupgrade','[ $TEST -eq 1 ] || create_backup_archive "$CONF_TAR" || exit',
      '''if [ "$TEST" != 1 ]; then
        /usr/sbin/pve-backup --stop-services || exit 1
        cp /tmp/pve-upgrade/config.tgz "$CONF_TAR" || exit 1
    fi''')
patch('sbin/sysupgrade','install_bin /sbin/upgraded','''if [ "$SAVE_CONFIG" = 1 ]; then
    gzip -t "$IMAGE" || exit 1
    gzip -dc "$IMAGE" | { head -c 33816576; cat >/dev/null; } | strings | grep -F PVE42-TRANSFER-V1-FAT10 >/dev/null || {
        echo "Unsupported target backup protocol" >&2
        exit 1
    }
    [ "$(wc -c <"$CONF_TAR")" -le 8388608 ] &&
        gzip -t "$CONF_TAR" && tar -tzf "$CONF_TAR" >/tmp/pve-check &&
        test -s /tmp/pve-check && sha256sum "$CONF_TAR" || exit 1
    if grep -Eq '(^/|(^|/)\\.\\.(/|$))' /tmp/pve-check; then exit 1; fi
    if grep -Fxq etc/pve-transfer /tmp/pve-check; then
        cmp -s /tmp/pve-upgrade/config.tgz "$CONF_TAR" || exit 1
    fi
    [ "$(gzip -dc "$CONF_TAR" | wc -c)" -le 536870912 ] || exit 1
    if [ -n "$CONF_IMAGE" ]; then cmp -s "$CONF_IMAGE" "$CONF_TAR" || exit 1; fi
fi
install_bin /sbin/upgraded''')
patch('lib/upgrade/platform.sh','platform_copy_config() {', """pve_transfer_stop() {
    echo 'PVE STOP: EFI transfer failed' >/dev/console
    while :; do sleep 60; done
}

platform_copy_config() {
    export_partdevice pve_efi 1 || pve_transfer_stop""")
patch('lib/upgrade/platform.sh','mount -t $parttype -o rw,noatime "/dev/$partdev" /mnt\n\t\tcp -af "$UPGRADE_BACKUP"',
      'mount -t $parttype -o rw,noatime "/dev/$partdev" /mnt || pve_transfer_stop\n\t\tcp -af "$UPGRADE_BACKUP"')
patch('lib/upgrade/platform.sh','cp -af "$UPGRADE_BACKUP" "/mnt/$BACKUP_FILE"',
      '''cp "$UPGRADE_BACKUP" "/mnt/$BACKUP_FILE.new" &&
            sync && cmp -s "$UPGRADE_BACKUP" "/mnt/$BACKUP_FILE.new" &&
            mv "/mnt/$BACKUP_FILE.new" "/mnt/$BACKUP_FILE" && sync || {
                echo "PVE STOP: configuration transfer failed" >/dev/console
                while :; do sleep 60; done
            }''')
patch('lib/upgrade/platform.sh',"RAMFS_COPY_BIN='grub-bios-setup'","RAMFS_COPY_BIN='grub-bios-setup cmp'")
patch('lib/preinit/79_move_config','mv -f "/boot/$BACKUP_FILE" /','/usr/sbin/pve-restore || pve_restore_stop')
patch('lib/preinit/79_move_config','mount --bind /boot/boot /boot',': # bind after extraction')
patch('lib/preinit/79_move_config','move_config() {','''pve_restore_stop() {
    echo 'PVE STOP: configuration restore incomplete' >/dev/console
    while :; do sleep 60; done
}
move_config() {''')
patch('lib/preinit/79_move_config','mount -t $parttype -o rw,noatime "/dev/$partdev" /boot',
      'mount -t $parttype -o rw,noatime "/dev/$partdev" /boot || pve_restore_stop')
patch('lib/preinit/80_mount_root','[ -f /sysupgrade.tgz ] && tar xzf /sysupgrade.tgz',
      'if [ -f /sysupgrade.tgz ]; then tar xzf /sysupgrade.tgz || pve_restore_stop; fi')
patch('lib/preinit/80_mount_root','\t\tsync\n\t}', '''        sync
        if [ -f /boot/boot/pve.restore ]; then
            rm /sysupgrade.tgz && touch /sysupgrade.tgz || pve_restore_stop
            if [ -d /tmp/pve-read ]; then umount /tmp/pve-read || pve_restore_stop; fi
            rm /boot/sysupgrade.tgz && sync && rm /boot/boot/pve.restore && sync || pve_restore_stop
        fi
    }
    mount --bind /boot/boot /boot || pve_restore_stop''')
