# PVE 原生精简固件

> Phase 4.1 的磁盘扩容、两项新增依赖和升级边界见 [磁盘管理](DISK.md) 与 [最新验收](BUILD-REPORT.md)。下文保留 Phase 4 的历史基准。

[镜像验收记录](BUILD-REPORT.md) · [172 项移除审计](PACKAGE-DIFF.md) · [克隆与回滚](MIGRATION.md) · [本地只读检查](accept.sh)

## 取舍与输入

目标为 PVE 9.3.1、Q35、OVMF、4 vCPU、2 GiB RAM、2 GiB 系统盘。新装管理地址为 10.10.10.2/24，主机名 OpenWrt，主题 Argon。LAN 使用 VirtIO，WAN 需要 igb。原 25.12.2 官方内核内建 VirtIO 块设备、PCI 与网络支持，模块包数量不能等同于驱动能力。

开发从已合并 #4 后的 main `e7200da` 开始。原始参考镜像与当时 main 的 Alpha 发布不同。只提取了包名和版本，不上传设备归档、用户配置或数据库。

| 文件 | 用途 |
|---|---|
| [world](pve/world) | 317 项显式需求，保留两个虚拟能力。校验包名后与默认包、必要组件、插件约束一起交给 APK |
| [removed](pve/removed) | 172 项实机删除记录。仅在目标默认选择中做减法，不能强制破坏依赖 |
| [runtime.manifest](pve/runtime.manifest) | 移除高级重启后的 567 项基线，另加两个磁盘工具。对最终依赖闭包做集合差，不用固定数量替代包名校验 |
| [package-policy.json](package-policy.json) | 关键包、明确禁用项和替换关系 |
| [pve_metrics.py](pve_metrics.py) | 比对软件包、镜像布局、模块、APK 架构和 kernel 依赖 |

原先的 OWUT 请求留作历史参考。新增或缺少包时查看 pve-diff.json，按依赖来源人工审核，必要时同步修改策略和基线。不能以忽略依赖或卸载 ROM 软件包消除差异。USB ACM 是实机保留的通用设备类驱动，不恢复 ModemManager 和拨号协议。传统 DDNS 由 Lucky 接管，ZeroTier 的防火墙引用保持原样。

## 组件和运行版本

