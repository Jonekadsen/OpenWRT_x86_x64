# Phase 4 · PVE 候选验收

[最终复测通过](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50642978782) · [下载同一镜像和更新后的报告](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50642978782/artifacts/17373266613)

仅建议隔离克隆机验收。未合并主分支，未发布正式版。生产 PVE 上已验证的系统与下列新镜像有区别。

## 交付身份

| 项目 | 结果 |
|---|---|
| 代码 | [PR #7](https://github.com/Jonekadsen/OpenWRT_x86_x64/pull/7) · 固件提交 `21d70af291715336c982276a2ede4c4bf80f3cd8` |
| 镜像来源 | [完整构建与初测](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50636365297) · [下载原始构建包](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50636365297/artifacts/17371700421)（需登录，保留 30 天） |
| 目标 | ImmortalWrt 25.12.2 r38135-0c4cd0f9920a · 6.12.103~0413601b1c3f0490e17f340fe09229ea-r1 · x86/64 generic |
| IMG.GZ | `313abdb01e4dca783f704800584ea52e507e7171452bcaf18e7b0aa551375ab8` |
| QCOW2 | `b748d0119fafc0ea8b93dca4dac78116cab1b624a16b6ead922d2d694740cbb4` |

初测 Actions 总体失败，构建和启动通过。后续复测使用相同镜像，核对源分支、来源提交与全部 SHA256。固件提交之后的代码仅涉及测试、报告与后续构建检查，不改变已交付镜像。

## 与部署基线的比较

| 项目 | 原版 Phase 3 | 生产机精简后 | Phase 4 候选 |
|---|---:|---:|---:|
| 包名数量 | 740 | 569 | 569 |
| kmod 包 | — | 249 | 249 |
| APK 体积 MiB | 用户记录 697.9 | 用户记录 413.9 | ROM installed 数据库逐行累计 427.47 |
| 压缩镜像 MiB | 243.26 | — | 160.92 |
| 只读 SquashFS MiB | — | — | 152.11 |
| 根分区 MiB | 1024 | 1024 | 1024 |

- IMG.GZ 相比指定原镜像实际减少 33.85%。未压缩 1,107,590,656 字节，可写入 2 GiB。磁盘尾部未分配空间约 991.72 MiB。未更改分区大小。
- 原 ROM 740 项与导出 ROM 一致，移除 172 项，新增在线升级中文包。候选与精简后的包名集合完全一致，568 个版本相同，仅 Lucky 从登记 3.8.1-r1 改为 3.10.0-r1。详见 [逐项审计](PACKAGE-DIFF.md)。
- 实测 494 个 x86_64 包、75 个 noarch 包，26 个 LuCI 应用、404 个 .ko 文件。模块文件数不等于 kmod 包数。与 [3.8.1 对照构建](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50634539715) 相比，相同口径 APK installed-size 从 443,428,287 增至 448,237,475 字节，增量 4,809,188 全部来自 Lucky。生产导出缺少逐包 installed-size，无法解释另外约 9 MiB 的差额。
- OpenClash 0.48.024，Developer Alpha linux-amd64-v3，候选 alpha-gaf0c8cd 与用户报告的 alpha-eaaec36 不同。仅一份核心，未发现 Model.bin 或 Smart 训练文件。默认 smart_enable 为 0，auto_smart_switch 未配置时回落至 0。保留用户主动切换能力。未在实机验证外部订阅。
- Lucky 的官方目录标注 Beta。签名 APK 与官方二进制哈希相符，服务和管理页实测可用，不据此认定与用户自更新二进制逐字节一致。禁止将此 Beta 自动发布为稳定版。

## 测试证据

| 状态 | 检查 | 证据与范围 |
|---|---|---|
| PASS | 静态 | 52 项 SHA256 核对通过。qemu-img compare 确认两个镜像内容相同。原生 APK 数据库逐包等于 manifest。七个源按锁验签，kmod 明确依赖指定 ABI，缺失及降级列表为空 |
| PASS | GPT 与启动 | 主备表 CRC、PMBR 与镜像末尾一致，sgdisk -v 未报错。FAT16 启动区有 BOOTX64.EFI，UEFI 实际启动。升级脚本与官方源码逐字节一致，来宾可识别标准 GPT。2 GiB 扩盘后仍需复查备用表位置 |
| PASS | 新装与冷启动 | 41 项通过，含 Haswell 模型、VirtIO 块设备和网络、模拟 igb、F2FS、LAN、LuCI、SSH、DHCP、DNS、IPv4 NAT、IPv6 ULA、TUN、TProxy、Fullcone 规则、Guest Agent ping、OpenClash 自启与本地代理、Lucky、OpenList、FRPS/FRPC |
| PASS | 驱动与 Whiteout | 11 个冗余物理网卡模块及 mt76、snd、wireguard、vxlan 均不在 ROM、lsmod 或 sysfs。模块上层无字符设备，未发现相关启动错误。保留 ZeroTier |
| PASS | 本地 QEMU 10.0.13 TCG | 以 DHDAXCW 公开镜像 r0-06337b5 冷启动，原始 SHA256 为 `ceb353a277f306b8571ceb020ff6f0603d2beda81f688955481dc3e733ff5445`。普通保留配置 sysupgrade 28 项通过，包括自定义 LAN、主题、ULA、Cron、FRPS、旧核心备份、两个合成禁用存储、SQLite WAL 一致性备份、OpenList 重启、56 个 Lucky 合成数据文件以及升级后模块检查 |
| PASS | KVM | 构建运行和[复测一](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50639540454)均完成三次冷启动与三次连续热重启，逐次检查 UEFI、根文件系统、LAN、DNS、SSH、Web 和 Firewall4 |
| FAIL | QEMU 8.2.2 TCG 热重启 | 多线程第二次热重启停在 GRUB 引导后；单线程第一次热重启出现时钟偏差警告，停在早期 kmodloader。两种模式冷启动均通过。KVM 同盘通过，倾向仿真环境时序问题，无法排除全部内核或设备因素 |
| FAIL | 原始运行与复测一的旧系统备份 | 旧系统在 tar 读取前删除了 cron.update。复测一预先验证的备份成功，默认升级二次遍历仍遇到竞争，未写盘。后续使用小写 -f 指定已核验的完整备份，不绕过镜像检查 |
| FAIL | [首次 KVM 升级复测](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50641912270) | 写盘和配置恢复完成，内核输出紧随串口退出码，原解析器等待换行超时。保留测试失败记录，用实际日志验证了修正后的退出码匹配 |
| PASS | [最终复测](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50642978782) | 测试提交 87bd6f8，54 项制品校验、41 项启动检查、28 项原版 KVM sysupgrade 检查全部通过。用小写 -f 传入已验证备份，恢复两个合成存储、56 份 Lucky 文件和 Cron 任务。本轮没有重新执行重启矩阵，前两轮的 TCG 超时仍有效 |
| PASS | [每周检查](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50643035602) | 未发现更新，未构建、发布或新建 PR。旧发布中的 Lucky 低于下限，保留 PVE 锁。13 项本地单元测试通过。自动提案去重经受控测试，尚未以新正式版端到端发布 |
| MANUAL | PVE 新候选 | I210 直通、实际 PPPoE 与 IPv6 PD、真实域名、订阅、网盘、共享权限、公网 FRPC、长期稳定性和多次重启须在克隆机验证 |

详见 [PVE 迁移与回滚](MIGRATION.md)。只读检查不会向外发送配置或报告。
