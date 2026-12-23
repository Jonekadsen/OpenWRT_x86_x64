# Phase 4.3 软件包审核

实机验收镜像共 569 包，249 kmod，25 LuCI 应用。对比 Phase 4.2，OpenClash 0.48.024 → 0.48.025，Netdata 1.38.1-r3 → 1.38.1-r4，保留 Lucky 3.10.0-r1 官方 Beta 及 OpenList 4.2.10-r1。无居中补丁。相对最初 786 包基线，新增 31、移除 248、升级 483、翻译版本格式变化 2、真实降级 0、关键缺失 0。正式版逐项差异以同版 manifest 和 migration-diff.md 为准。

---

# PVE 软件包差异

## Phase 4.2 与 GPT Hotfix

[最终 manifest](pve/phase42/immortalwrt-25.12.2-x86-64-generic.manifest) 与上一候选逐字节相同。新增、删除、升级、降级均为零。569 个包、249 个 kmod、25 个 LuCI 应用，APK 登记体积 448469035 字节。IMG.GZ 168848046 字节。升级脚本及 CSS 通过镜像构建钩子加入，APK 登记体积不体现这些差异。

## Phase 4.1 最终候选与上一版

[本轮 manifest](pve/phase41-final.manifest) 与 [上一版产物](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50734626119/artifacts/17412111033) 对比，571 → 569 包，249 个 kmod 不变，LuCI 应用 26 → 25。

| 移除项 | 旧版本 | 影响 |
|---|---|---|
| luci-app-advanced-reboot | 1.1.2-r6 | 移除高级重启菜单和脚本，保留定时重启 |
| luci-i18n-advanced-reboot-zh-cn | 26.339.72443~397a3fe | 同步移除该菜单的中文翻译 |

其余包名和版本完全一致。OpenClash 启动保护使登记体积增加 469 字节，整套 APK 登记体积净减 60154 字节。CoreMark、RAMFree、定时重启和后两者的中文包均保留。已检查实际 SquashFS 文件树。

原始 786 包基线、历史 OWUT 请求及旧体积记录只供对照，不用作本轮安装清单。当前安装与验收依据为 pve/world、pve/runtime.manifest 和 package-policy.json。

## 历史基准

[Phase 3 原始运行](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50582363743) 的镜像 SHA256 实算为 `7f44d0bf798e17ae8f6d3053576877eb21dbf33e7572cb75ee5475ab0d03882b`。从该镜像只读分区提取 APK installed 和 world，逐项核对构建 manifest。

| 项目 | 结果 |
|---|---|
| 原始 manifest、只读 APK 数据库、导出 ROM 包名 | 均为 740 项，包名一致。用户记录 741 未在该产物复现 |
| 精简系统 | 569 个唯一包名，568 项与 ROM 同名同版本 |
| 新增 | `luci-i18n-attendedsysupgrade-zh-cn` 26.339.72443~397a3fe |
| 移除 | 172 项，其中 97 项曾在原始 world，75 项为非显式依赖 |
| world | 原始 407 项，精简后 319 项。对版本、摘要约束仅提取包名，由签名源和插件锁重新解析 |
| 虚拟包 | 原 ROM 内 nftables-json 提供 nftables，luci-theme-argon 提供 luci-app-argon-config |

原始导出没有卸载命令历史。下表依据旧 world 和旧 APK 的直接依赖字段区分显式选择与可能被自动清理的依赖，不能证明每条删除命令。反向引用只列移除集合内直接按名称引用的包。

应用运行版本另计。Lucky 原 ROM 和当前登记均为 3.8.1-r1，用户报告运行 3.10.0。Mihomo 不单独登记，实际 Alpha 与当前锁存在差异。候选改用签名 Lucky 3.10.0-r1（Beta）。OpenList 登记 4.2.10-r1，用户已确认两个存储与 SQLite 重启正常。生产基准含 249 个 kmod，APK 登记 413.9 MiB。被卸载后仍曾驻留的 11 个驱动见 [启动分析](PHASE4.md)。

## 移除明细