- 继续沿用 [OpenClash 官方 Developer 发布](https://github.com/vernesong/OpenClash/tree/b39bb7f427773b2058e2458b05d2903165150a09/dev/meta) 的 linux-amd64-v3，版本 alpha-gaf0c8cd，压缩包 SHA256 为 `433834b3856d02e683ffe123390150c27f42c8dbd0ec89a5c6cb93d5a827f495`。未把用户报告的 alpha-eaaec36 当作可验证下载。构建只安装一个核心，不附带 Smart 模型或训练数据。升级时不同旧核心与模型由既有脚本另存，管理员可以在 LuCI 后续切换。初装无订阅时不强制启用。
- 实机 Lucky 运行 3.10.0，登记 3.8.1-r1。官方稳定目录 v3.10.0 返回 404，但[官方 Beta 目录](https://release.66666.host/v3.10.0beta/)提供与原公钥相符的签名 APK。候选锁定 lucky 3.10.0-r1、LuCI 3.0.0-r31、中文包 0.261104.04254。三包均独立验签。SDK 备用路径打包闭源二进制。APK 内 /usr/bin/lucky 与官方 Linux x86_64 归档提取结果同为 SHA256 `739e20a5c08a96707c8a13d0c9e3e2579c0be3e8ac8772f4971943eb5f730bce`，构建时复查 SquashFS。不能仅凭版本字符串确认与实机二进制相同。正式版同号发布后也会重新发现并验证。Beta 不自动发布正式 Release。
- OpenList 4.2.10-r1，管理界面单独版本为 4.2.4-r1。用户已确认 SQLite 完整性、两个网盘恢复并重启保留。CI 只使用合成库，用户授权和数据绝不进入构建。

## 生产系统基准（用户确认）

569 包、249 个 kmod 包、APK 登记 413.9 MiB，七个源合计 11639 个可用包，apk update 与 apk fix --simulate 成功。内核 6.12.103，ABI `0413601b1c3f0490e17f340fe09229ea`。实机重启后 VirtIO、I210 直通、PPPoE、IPv6、Firewall4、NFTables、OpenClash、Lucky、OpenList、FRPS、Samba4、Netdata 与 QEMU Guest Agent 均正常。备份列表覆盖 OpenList 所有数据文件和 Lucky 全部 56 个文件。这些是生产机历史记录，不能代替新镜像的独立验收。

## 启动与磁盘

1. [procd init](https://github.com/openwrt/procd/blob/58eb263d5abe03f8c1280bdfa65a3b052614215d/initd/init.c#L140-L163) 在 preinit 之前先用只读根的 /etc/modules-boot.d 调用 kmodloader。此时尚未合并 Overlay。若启动清单或依赖装入模块，之后的 Whiteout 只隐藏文件，不会卸载内核里已驻留的代码。
2. preinit 的 80_mount_root 执行 mount_root start。[fstools extroot](https://github.com/openwrt/fstools/blob/16718b6e3c0fc7db7be6ae5848db0eae88ac8a8b/libfstools/extroot.c#L39-L63) 发现 upper/lib 后设置 LD_LIBRARY_PATH，再对上层 modules-boot.d 调用 kmodloader。
3. [ubox](https://github.com/openwrt/ubox/blob/6f78fa496bf36c55864a41e353df7d13f04b1077/kmodloader.c#L1184-L1196) 在读取加载列表之前扫描模块目录。它把 LD_LIBRARY_PATH 和 /lib 下的 modules/内核版本 加入路径，glob 枚举 *.ko 后尝试打开。上层原始 0:0 字符设备可能在此时报错。扫描与实际加载是两回事。源码符合实机现象，未逐个跟踪生产机的系统调用。
4. [驱动清单](pve/retired-modules) 覆盖实机仍驻留的 11 个网卡驱动及早期报错模块。检查 SquashFS、lsmod、/sys/module、上层字符设备与启动日志。不修改白化文件，不屏蔽错误。保留 igb、VirtIO、PPPoE、TUN、TProxy、Fullcone 和通用 IPsec 依赖。

| 根分区 | 2 GiB 盘约剩余空间 | 建议 |
|---|---:|---|
| 1024 MiB | 991.7 MiB | 保留默认，和现有分区一致，实机旧 Overlay 仍有约 535 MiB 可用 |
| 1536 MiB | 479.7 MiB | 若写入明显增长可在副本评估，尚未构建 |
| 2014 MiB | 1.7 MiB | 几乎耗尽布局余量，不推荐，尚未构建 |

后两行按相同启动区与对齐开销估算。当前 ptgen 的部分镜像末尾只有空白区。仅在主表 CRC、分区数组、保护 MBR 和空白区符合已知布局时补写备用 GPT，同时保留分区边界、GUID、总字节数与启动代码。两份表经 CRC 和互指检查。更大的虚拟盘仍需独立处理备用 GPT 位置。保留分区升级也可能沿用旧磁盘上的表。

[common.sh](https://github.com/immortalwrt/immortalwrt/blob/0c4cd0f9920a/package/base-files/files/lib/upgrade/common.sh#L168-L245) 对标准 GPT 的根 PARTUUID 要求特定后缀并从磁盘 GUID 反推。[platform.sh](https://github.com/immortalwrt/immortalwrt/blob/0c4cd0f9920a/target/linux/x86/base-files/lib/upgrade/platform.sh) 在预检与写入都依赖该识别。任意改写的 PARTUUID 仍有风险。实机预检失败时应停止，优先新建干净虚拟机并迁移经过审核的数据。独立只读 [boot-probe.sh](boot-probe.sh) 的验证方法为按 /rom 的 mountinfo 主次号经 sysfs 找父盘，再用 blkid 交叉验证根 PARTUUID 与唯一性，不在本候选中修改系统升级脚本。

## 自动维护

保留单一工作流和每周计划。仅 main 的有效更新经过完整签名、构建和虚拟机检查后可自动发布。日期标签持有实际锁。独立 propose 作业按内容生成分支，检查树及允许修改的路径后为已发布锁提 PR，供人工同步到 main。不依赖 GITHUB_TOKEN 创建的 PR 再触发测试。锁相同则不创建，已存在同内容 PR 时复用。此 PR 用来同步锁，不承担发布前审批。首次部署本分支需要人工决定何时合并和发布。

## 体积监控

对照 [首次精简版的静态结果](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50634539715)，记录每包 APK installed-size 与镜像、根分区、SquashFS、模块、应用数量。该运行的 KVM 矩阵通过，TCG 与测试脚本有失败，仅用于静态比较。任何单项增长超过 10% 时暂停自动交付，查看 volume-diff.json 的变化量和贡献最大的包后人工复核。这个阈值是项目初始预警值，可以按后续实测调整。包名增删即使低于体积阈值也须审查。

每周发现可用更新时新增 KVM 三次冷启动和三次热重启门槛，同时保留 TCG 新装与服务测试。发布前必须核对 KVM 结果及 QCOW2 摘要，所提交矩阵的任一失败都会阻止发布。可用手动 reboot_matrix 执行包含 TCG 热重启的双模式诊断。TCG 超时按失败记录，未据此判定真实 PVE 一定失败或一定成功。
