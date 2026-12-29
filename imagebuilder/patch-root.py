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

patch('sbin/sysupgrade','if [ -n "$CONF_IMAGE" ]; then','''if [ "$TEST" != 1 ]; then
    pve-disk plan || exit 1
    for f in /boot/pve.busy /boot/pve.busy.new /boot/pve.restore /boot/pve.restore.new; do
        [ ! -e "$f" ] || exit 1
    done
    PVE_DIGEST="$(sha256sum "$IMAGE")" || exit 1
    gzip -t "$IMAGE" || exit 1
    PVE_FREE="$(gzip -dc "$IMAGE" | pve-gpt candidate)" || exit 1
    echo "Verified target FAT free=$PVE_FREE $PVE_DIGEST"
fi
if [ -n "$CONF_IMAGE" ]; then''')
patch('sbin/sysupgrade','[ $TEST -eq 1 ] || create_backup_archive "$CONF_TAR" || exit',
      '''if [ "$TEST" != 1 ]; then
        /usr/sbin/pve-backup --stop-services || exit 1
        mv /tmp/pve-upgrade/config.tgz "$CONF_TAR" || exit 1
    fi''')
patch('sbin/sysupgrade','install_bin /sbin/upgraded','''echo "$PVE_DIGEST" | sha256sum -c || exit 1
if [ "$SAVE_CONFIG" = 1 ]; then
    [ "$(wc -c <"$CONF_TAR")" -le $((PVE_FREE-16777216)) ] &&
        gzip -t "$CONF_TAR" && tar -tzf "$CONF_TAR" >/tmp/pve-check &&
        test -s /tmp/pve-check && sha256sum "$CONF_TAR" || exit 1
    if grep -Eq '(^/|(^|/)\\.\\.(/|$))' /tmp/pve-check; then exit 1; fi
    if [ -n "$CONF_IMAGE" ] && grep -Fxq etc/pve-transfer /tmp/pve-check; then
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

# get_image_dd filters stderr with grep; its exit status cannot certify the disk.
patch('lib/upgrade/platform.sh',"RAMFS_COPY_BIN='grub-bios-setup cmp'",
      "RAMFS_COPY_BIN='grub-bios-setup cmp /usr/sbin/pve-gpt'")
whole='get_image_dd "$1" of="/dev/$diskdev" bs=4096 conv=fsync'
patch('lib/upgrade/platform.sh',whole,whole+'''
        get_image "$1" | /usr/sbin/pve-gpt verify-full "/dev/$diskdev" || pve_transfer_stop''')
patch('lib/upgrade/platform.sh','done < /tmp/partmap.image','''done < /tmp/partmap.image
    get_image "$1" | /usr/sbin/pve-gpt verify-parts "/dev/$diskdev" || pve_transfer_stop''')
patch('lib/upgrade/platform.sh','v "Unable to find partition $part device, skipped."','pve_transfer_stop')
patch('lib/upgrade/platform.sh','partx -a - "/dev/$diskdev"','partx -a - "/dev/$diskdev" || pve_transfer_stop')

# The pinned rpcd file.exec kills the sysupgrade process after the shipped
# 30 s. Use rpcd's supported finite timeout. Leave custom UCI values alone.
patch('etc/init.d/rpcd','local timeout=$(uci -q get rpcd.@rpcd[0].timeout)',
      '''local timeout=$(uci -q get rpcd.@rpcd[0].timeout)
    if [ "$timeout" = 30 ]; then timeout=240; fi''')

# ImageBuilder resolves exact APK versions. Keep only transaction roots on the device.
from firmware_plugins import REQUIRED, SETS, REPLACE
import re
world=root/'etc/apk/world'
lines=world.read_text().splitlines()
names={re.split('[=<>~@]',line,1)[0] for line in lines}
if not REQUIRED <= names or names & REPLACE.keys():
    raise ValueError('Incomplete firmware suite in APK world')
keep=[v for v in lines if re.split('[=<>~@]',v,1)[0] not in REQUIRED | {'lucky'}]
world.write_text('\n'.join(sorted(keep+list(SETS)+['upstream-luci-app-openclash','luci-app-upstream']))+'\n')
