#!/bin/sh
# 只输出固定标签和检测结果，禁止回显 UCI 值、日志、地址及凭据。
check() {
    label=$1
    shift
    if "$@" >/dev/null 2>&1; then
        printf 'PASS %s\n' "$label"
    else
        printf 'FAIL %s\n' "$label"
    fi
}
echo '克隆机只读验收报告'
if ip -4 addr show br-lan 2>/dev/null | grep -Fq '10.10.10.2/24'; then
    echo 'PASS 新装 LAN 地址与掩码'
else
    echo 'MANUAL 请核对保留的自定义 LAN 地址和掩码'
fi
check UEFI test -d /sys/firmware/efi
check SquashFS grep -q ' /rom squashfs ' /proc/mounts
check 内核版本 test "$(uname -r)" = 6.12.103
for mapping in eth0:virtio_net eth1:igb; do
    driver=$(readlink -f "/sys/class/net/${mapping%:*}/device/driver")
    check "$mapping" test "${driver##*/}" = "${mapping#*:}"
done
for family in 4 6; do
    check "IPv$family 默认路由" sh -c "ip -$family route show default | grep -q default"
done
check PPPoE test "$(uci -q get network.wan.proto)" = pppoe
check IPv6前缀 sh -c 'ubus call network.interface dump | jsonfilter -e "@.interface[*][\"ipv6-prefix\"][*].address" | grep -q .'
check 防火墙 nft list table inet fw4
check TUN test -c /dev/net/tun
if command -v apk >/dev/null; then
    for pkg in luci-i18n-attendedsysupgrade-zh-cn upstream-luci-app-openclash lucky upstream-openlist luci-app-upstream upstream-set-adguardhome upstream-set-lucky upstream-set-openlist frps samba4-server netdata coremark luci-app-ramfree luci-app-autoreboot dnsmasq-full qemu-ga; do
        check "$pkg" apk info -e "$pkg"
    done
    for pkg in luci-app-advanced-reboot luci-i18n-advanced-reboot-zh-cn haproxy ddns-scripts luci-app-homeproxy luci-app-passwall containerd modemmanager luci-proto-modemmanager wireguard-tools kmod-wireguard luci-proto-wireguard unetd; do
        if apk info -e "$pkg" >/dev/null 2>&1; then
            echo "FAIL 仍安装 $pkg"
        else
            echo "PASS 未安装 $pkg"
        fi
    done
else
    echo 'SKIP 当前环境无 APK'
fi
for service in dnsmasq dropbear uhttpd lucky openlist frps smbd netdata; do
    if [ -x "/etc/init.d/$service" ] && "/etc/init.d/$service" enabled >/dev/null 2>&1; then
        check "$service 进程" pidof "$service"
    else
        echo "SKIP $service 未启用或由其他服务管理"
    fi
done
echo 'MANUAL 核实 I210 直通、拨号重连、IPv6 下游委派、代理订阅与 Alpha 核心、域名证书、存储读写、外部 FRPC、DDNS、共享权限和回滚盘启动'
if [ "$(uci -q get openclash.config.smart_enable)" = 1 ] || [ "$(uci -q get openclash.config.core_type)" = Smart ]; then
    echo 'FAIL 旧 Smart 开关仍启用，检查迁移状态'
else
    echo 'MANUAL 检查订阅与覆写中是否另有 smart 策略组'
fi
check F2FS grep -q ' /overlay f2fs ' /proc/mounts
check QEMU代理 pidof qemu-ga
check QEMU通道 test -c /dev/virtio-ports/org.qemu.guest_agent.0
check OpenClash自启 /etc/init.d/openclash enabled
check OpenClash已配置 test "$(uci -q get openclash.config.enable)" = 1
if [ ! -s "$(uci -q get openclash.config.config_path)" ] && ! pidof clash >/dev/null; then
    echo 'SKIP OpenClash 暂无选定的本地配置，检查订阅是否就绪'
else
    check OpenClash进程 pidof clash
fi
check Cron pidof crond
check 升级目标识别 sh -c '. /lib/functions.sh && . /lib/upgrade/common.sh &&
    export_bootdevice && export_partdevice disk 0 && export_partdevice root 2 &&
    test -b "/dev/$disk" && test -b "/dev/$root"'
if command -v logread >/dev/null; then
    if logread 2>/dev/null | grep -Eq 'kmodloader: failed to open .*\.ko|mount_root: failed to launch kmodloader'; then
        echo 'FAIL 日志存在模块加载错误'
    elif logread 2>/dev/null | grep -q 'kmodloader: loading kernel modules'; then
        echo 'PASS 当前可见日志未发现模块加载错误'
    else
        echo 'SKIP 早期启动日志不完整，请检查 PVE 串口记录'
    fi
fi
for item in ddns passwall passwall_server mosdns nikki; do
    if [ -e "/etc/config/$item" ] || [ -d "/etc/$item" ]; then
        echo "MANUAL 检查历史配置 $item"
    fi
done
echo 'MANUAL 比较 Lucky 界面与 APK 版本。确认 OpenList 历史存储、数据库备份和实际文件可读'

