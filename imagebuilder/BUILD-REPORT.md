# Phase 4.3 · 单盘发布基线

[实机对应构建](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/51191773310) 提交 `9749517da898e1667686da2490c8892c5143a67d`，已核对归档和全部 141 项文件摘要。IMG.GZ 为 172,763,652 字节。512 MiB FAT，1024 MiB 基础 RootFS，2 GiB 盘扩展至 3,143,168 扇区。569 APK、249 kmod、25 LuCI 应用。参见 [实机记录](TEST-REPORT.md) 和 [部署](PVE.md)。正式版以 [Latest](https://github.com/Jonekadsen/OpenWRT_x86_x64/releases/latest) 的 build-info.json、TEST-REPORT.md 和 SHA256SUMS 为准。下方为历史记录。

---

# Phase 4.2 · PVE 滚动升级候选

[构建和验收 51007880405](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/51007880405) · [下载 IMG.GZ、QCOW2、助手与日志](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/51007880405/artifacts/17531416410) · [测试报告](TEST-REPORT.md) · [旧版本首次迁移](MIGRATION.md) · [恢复指南](RECOVERY.md)

> **仅供隔离克隆机验收。** 旧系统不要直接通过 LuCI 保留大配置刷写。先做独立整机备份，准备专用整盘 ext4 迁移盘 PVE-XFER，用本次助手执行首次迁移。该盘独立于系统盘，不应作为共享目录。未合并或正式发布。

构建提交 `72745c7e06885a3b8a70284b8761c38743d1f067`。Actions 归档保留期 30 天。已重新下载并验证 ZIP 与内部全部 117 项摘要。构建后的报告和附加反例另存于本分支。只使用本节的校验值。

| 文件 | SHA256 |
|---|---|
| IMG.GZ，168848046 字节 | `190f39ecbfb79ac604559555d4b65ee1f4612d21d7c083e42f1acc101a43c55c` |
| QCOW2 | `17031f904a5fd1431eed5f65f601a5e3a54487b54516db37f6def983378c0a5c` |
| pve-backup | `3b4a2e1a297a60fd172a8d784d9d69997594aeb8545b5d29f06bc9c3d41162da` |
| ZIP | `8e7144c386085f5692ab7a9d829dab0a47d5d48d9c4d354c494789bc63f71a04` |

ImmortalWrt 25.12.2、Linux 6.12.103、ABI 0413601b1c3f0490e17f340fe09229ea，x86/64 generic SquashFS EFI。基础根分区 1024 MiB。569 个 APK、249 个 kmod、25 个 LuCI 应用。镜像内置 OpenClash 0.48.024 与 Developer Alpha alpha-gaf0c8cd amd64-v3、Lucky 3.10.0-r1、OpenList 4.2.10-r1。没有新运行时依赖。

KVM 完成 8 轮滚动升级、6 个历史来源迁移、原作者系统升级、16 组磁盘和 19 组安全与服务检查。未解决的风险是关机阶段 METASYNC 在 libuv 中段错误。真实 PCI 直通、运营商、业务数据和 LuCI 上传路径仍需克隆机验收。

## 修复前历史记录，仅用于对照

# Phase 4.1 · 修复 Phase3 保留配置升级时的 GPT 拒绝

[下载候选镜像与串口记录](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50921601790/artifacts/17491328668) · [成功验收 50921601790](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50921601790) · [迁移和回退](https://github.com/Jonekadsen/OpenWRT_x86_x64/blob/phase4/pve-native/imagebuilder/MIGRATION.md) · [专项报告](https://github.com/Jonekadsen/OpenWRT_x86_x64/blob/phase4/pve-native/imagebuilder/pve/phase3-sata.json)

镜像出自 [50914579260](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50914579260) 的构建步骤，提交 7cd8d810f85c41cd8bf543d801ec217c78a9eb7a。该次整轮失败，原因是重复升级备份超限。验收提交 8e02db904c5c91c8b59f0508950589bb661e8ee3 只调整测试备份命令和检查。成功运行重新下载并验证了同一镜像。两个 ZIP 均按 GitHub 摘要核验，IMG.GZ、QCOW2 和 manifest 的哈希分别相同。成功归档内 81 项 SHA256 验证通过。以本分支迁移文档为准。

| 文件 | SHA256 |
|---|---|
| IMG.GZ | `622bb7587abeba71f7dc4ed90b4f3d67e91b01e2515af24f2c684dded442626f` |
| QCOW2 | `f5276f6affc2bf528792c2dd71436f820a9ddc83e6b6a00461424037b3396a8d` |
| 验收 ZIP | `d2862eb5e89ce9f5716fbfdbe10c75bcdab76194e423cf164a760095030797ba` |

## 根因与复现

旧代码 b8aa7c7 在第 63 行起的复合断言将 Phase4 complete_gpt 处理后的末 LBA 2163262 当作所有布局的最小值。Phase3 原件为运行 50582363743，SHA256 见专项报告。主头签名、版本 65536、长度 92、头 CRC 22c95e23、自身 LBA 1、表起点 2、首可用 34、末可用 2163199、128×128 表项和数组 CRC 28ea21ea 均通过。peer 不超过物理末端且末可用等于 peer 减 33。唯一失败子项是 2163232 ≥ 2163262。此结论来自复现盘，未读取用户磁盘。

Phase3 原始尾部为零，实测逐分区升级后旧位置有匹配的完整备用表。根分区末端 2163199 加 33 得 2163232，离镜像末端还有 30 扇区。旧候选配历史表在 TCG 重现 STOP。现对旧双表严格互证，仅对完整匹配历史标识和 CRC 的全零副本允许重建。两者均拒绝非空扩容空间。未改变 F2FS 算法、升级脚本、插件、内核或包清单。

## 实测结论

- PASS · KVM Q35、UEFI、4 vCPU、2 GiB RAM、2 GiB SATA，Phase3 执行保留配置 sysupgrade 后离线 peer 2163232。启动后 4194303，再次整盘升级写回 2163262，下一次启动恢复 4194303。离线核对 PMBR、主备 CRC、GUID、EFI、BIOS Boot 及根分区起点。两轮冷、热启动根分区均 4126208 扇区，F2FS 挂载，复查 write=0。
- PASS · 冲突盘尾副本触发 STOP，主表、旧副本和目标表区域逐字节未改。16 项本地单测覆盖历史空副本、CRC、边界、异常尾部等。空副本恢复路径做了解析器测试，本轮 KVM 正向迁移实际走的是完整旧双表。
- PASS · Phase3 使用 sysupgrade -u -b，合成备份 39249 字节，检查 OpenList 数据库、56 个 Lucky 文件和 OpenClash 测试文件。两轮升级验证 SQLite 完整性及两条存储、文件校验值、Lucky 进程、OpenClash 禁用状态、精简模块和 Whiteout。另有新装 Alpha 自启、Lucky Web、OpenList 服务与旧库迁移测试。569 包、249 kmod、25 LuCI 应用，manifest 与上一候选逐字节相同。
- PASS · 16 组磁盘、9 组安全、42 项启动服务、29 项原作者升级检查。前两轮 50900587047 和 50908399994 分别暴露了旧副本预期错误与测试中 -no-reboot 误用，均已更正。历史原件来自限期 Actions artifact，失效后须另备同 SHA256 的可信原件再执行该专项。
- 风险 · 关机或重启阶段仍见 METASYNC 在 libuv 中段错误，上一候选也能观察到。未阻止本轮重启，未确认根因或监控历史数据影响。需单独排查。真实 i5-4590T、I210 直通和生产应用数据需在 PVE 克隆机验收。故障盘先离线保全，从升级前完整备份克隆测试，勿回刷下方有同一兼容问题的旧候选。

## 以下为修复前历史记录

# Phase 4.1 · OpenClash 自启与插件精简候选

[PR #7](https://github.com/Jonekadsen/OpenWRT_x86_x64/pull/7) · [构建与验收 50865739207](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50865739207) · [下载镜像和原始报告](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50865739207/artifacts/17467638877) · [最终 manifest](pve/phase41-final.manifest) · [磁盘复核](pve/phase41-final.json) · [迁移与回滚](MIGRATION.md)

本轮镜像来自提交 `2450a9d726db7faeb2c6fde80224ea7c77a44a01`。独立下载后验证了 ZIP 和 75 项内部文件。未发布正式版本。

| 产物 | SHA256 |
|---|---|
| IMG.GZ | `3abda975e9b5b0b1a056f03960ef3bc1ec2676b6cf42c242f8515cb387d2a2d9` |
| QCOW2 | `86df6bcec8c0e6b4de0297f0566e8a52c1e829fda1e787ae10d81f34604cd73d` |
| ZIP | `ad69bc9b8990504c320713f5b269aecb4a6946bb846aff13e87a36f93519177c` |

## 本轮实测

- PASS · 新装执行 /etc/init.d/openclash enable 并确认 enabled 成功，UCI 的 openclash.config.enable 为 1。ROM 已有 S99openclash。没有本地配置和订阅时启动钩子等待配置，未运行代理进程。DNS、DHCP、SSH、LuCI、Firewall4 测试通过。
- PASS · 合成配置测试未手工开启 UCI 开关。冷启动和 16 GiB 组热重启后均检测到 clash 核心。保持 0.48.024、Developer Alpha alpha-gaf0c8cd、linux-amd64-v3。
- PASS · 2、8 GiB 组保留启用状态，4 GiB 组先禁用服务并将 UCI 设为 0，回刷、冷启动和热重启后两项仍关闭。原作者镜像升级后保留关闭的 UCI 开关。
- PASS · 对比下方 571 包候选，删除 luci-app-advanced-reboot 1.1.2-r6 和 luci-i18n-advanced-reboot-zh-cn 26.339.72443~397a3fe。没有其他包名或版本差异。复核实际 SquashFS 文件树无上述插件、菜单、脚本或翻译残留。保留 CoreMark、RAMFree、定时重启及后两者的中文包。
- PASS · 569 个 APK、249 个 kmod、25 个 LuCI 应用，IMG.GZ 168845957 字节。两个旧 APK 合计登记 60623 字节，重打包的 OpenClash 登记量变化 469 字节，整体净减 60154 字节。两版镜像的 GPT 前 34 个扇区、磁盘预启动钩子、pve-disk、pve-gpt、pve-backup、platform.sh、Alpha 核心均逐项比对 SHA256 相同。
- PASS · 仓库单元测试 15 项、QEMU 启动与服务 42 项、原作者固件升级 29 项、KVM 磁盘与升级矩阵 16 组、安全矩阵 9 组。新装 2/4/8/16 GiB、动态 2→4→8 GiB、保留配置回刷 2/4/8 GiB 均通过。详见上方磁盘复核 JSON。
- PASS · [本地 TCG 附加记录](pve/phase41-final.upgrade.json)。将上版 2 GiB 克隆机的服务和 UCI 同时关闭，停服备份、校验镜像、保留配置升级。关闭状态、合成文件和 4126208 扇区根分区均保留。随后启用并冷启动错误 YAML，检查时代理未运行，LAN 地址、dnsmasq、Dropbear、uhttpd、fw4 表、本地 DNS 解析及 LuCI HTTP 请求均正常。解析失败后上游将 UCI 置 0，需修复后重新启用。此检查不证明全过程零丢包。
- MANUAL · 实际订阅、节点、I210 直通与生产数据仍需在隔离克隆机确认。保留上一版对于 OVMF 写入边界、F2FS 检查点和整盘恢复的限制。请先保留可启动的完整 PVE 备份，避免直接在生产系统验证。

## 上一版回滚依据

下方内容为构建 50734626119 的历史结果，仅用于回滚和对照。旧镜像不包含本轮自启和精简调整。

---

# Phase 4.1 · PVE 通用磁盘候选

[PR #7](https://github.com/Jonekadsen/OpenWRT_x86_x64/pull/7) · [运行 50734626119](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50734626119) · [镜像及原始报告](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50734626119/artifacts/17412111033) · [磁盘机制](DISK.md) · [克隆与回滚](MIGRATION.md#phase-41-磁盘验收与回滚)

建议在克隆机测试。原生产盘不要写入。只验证了标准布局及同一固件回刷，未承诺任意新布局、跨 GUID 或完整 Overlay 原样迁移。

## 镜像与来源

固件提交 `6a0d7263761bfcfb1e39db5b676c0f5c8aeae446`。后续文档和独立复核脚本不参与该镜像构建。官方 ImmortalWrt 25.12.2 r38135-0c4cd0f9920a，Linux 6.12.103，ABI `0413601b1c3f0490e17f340fe09229ea`。1024 MiB 基础根分区，SquashFS 内容不随扩盘重写。独立下载 Actions ZIP 核对 GitHub 摘要和 75 项文件校验，再用 disk-report.py 核对测试报告与镜像。

| 文件 | SHA256 |
|---|---|
| IMG.GZ | `74336e292f390e2c4fbff1001bd7829d4adc4023987aad80f2e89646a3670ea0` |
| QCOW2 | `dc65a31bf4273fa53f52b5c3c1f1f05c738f3a1169c7c37e95f6a3b587701c10` |
| Actions ZIP | `63ef141a20bbeb092d60700d55019b92662291596a25575aae13824947063655` |

保留 569 个基准包名和 249 个 kmod，最终 571 包。新增 f2fsck 1.16.0-r4，提供 fsck.f2fs 和 resize.f2fs，依赖已有 libf2fs6，登记 185024 字节。losetup 2.41.5-r1 提供只读与可写 loop 映射，复用 libsmartcols1，登记 106690 字节。共增加 291714 字节。相对下方 Phase 4 候选，IMG.GZ 从 168732077 增至 168856194 字节，增加 124117 字节。SDK 编译的 pve-gpt 和 shell 脚本通过 FILES 安装，不计入 APK 登记量。旧基准 Lucky 的登记变化在 Phase 4 已完成，仍是签名 3.10.0-r1 Beta。无旧驱动回流，404 个模块文件、26 个 LuCI 应用。

## KVM 容量验收

以下均为实际串口输出。RootFS 和 GPT 以 512 字节扇区为单位。容量取各日志首次 df 的 1 KiB 块数，动态扩容时保留了 1050 MiB 测试文件。每行复核主备 GPT、PMBR、根分区终点和实际 loop 映射。

| 虚拟盘 GiB | 根分区扇区数 | GPT 备用头 LBA | 新装 Overlay 总量 | 新装可用 | 动态扩容后可用 | 回刷后总量 | 回刷后可用 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 4126208 | 4194303 | 1905152 | 1806644 | — | 1905152 | 1806104 |
| 4 | 8320512 | 8388607 | 4002304 | 3862836 | 2786044 | 4002304 | 3862296 |
| 8 | 16709120 | 16777215 | 8196608 | 7994080 | 6916844 | 8196608 | 7993112 |
| 16 | 33486336 | 33554431 | 16585216 | 16273716 | — | 未测 | 未测 |

- PASS · disk-matrix.json 共 16 组。新装 2、4、8、16 GiB 均写入并回读 1050 MiB，2 → 4 → 8 GiB 保留 SHA256 和合成记录。重启复测、三种模式切换和无写入预演通过。
- PASS · 2、4、8 GiB 分别在扩容后使用同一 1024 MiB 基础 IMG.GZ，执行 sysupgrade -T、停服备份、归档核对、小写 -f 回刷、冷启动及热重启。合成 SQLite 完整性和两条存储记录、56 个 Lucky 测试文件、OpenClash 标记及 Cron 回读通过。配置归档之外的 1050 MiB 探针不属于升级保留范围。
- PASS · disk-safety.json 共 9 组。真实启动 VirtIO、SATA、NVMe，额外升级介质与启动盘区分，重复 PARTUUID、未完成事务标记及 PENDING Overlay 均在 mount_root 前停止。丢弃故障副本后再次从原快照启动通过。
- PASS · 原 TCG 启动/服务测试 41 项，原作者公开镜像至本候选的 KVM 升级 28 项。15 个仓库单元测试通过，含空间不足及非法分区边界的稀疏文件测试。
- PARTIAL · 动态扩容每次均记录两条 invalid crc_offset: 0，详见 DISK.md。4 GiB 检查点从 2a5a4c1e 回放后重建至 2a5a4c21，后续挂载为 2a5a4c22。两次扩容复检和数据回读通过。中断测试采用事务标记注入，未验证每次底层写入时断电。回滚依赖外部快照。
- MANUAL · 真实 PVE 存储、I210 直通、ISP、网盘授权、Lucky 实际 LevelDB 事务和外置 Samba 数据必须在离线克隆上另验。未复测历史 TCG 多次热重启问题。

## 独立负向测试和 UEFI 边界

[容量与摘要复核](pve/phase41-verified.json) · [派生盘负向测试](pve/phase41-negative.json)

- PASS · 本地 TCG 逐项注入主备表各自 CRC 有效但内容不一致、根分区后附加分区及未知 Overlay 格式。三组均在 mount_root 前 STOP。qemu-img compare 逐一确认来宾可见扇区与注入后的原始测试盘一致。
- FAIL · 单独破坏备用表 CRC 时预期不写盘，实际启动未拒绝，磁盘发生变化。复测截停于 GRUB，比较结果与完好基础镜像扩大至同尺寸的内容一致。OVMF 早于 Linux 恢复表头。故障盘只能在宿主离线验收，disabled 不提供固件层写保护。该边界不能靠 preinit 消除。

## 失败与修正

[第一轮](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50723338295) 因容量下限错误取消。[第二轮](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50724021142) 的 KVM 容量断言失败，已修正 devtmpfs 路径判断。[第三轮](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50725227341) 通过常规矩阵，但本地另测发现首次启动未就绪即关机可能触发 fstools 清理。最终候选增加只读状态检查和拒绝测试。以下旧版记录仅用于回滚与历史对照。

---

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

## 每日官方渠道验收

- [只读检查 52553006266](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52553006266) 对比最新发布标签，发现 OpenClash Dev 同版本插件目录变更，未触发编译。
- [第一次演练 52553317001](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52553317001) 的预检发现同日演练模式影响单元测试，已隔离模式参数并增加覆盖。
- [实际候选演练 52553456431](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52553456431) 使用 Dev 提交 28c9c7e，574 个包、44 项启动与服务检查、中文页面、八轮升级、上个正式版升级、KVM 冷启动和热重启、原版升级、磁盘与发布前检查通过。演练不执行正式发布，不包含手动 Phase3 专项或 TCG 重启矩阵。
- 日常检测按最新发布标签的锁去重。只有 main 的正式流程可创建发布，报告、校验清单和日志留在 Actions 中。调度时间为北京时间每天 08:17，GitHub 排队可能延迟。
