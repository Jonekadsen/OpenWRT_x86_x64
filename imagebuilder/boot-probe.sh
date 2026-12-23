#!/bin/sh
# Read-only diagnostic. Never source this into sysupgrade or write a device.
gpt_match() (
    uuid=$1
    mounted=$2
    case "$uuid" in ????????-????-????-????-????????????) ;; *) exit 1 ;; esac
    case "$uuid" in *[!0-9a-fA-F-]*) exit 1 ;; esac
    matches=$(blkid -c /dev/null -t "PARTUUID=$uuid" -o device) || exit 1
    [ "$matches" = "$mounted" ] && [ -n "$mounted" ]
)

probe_boot() (
    . /lib/functions.sh || exit 1
    root=$(cmdline_get_var root) || exit 1
    case "$root" in PARTUUID=*/PARTNROFF=*) exit 2 ;; PARTUUID=*) ;; *) exit 2 ;; esac
    dev=$(awk '$5 == "/rom" {print $3}' /proc/self/mountinfo)
    path=$(readlink -f "/sys/dev/block/$dev") || exit 1
    [ -f "$path/partition" ] && [ "$(cat "$path/partition")" = 2 ] || exit 1
    parent=${path%/*}
    [ -b "/dev/${parent##*/}" ] && [ -b "/dev/${path##*/}" ] || exit 1
    gpt_match "${root#PARTUUID=}" "/dev/${path##*/}"
)

if [ "${0##*/}" = boot-probe.sh ]; then
    probe_boot >/dev/null 2>&1
    case $? in
        0) echo 'PASS 根分区与唯一 GPT PARTUUID 匹配' ;;
        2) echo 'SKIP 非直接 GPT PARTUUID 启动' ;;
        *) echo 'FAIL 无法唯一匹配 /rom 与 GPT 根分区，请停止升级'; exit 1 ;;
    esac
fi
