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
    for pkg in luci-i18n-attendedsysupgrade-zh-cn luci-app-openclash lucky openlist frps samba4-server netdata coremark luci-app-ramfree luci-app-advanced-reboot dnsmasq-full qemu-ga; do
        check "$pkg" apk info -e "$pkg"
    done
    for pkg in haproxy ddns-scripts luci-app-homeproxy luci-app-passwall containerd modemmanager luci-proto-modemmanager wireguard-tools kmod-wireguard luci-proto-wireguard unetd; do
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
check OpenClash进程 pidof clash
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