# Compare with the deployment snapshot without printing user paths or UCI values.
check I210模块 test -d /sys/module/igb
check Fullcone apk info -e kmod-nft-fullcone
check TProxy apk info -e kmod-nft-tproxy
check RAMFree中文 apk info -e luci-i18n-ramfree-zh-cn
check 定时重启中文 apk info -e luci-i18n-autoreboot-zh-cn
check 定时重启 apk info -e luci-app-autoreboot
for mod in e1000e i40e igc mlx4_core mlx4_en mlx5_core r8101 r8125 r8126 r8168 tg3 mt76 snd wireguard vxlan; do
    if [ ! -d /rom/lib/modules ] || ! command -v lsmod >/dev/null; then
        echo 'SKIP 缺少 ROM 或 lsmod'
        break
    fi
    if [ -d "/sys/module/$mod" ] || lsmod | grep -q "^$mod " ||
        find /rom/lib/modules -name "$mod.ko*" | grep -q .; then
        echo "FAIL 冗余驱动 $mod 存在于 ROM 或内核"
    else
        echo "PASS 无冗余驱动 $mod"
    fi
done
if [ ! -d /overlay/upper ]; then
    echo 'SKIP 无法访问 Overlay 上层'
elif [ -d /overlay/upper/lib/modules ] && find /overlay/upper/lib/modules -type c | grep -q .; then
    echo 'FAIL 模块上层存在字符设备，检查 Whiteout'
else
    echo 'PASS 未发现模块 Whiteout'
fi
if [ -r /lib/apk/db/installed ]; then
    awk '/^P:/{n++} /^P:kmod-/{k++} /^I:/{size+=substr($0,3)}
         END{printf "%s APK %d 项，kmod %d 项，登记 %.1f MiB（实机基准 569、249、413.9）\n",
             (n==569 && k==249?"PASS":"MANUAL"),n,k,size/1048576}' /lib/apk/db/installed
fi
if [ -x /usr/bin/lucky ] && command -v apk >/dev/null; then
    if apk info -e 'lucky=3.10.0-r1' >/dev/null 2>&1 &&
        echo '739e20a5c08a96707c8a13d0c9e3e2579c0be3e8ac8772f4971943eb5f730bce  /usr/bin/lucky' | sha256sum -c >/dev/null 2>&1; then
        echo 'PASS Lucky 登记和 Phase 4 官方二进制一致'
    else
        echo 'MANUAL Lucky 已自更新或版本与候选不同，检查界面和 APK'
    fi
fi
if command -v sysupgrade >/dev/null && saved=$(sysupgrade -l 2>/dev/null); then
    for dir in /etc/openlist /etc/config/lucky.daji; do
        if [ ! -d "$dir" ]; then echo 'SKIP 未使用默认数据目录'; continue; fi
        find "$dir" -type f 2>/dev/null | (
            total=0
            missing=0
            while IFS= read -r path; do
                total=$((total+1))
                printf '%s\n' "$saved" | grep -Fxq "$path" || missing=$((missing+1))
            done
            label=PASS
            [ "$total" -gt 0 ] || label=SKIP
            [ "$missing" -eq 0 ] || label=FAIL
            echo "$label $dir 共 $total 个文件，备份遗漏 $missing 个"
        )
    done
    unset saved
else
    echo 'SKIP 无法读取 sysupgrade 备份清单'
fi
if [ -f /etc/openlist/data.db ] && command -v sqlite3 >/dev/null; then
    check SQLite只读完整性 sh -c 'test "$(sqlite3 -readonly /etc/openlist/data.db "PRAGMA integrity_check;")" = ok'
    check 两项存储记录 sh -c 'test "$(sqlite3 -readonly /etc/openlist/data.db "SELECT count(*) FROM x_storages;")" -ge 2'
    echo 'MANUAL 在 OpenList 中分别验证两项存储，勿公开授权信息'
else
    echo 'SKIP 未找到默认 OpenList 数据库或 SQLite'
fi

if command -v pve-disk >/dev/null; then
    check 'GPT 双表、根分区归属及 F2FS loop 映射' pve-disk --dry-run
    check '无活动迁移票据及临时事务' sh -c '
        for file in /boot/pve.busy* /boot/pve.restore* /etc/pve-transfer; do
            if [ -e "$file" ]; then exit 1; fi
        done
        test "$(readlink /overlay/.fs_state)" = 2'
    check '系统启动分区为 512 MiB' sh -c '
        dev=$(awk '"'"'$2=="/boot" && $3=="vfat" {print $1}'"'"' /proc/mounts)
        test -b "$dev" && test "$(cat /sys/class/block/${dev##*/}/size)" = 1048576'
    if blkid -c /dev/null -t LABEL=PVE-XFER -o device 2>/dev/null | grep -q .; then
        echo 'MANUAL 迁移盘仍在，完成业务复验后正常关机再分离'
    else
        echo 'MANUAL 核对 PVE 硬件列表并复验单盘冷启动，保留 EFI Disk'
    fi
    check '磁盘工具齐备' sh -c 'command -v fsck.f2fs && command -v resize.f2fs && command -v losetup'
    check '无待执行的分区写入' sh -c 'pve-disk plan | grep -q "write=0"'
    check 'Overlay 实际可读写挂载' awk '$2=="/overlay" && $3=="f2fs" && $4~/^rw,/ {ok=1} END{exit !ok}' /proc/mounts
    echo 'MANUAL 记录 df -k /overlay，核对 PVE 磁盘容量和扩盘前后的数据摘要。离线 fsck 仅在未挂载时运行。'
else
    echo 'SKIP 当前固件无 Phase 4.1 磁盘管理工具'
fi
check 'Overlay 初始化已完成' test "$(readlink /overlay/.fs_state)" = 2
