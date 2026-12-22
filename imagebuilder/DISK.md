# PVE 启动盘管理 · Phase 4.1

## Phase 4.2 事务

策略文件和阶段标记均先写入临时文件、同步、读回、重命名并再核对。实际改表前至少要求 EFI 剩余 256 KiB，已完成身份、GPT 和 Overlay 检查时，低于阈值保留现有容量并延后自动扩容。准备和完成状态可复核恢复，其余中间状态停止。配置迁移独立使用 pve.restore。未知损坏或不完整归档不能自动放行。详见 [恢复手册](RECOVERY.md)。

## 支持范围

仅用于候选镜像的隔离克隆。磁盘允许扩大，不支持缩小。基础镜像仍是 1024 MiB 根分区与 32 MiB FAT16 启动区。目标是 x86/64、UEFI、512 B 逻辑扇区，当前保护上限 128 GiB。只处理内置盘，拒绝 USB、可移动介质、DM、RAID、非直接根和未确认的布局。不支持 extroot。设备名可以是 sd、vd 或 NVMe，实际控制器仍取决于内核在挂载根前是否提供驱动。

| 入口 | 生效时间 | 行为 |
|---|---|---|
| `pve-disk plan` 或 `pve-disk --dry-run` | 当前 | 只读，根据 mountinfo、sysfs、cmdline 和 blkid 交叉检查。列出容量、策略、计划和实际 df。无法在线确认的离线检查仍需在下次开机执行 |
| `pve-disk auto` | 后续开机 | 默认。移动备份表并扩展末端根分区，按需离线扩展 F2FS |
| `pve-disk gpt-only` | 后续开机 | 只调整 PMBR、GPT 双表及可用边界，根分区保持原长度 |
| `pve-disk disabled` | 后续开机 | 不写分区表，不扩大文件系统 |
| `pve-backup --stop-services` | 当前 | 显式停服并检查配置备份，不刷机。停服后需自行恢复服务或停机 |

在线执行入口仅设置下一次启动模式，必须正常关机再启动。策略保存在 EFI 分区内的 `boot/pve-mode`，已挂载系统中为 `/boot/pve-mode`。无配置即 auto。整盘写入可能丢失模式。设为 disabled 不会阻止操作系统对全新空盘执行正常的首次 Overlay 初始化。

预演以扇区计数。第一个 sectors 为整盘，第二个为根分区。GPT_backup 应为整盘扇区数减一。free 包含保留的对齐空间。target 是计划根分区扇区数。offset 为 SquashFS 对齐后的字节长度。F2FS_blocks 为 4096 字节块数。预期 loop 字节数为 target × 512 − offset，df 的可用量还要扣除文件系统保留和已有数据。write=0 表示无需按当前策略改表，不能据此判定容量已充分使用。

## 执行顺序与保护措施