| 原包 | 原版本 | 原 world | 同时移除的直接引用方 |
|---|---|---|---|
| `alsa-lib` | 1.2.11-r1 | 依赖 | alsa-utils, libffmpeg-full, shairport-sync-openssl |
| `alsa-ucm-conf` | 1.2.11-r1 | 依赖 | alsa-utils |
| `alsa-utils` | 1.2.11-r1 | 依赖 | luci-app-airplay2 |
| `batctl-default` | 2025.4-r4 | 依赖 | — |
| `bnx2-firmware` | 20261019-r3 | 依赖 | kmod-bnx2 |
| `chat` | 2.5.2-r5 | 依赖 | comgt |
| `chinadns-ng` | 2025.08.09-r1 | 依赖 | luci-app-passwall |
| `comgt` | 0.32-r36 | 显式 | luci-proto-3g |
| `containerd` | 2.2.5-r1 | 显式 | — |
| `ddns-scripts` | 2.8.7-r1 | 依赖 | ddns-scripts-cloudflare, ddns-scripts-cnkuai, ddns-scripts-digitalocean, ddns-scripts-freedns, ddns-scripts-gandi, ddns-scripts-gcp, ddns-scripts-godaddy, ddns-scripts-huaweicloud, ddns-scripts-luadns, ddns-scripts-noip, ddns-scripts-ns1, ddns-scripts-nsupdate, ddns-scripts-one, ddns-scripts-pdns, ddns-scripts-porkbun, ddns-scripts-route53, ddns-scripts-transip, ddns-scripts-utils, luci-app-ddns |
| `ddns-scripts-cloudflare` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-cnkuai` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-digitalocean` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-freedns` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-gandi` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-gcp` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-godaddy` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-huaweicloud` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-luadns` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-noip` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-ns1` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-nsupdate` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-one` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-pdns` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-porkbun` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-route53` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-services` | 2.8.7-r1 | 依赖 | ddns-scripts |
| `ddns-scripts-transip` | 2.8.7-r1 | 显式 | — |
| `ddns-scripts-utils` | 2.8.7-r1 | 显式 | — |
| `dns2socks` | 2.1-r2 | 依赖 | luci-app-passwall |
| `fdk-aac` | 2.0.1-r5 | 依赖 | libffmpeg-full |
| `geoview` | 0.2.9-r1 | 依赖 | luci-app-passwall |
| `giflib-utils` | 5.2.2-r2 | 依赖 | ddns-scripts-cnkuai |
| `haproxy` | 3.2.28-r1 | 依赖 | luci-app-passwall |
| `hostapd-common` | 2025.08.26~ca266cc2-r9 | 依赖 | kmod-mac80211 |
| `i915-firmware-dmc` | 20261019-r3 | 显式 | kmod-drm-i915 |
| `ipt2socks` | 1.1.4-r2 | 依赖 | luci-app-passwall |
| `iw` | 6.17-r1 | 依赖 | kmod-cfg80211 |
| `kmod-8139cp` | 6.12.103-r1 | 显式 | — |
| `kmod-8139too` | 6.12.103-r1 | 显式 | — |
| `kmod-amazon-ena` | 6.12.103-r1 | 显式 | — |
| `kmod-amd-xgbe` | 6.12.103-r1 | 显式 | — |
| `kmod-batman-adv` | 6.12.103.2025.4-r7 | 显式 | — |
| `kmod-bnx2` | 6.12.103-r1 | 显式 | — |
| `kmod-cfg80211` | 6.12.103.6.18.39-r1 | 依赖 | kmod-batman-adv, kmod-mac80211 |
| `kmod-drm` | 6.12.103-r1 | 显式 | kmod-drm-buddy, kmod-drm-exec, kmod-drm-kms-helper, kmod-drm-suballoc-helper, kmod-drm-ttm |
| `kmod-drm-buddy` | 6.12.103-r1 | 显式 | kmod-drm-i915 |
| `kmod-drm-display-helper` | 6.12.103-r1 | 显式 | kmod-drm-i915 |
| `kmod-drm-exec` | 6.12.103-r1 | 显式 | kmod-drm-i915 |
| `kmod-drm-i915` | 6.12.103-r1 | 显式 | — |
| `kmod-drm-kms-helper` | 6.12.103-r1 | 依赖 | kmod-drm-display-helper, kmod-drm-i915, kmod-drm-ttm-helper |
| `kmod-drm-suballoc-helper` | 6.12.103-r1 | 显式 | kmod-drm-i915 |
| `kmod-drm-ttm` | 6.12.103-r1 | 显式 | kmod-drm-i915, kmod-drm-ttm-helper |
| `kmod-drm-ttm-helper` | 6.12.103-r1 | 显式 | kmod-drm-i915 |
| `kmod-dwmac-intel` | 6.12.103-r1 | 显式 | — |
| `kmod-e1000` | 6.12.103-r1 | 显式 | — |
| `kmod-e1000e` | 6.12.103-r1 | 显式 | — |
| `kmod-forcedeth` | 6.12.103-r1 | 显式 | — |
| `kmod-i40e` | 6.12.103-r1 | 显式 | — |
| `kmod-igbvf` | 6.12.103-r1 | 显式 | — |
| `kmod-igc` | 6.12.103-r1 | 显式 | — |
| `kmod-iptunnel` | 6.12.103-r1 | 依赖 | kmod-vxlan |
| `kmod-ixgbe` | 6.12.103-r1 | 显式 | kmod-ixgbevf |
| `kmod-ixgbevf` | 6.12.103-r1 | 显式 | — |
| `kmod-libeth` | 6.12.103-r1 | 依赖 | kmod-libie |
| `kmod-libie` | 6.12.103-r1 | 依赖 | kmod-i40e |
| `kmod-mac80211` | 6.12.103.6.18.39-r1 | 显式 | kmod-mt76-connac, kmod-mt76-core, kmod-mt7915e, kmod-mt7916-firmware |
| `kmod-mdio` | 6.12.103-r1 | 依赖 | kmod-ixgbe, kmod-sfc |
| `kmod-media-controller` | 6.12.103-r1 | 依赖 | kmod-usb-audio |
| `kmod-mlx4-core` | 6.12.103-r1 | 显式 | — |
| `kmod-mlx5-core` | 6.12.103-r1 | 显式 | — |
| `kmod-mlxfw` | 6.12.103-r1 | 依赖 | kmod-mlx5-core |
| `kmod-mt76-connac` | 6.12.103.2026.03.19~39c960c3-r2 | 显式 | kmod-mt7915e |
| `kmod-mt76-core` | 6.12.103.2026.03.19~39c960c3-r2 | 显式 | kmod-mt76-connac |
| `kmod-mt7915e` | 6.12.103.2026.03.19~39c960c3-r2 | 显式 | kmod-mt7916-firmware |
| `kmod-mt7916-firmware` | 6.12.103.2026.03.19~39c960c3-r2 | 显式 | — |
| `kmod-pcnet32` | 6.12.103-r1 | 显式 | — |
| `kmod-r8101` | 6.12.103.1.039.00-r5 | 显式 | — |
| `kmod-r8125` | 6.12.103.9.016.01-r1 | 显式 | — |
| `kmod-r8126` | 6.12.103.10.016.00-r1 | 显式 | — |
| `kmod-r8168` | 6.12.103.8.055.00-r5 | 显式 | — |
| `kmod-sfc` | 6.12.103-r1 | 显式 | — |
| `kmod-sound-core` | 6.12.103-r1 | 显式 | alsa-lib, kmod-sound-midi2, kmod-usb-audio |
| `kmod-sound-midi2` | 6.12.103-r1 | 依赖 | kmod-usb-audio |
| `kmod-tg3` | 6.12.103-r1 | 显式 | — |
| `kmod-tulip` | 6.12.103-r1 | 显式 | — |
| `kmod-usb-audio` | 6.12.103-r1 | 显式 | — |
| `kmod-usb-net-cdc-mbim` | 6.12.103-r1 | 依赖 | quectel-cm, umbim |
| `kmod-usb-net-cdc-ncm` | 6.12.103-r1 | 依赖 | kmod-usb-net-cdc-mbim, kmod-usb-net-huawei-cdc-ncm |
| `kmod-usb-net-huawei-cdc-ncm` | 6.12.103-r1 | 显式 | — |
| `kmod-usb-net-qmi-wwan` | 6.12.103-r1 | 依赖 | quectel-cm, uqmi |
| `kmod-usb-net-qmi-wwan-fibocom` | 6.12.103.1.0.5-r4 | 依赖 | quectel-cm |
| `kmod-usb-net-qmi-wwan-quectel` | 6.12.103.1.2.9-r2 | 依赖 | quectel-cm |
| `kmod-usb-net-sierrawireless` | 6.12.103-r1 | 显式 | — |
| `kmod-usb-printer` | 6.12.103-r1 | 显式 | luci-app-usb-printer |
| `kmod-usb-serial` | 6.12.103-r1 | 依赖 | kmod-usb-serial-option, kmod-usb-serial-qualcomm, kmod-usb-serial-wwan |
| `kmod-usb-serial-option` | 6.12.103-r1 | 依赖 | quectel-cm |
| `kmod-usb-serial-qualcomm` | 6.12.103-r1 | 显式 | — |
| `kmod-usb-serial-wwan` | 6.12.103-r1 | 依赖 | kmod-usb-serial-option, kmod-usb-serial-qualcomm |
| `kmod-usb-wdm` | 6.12.103-r1 | 依赖 | kmod-usb-net-cdc-mbim, kmod-usb-net-huawei-cdc-ncm, kmod-usb-net-qmi-wwan, kmod-usb-net-qmi-wwan-fibocom, kmod-usb-net-qmi-wwan-quectel |
| `kmod-vmxnet3` | 6.12.103-r1 | 显式 | — |
| `kmod-vxlan` | 6.12.103-r1 | 显式 | vxlan |
| `kmod-wireguard` | 6.12.103-r1 | 显式 | unetd, wireguard-tools |
| `kmod-xfrm-interface` | 6.12.103-r1 | 显式 | xfrm |
| `lame-lib` | 3.100-r1 | 依赖 | libffmpeg-full |
| `libalac` | 0.0.7-r2 | 依赖 | shairport-sync-openssl |
| `libbz2-1.0` | 1.0.8-r1 | 依赖 | libffmpeg-full |
| `libcares` | 1.34.9-r1 | 依赖 | libmosquitto-nossl |
| `libconfig11` | 1.8.1-r1 | 依赖 | shairport-sync-openssl |
| `libev` | 4.33-r3 | 依赖 | simple-obfs-client |
| `libffmpeg-full` | 6.1.4-r1 | 依赖 | shairport-sync-openssl |
| `libgcrypt` | 1.11.1-r1 | 依赖 | shairport-sync-openssl, vpnc |
| `libgpg-error` | 1.55-r1 | 依赖 | libgcrypt, vpnc |
| `libmbim` | 1.32.0-r1 | 依赖 | libqmi, modemmanager |
| `libmosquitto-nossl` | 2.0.23-r1 | 依赖 | — |
| `libopus` | 1.5.2-r1 | 依赖 | libffmpeg-full |
| `libplist` | 2.7.0-r1 | 依赖 | shairport-sync-openssl |
| `libqmi` | 1.36.0-r1 | 依赖 | modemmanager |
| `libqrtr-glib` | 1.2.2-r3 | 依赖 | libqmi, modemmanager |
| `libseccomp` | 2.5.5-r1 | 依赖 | runc |
| `libsodium` | 1.0.20-r1 | 依赖 | shairport-sync-openssl |
| `libsoxr` | 0.1.3-r3 | 依赖 | shairport-sync-openssl |
| `libv4l` | 1.30.1-r1 | 依赖 | libffmpeg-full |
| `luci-app-airplay2` | 26.298.29275~c84adb9 | 显式 | luci-i18n-airplay2-zh-cn |
| `luci-app-ddns` | 26.298.29275~c84adb9 | 显式 | luci-i18n-ddns-zh-cn |
| `luci-app-homeproxy` | 26.298.29275~c84adb9 | 显式 | luci-i18n-homeproxy-zh-cn |
| `luci-app-passwall` | 26.11.11-r1 | 显式 | luci-i18n-passwall-zh-cn |
| `luci-app-usb-printer` | 26.298.29275~c84adb9 | 显式 | luci-i18n-usb-printer-zh-cn |
| `luci-i18n-airplay2-zh-cn` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-i18n-ddns-zh-cn` | 26.339.72443~397a3fe | 显式 | — |
| `luci-i18n-homeproxy-zh-cn` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-i18n-passwall-zh-cn` | 26.315.10105~33d81ca | 显式 | — |
| `luci-i18n-usb-printer-zh-cn` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-3g` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-mbim` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-modemmanager` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-qmi` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-quectel` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-unet` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-vpnc` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-vxlan` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-wireguard` | 26.298.29275~c84adb9 | 显式 | — |
| `luci-proto-xfrm` | 26.298.29275~c84adb9 | 显式 | — |
| `microsocks` | 1.0.5-r2 | 依赖 | luci-app-passwall |
| `modemmanager` | 1.24.0-r11 | 依赖 | luci-proto-modemmanager |
| `nqptp` | 1.2.4-r1 | 依赖 | shairport-sync-openssl |
| `p910nd` | 0.97-r14 | 依赖 | luci-app-usb-printer |
| `quectel-cm` | 1.6.8-r2 | 依赖 | luci-proto-quectel |
| `resolveip` | 2 | 依赖 | ddns-scripts, luci-app-passwall, luci-proto-wireguard, vpnc |
| `runc` | 1.3.6-r1 | 依赖 | containerd |
| `shadowsocks-rust-sslocal` | 1.24.0-r1 | 依赖 | luci-app-passwall |
| `shadowsocks-rust-ssserver` | 1.24.0-r1 | 依赖 | luci-app-passwall |
| `shairport-sync-openssl` | 4.3.6-r2 | 依赖 | luci-app-airplay2 |
| `simple-obfs-client` | 0.0.5-r2 | 依赖 | luci-app-passwall |
| `sing-box` | 1.12.25-r1 | 依赖 | luci-app-homeproxy, luci-app-passwall |
| `tini` | 0.19.0-r4 | 显式 | — |
| `ucode-mod-nl80211` | 2026.07.09~b885dd0f-r5 | 依赖 | wifi-scripts |
| `ucode-mod-rtnl` | 2026.07.09~b885dd0f-r5 | 依赖 | wifi-scripts |
| `umbim` | 2025.10.04~2939b7d0-r1 | 显式 | luci-proto-mbim |
| `unet-cli` | 2025.10.03~2f67f6fa | 显式 | luci-proto-unet |
| `unetd` | 2025.10.03~2f67f6fa | 显式 | luci-proto-unet, unet-cli |
| `uqmi` | 2025.07.30~7914da43-r2 | 显式 | luci-proto-qmi |
| `v2ray-plugin` | 5.49.0-r1 | 依赖 | luci-app-passwall |
| `vpnc` | 2022.05.17~5c0ea6a3-r1 | 依赖 | luci-proto-vpnc |
| `vpnc-scripts` | 20151220-r3 | 依赖 | vpnc |
| `vxlan` | 7 | 显式 | luci-proto-vxlan |
| `wifi-scripts` | 1.0-r1 | 依赖 | kmod-cfg80211 |
| `wireguard-tools` | 1.0.20260223-r1 | 显式 | luci-proto-wireguard |
| `wireless-regdb` | 2026.09.03-r1 | 依赖 | kmod-cfg80211 |
| `wwan` | 2019.04.29-r6 | 依赖 | umbim, uqmi |
| `xfrm` | 5 | 显式 | luci-proto-xfrm |
| `xray-core` | 26.11.9-r1 | 依赖 | luci-app-passwall |

## Phase 4.1 与 Phase 4 候选的实际差异

运行 [50734626119](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50734626119) 的 manifest 保留了 Phase 4 全部 569 项及版本，另增加 f2fsck 1.16.0-r4 和 losetup 2.41.5-r1。前者含离线 resize.f2fs，后者用于重建与核验映射。两者合计增加 APK 登记量 291714 字节，未增加 kmod。具体体积与摘要见 [构建报告](BUILD-REPORT.md)。生产清单中 Lucky 3.8.1-r1 和 Phase 4 中登记的 3.10.0-r1 差异仍须区分。