1. preinit 的 78_pve_disk 在 80_mount_root 之前运行。核验实际 SquashFS 挂载、根参数、分区序号和父盘。直接 UUID/PARTUUID 必须唯一匹配。系统运行后再次核验 /rom 和 /overlay loop 的 backing_file、offset、size。切根后 devtmpfs 可能报告相对于设备文件系统根的路径。
2. 目标 SDK 编译 pve-gpt.c。正常双表路径要求保护 MBR、两个 92 字节头与 128 项数组 CRC 均有效，副本互指、内容一致。仅接受第 128 项 BIOS Boot 34–511、第 1 项 FAT 启动区 512–66047 和第 2 项根分区起于 66048。多余分区、未知尾部、混合 MBR 和损坏表均拒绝。允许同一镜像整盘升级在物理末尾留下匹配身份及布局的有效旧备份。跨磁盘 GUID 和跨布局升级未经批准。
3. Phase 4 构建时 complete_gpt 把备用头移到填充后镜像的最后一个扇区 2163262。这不是所有历史镜像的最小合法备用头位置。较大磁盘以当前末扇区作为备份头，前面保留 32 扇区表项。根分区结束位置向下对齐至 1 MiB 边界，保留起始、标识和其他分区。按备份表、主表项、主头、PMBR 顺序同步和回读。用 BLKPG_RESIZE_PARTITION 更新已挂载只读根分区长度，核对内核容量。此操作不扩大只读 SquashFS 内容。
4. [fstools rootdisk.c](https://github.com/openwrt/fstools/blob/16718b6e/libfstools/rootdisk.c) 从 bytes_used 向上取整到 64 KiB。仅在基础根分区剩余内容全部为零时允许交回 fstools 进行首次初始化。已有 F2FS 要求两份超级块的关键字段一致、容量匹配，先在旧大小只读 loop 上检查。若上次未完成干净卸载，允许内核按原大小回放日志，卸载后重做只读检查。遇到异常停止。扩大分区后新建独占 loop，离线执行 resize.f2fs，再检查文件系统和块数、卸载 loop，最后由 mount_root 建立正式映射。
5. 操作前在 FAT 保存阶段标记，改表前读回验证 gpt.before。完成后 pve.busy 改为 pve.last。中断、未知布局或校验失败会停在串口 STOP，阻止后续自动格式化，无自动重启。仅支持手工从完整快照恢复。FAT 标记和表备份不提供断电原子性，不能恢复已移动的应用数据。诊断见串口、/tmp/pve-disk.log 和维护机挂载的 EFI 分区。

## Phase3 同布局迁移

Phase3 的 ptgen 参数为 32 MiB 启动区、1024 MiB 根分区。根分区最后一扇区为 66048 + 2097152 − 1 = 2163199。紧随其后的 32 扇区和 1 扇区分别留给备用表和头，故 peer = 2163232。镜像共 2163263 扇区，最后还有 30 扇区填充。相同分区尺寸的官方 sysupgrade 可以逐分区写入并沿用旧主表。升级后第一次启动看到旧 peer 属于预期场景。

只有已核实的 Phase3 主表允许缺少副本。先验证 PMBR、头与数组结构、两个实际 CRC、分区类型及边界，再要求主头 CRC 为 0x22c95e23、数组 CRC 为 0x28ea21ea、保留填充为零、旧副本 33 扇区全部为零，直到实际盘末的剩余空间也必须全零。历史布局还核对空副本路径的磁盘及分区标识、属性和保留字段。即使旧备用表完整，仍检查其后的扩容空间全部为空。两次预检均扫描这段空间，大盘或慢速存储可能延长首启。CRC 用于检测损坏，并不证明来源。旧位置若有副本，必须与主表完全互证。非空残片、陌生单表、冲突盘尾均停止。修复前保存的是原始扇区，包括原本为空的副本。写入后正常验证主备双表，之后启动无需重复修复。

## 升级边界

[官方 platform.sh](https://github.com/immortalwrt/immortalwrt/blob/0c4cd0f9920a/target/linux/x86/base-files/lib/upgrade/platform.sh) 比较镜像分区和目标分区的编号、起始与长度，长度变化时整盘写入。未修改升级脚本。正常 auto 路径是在首次启动重建 GPT、扩展根分区、初始化新 Overlay 并由官方逻辑恢复已核验的归档。它不保留任意 Overlay 文件。改写整盘之前必须在外部做完整备份，特别是原 GPT 和 EFI。应用保护和失败回滚详见 [迁移指南](MIGRATION.md#phase-41-磁盘验收与回滚)。

SQLite 停服、截断 WAL 并检查完整性，归档解包后再次检查。Lucky 先停止守护与服务，核对进程退出及文件内容，未实现 LevelDB 业务语义验证。自定义 Lucky 路径、外置共享、其他目录和运行中的写入任务需要离线单独处理。归档使用 sysupgrade -u 跳过与 ROM 一致的文件，限制为 8 MiB，超限阻止推荐升级路径。外部全盘副本不能省略。

## 首次初始化和检查点日志

新装或升级后，等到 `readlink /overlay/.fs_state` 输出 `2` 再写入测试数据和关机。首次启动仅出现控制台不代表就绪。[fstools overlay.c](https://github.com/openwrt/fstools/blob/16718b6e/libfstools/overlay.c#L468-L480) 在 UNKNOWN 或 PENDING 时会清理未完成初始化的上层目录。开发测试中曾在此阶段提前关机，标记文件消失。当前脚本对已有 F2FS 使用只读、禁止日志回放的临时挂载检查该链接，在扩容完成后再次检查。若状态缺失或不是 READY，停止进入 mount_root。此时须从离线副本提取数据，不要手动将状态改成 2。

OpenWrt 正常关机后，旧检查点仍可能带有 sudden-power-off。扩盘时的旧卷检查可能显示 nat_bits 告警。仅当内核按原容量回放、正常卸载、复检为 unmount 且未再报告该损坏时才继续。f2fs-tools 1.16.0 的 fsck/resize.c 在 rebuild_checkpoint() 末尾将旧检查点首块清零。首次检查新卷可能出现 `invalid crc_offset: 0`。必须结合有效检查点版本、后续挂载和文件校验判读。反复出现、无有效检查点、文件读回不符或挂载降级为只读时，停止使用并恢复完整副本。禁止强制修复来消除日志。

## 复核构建产物

从对应 Actions 运行下载 ZIP，先核对 GitHub 返回的归档摘要，再在单独目录解压，进入该目录执行 `sha256sum -c SHA256SUMS`。在仓库根目录执行 `python3 -B imagebuilder/disk-report.py /解压目录`。工具独立核对两种镜像的摘要、测试覆盖、实际容量、升级记录与新增包体积。使用与本次固件匹配的报告，不能混用历史运行。

## OVMF 在 Linux 启动前的写入边界

本地 QEMU 对最终 QCOW2 派生的临时盘做了独立实验。仅将备用 GPT 头的 CRC 四字节从 e5 49 33 49 改为 42 41 44 21，第一次启动未得到预期 STOP。复测在 GRUB 输出 Booting ImmortalWrt 时截停，尚未加载 Linux，四字节已恢复原值。因此 disabled 约束本项目脚本，无法约束 UEFI、引导器或宿主。怀疑 GPT 损坏时，先关机，通过宿主只读检查并备份原始镜像，不能直接将故障原盘接入 OVMF 尝试启动。即使只有一份表被改动，也不保证来宾有机会拒绝修改。

独立复核命令为 `python3 -B imagebuilder/disk-negative.py 候选.qcow2 已有输出目录 /usr/share/OVMF`。使用临时目录存放派生的 2 GiB 磁盘。前三组核对 STOP 及 qemu-img compare，另在 GRUB 阶段单独观察本次 OVMF 版本的行为。不同实现可能拒绝引导或保留坏 CRC，须按实测判断，不能据此假定自动修复可靠。
