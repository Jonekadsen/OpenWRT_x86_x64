# Phase 4.3 单盘升级指南

**已经完成双盘转单盘的用户不需要再次执行助手。** 核对 512 MiB 启动分区、`pve-disk plan` 无待写入项，保留 SATA0 和 PVE EFI Disk。完整备份后在 LuCI 的系统升级页上传正式 Release 的 IMG.GZ，勾选保留配置，核对 SHA256 后确认。见 [单盘检查与回滚](PVE.md)。新系统对原有 rpcd 默认 30 秒执行时限使用 240 秒，影响所有默认 RPC 命令，非默认自定义值不变。

## 仅供 4.2 及更早兼容布局第一次迁移

旧版默认 RPC 时限在大归档下出现过超时。尽管临时延长时限的网页测试成功，首次迁移仍推荐以下一次性助手。务必先做完整备份并用克隆机验证，禁止强制刷写。升级前停止写入服务，包括 Netdata。旧系统关机时曾发生 METASYNC 异常，检查独立备份和恢复后的业务记录。

新 FAT 分区目标 512 MiB。原生平台先检查分区映射，布局变化会整盘刷写并重新枚举分区，再由 platform_copy_config 复制归档。旧系统不能使用目标系统尚未启动的预检逻辑。外部迁移盘保存经过回读验证的归档，FAT 只接收恢复凭据。首次恢复完成后按 [单盘运维](PVE.md) 核实服务、分离迁移盘并复验。后续同布局升级以目标 FAT 检查结果为准，必须另外留出 16 MiB 安全空间，解包上限 512 MiB，并检查临时空间及实际 Overlay 余量。失败时升级助手可能已停止服务。

1. 使用隔离 PVE 克隆机，保留可回滚的完整系统盘和 EFI 变量，备份应用数据并核验。保持启动盘首选，另接一块**已预先格式化**的专用虚拟盘。要求整盘 ext4、无分区表、唯一文件系统标签 `PVE-XFER`，推荐独立 2 GiB 以上 VirtIO Block。不得使用业务盘、共享盘、USB 或系统分区。项目脚本不负责格式化。迁移盘需要独立权限保护，建议使用宿主机加密存储。
2. 查验 `blkid -c /dev/null -t LABEL=PVE-XFER -o device` 只有一个结果。不要将迁移盘作为 Samba 共享。助手只尝试正常卸载标准 /mnt/设备名 或 /mnt/PVE-XFER 自动挂载，拒绝占用和未知挂载。全程保留该盘，直到恢复及校验完成。不自动清理历史归档，定期检查剩余空间。
3. 从同一成功构建下载 IMG.GZ、pve-backup 和 SHA256SUMS，在可信电脑核对两文件完整性与构建提交。通过内网安全复制为 /tmp/fw.img.gz 和 /tmp/pve-backup。进入维护窗口，停掉其他所有会改写配置和数据库的业务。助手会停止 cron、OpenClash、Lucky、OpenList，失败后不会擅自重启写入者。
4. 在路由器克隆机执行以下一次性命令，用报告中的实际 64 位摘要替换占位符。**命令成功预检后立即刷写并重启。**

```sh
sh /tmp/pve-backup --legacy /tmp/fw.img.gz '<IMG.GZ 的 SHA256>'
```


## 历史资料，仅适用于 Phase 4.2 及更早版本

以下容量、命令和测试均为历史记录，不用于本次迁移。

5. 后续已运行 Phase 4.2 时，继续连接专用盘，用经过验证的同协议镜像执行 `sysupgrade /tmp/fw.img.gz`，不要加 -F。当前工作流仅验收普通保留配置路径。需要保留用户数据时不要用 -n。外部导入的 -f 归档不等于自动生成的一致性备份。未经实测的 LuCI 上传路径不可作为生产承诺。
6. 重启检查 `pve-disk plan`、`df -h /overlay`、`test ! -e /boot/pve.restore`、`test ! -e /boot/pve.busy`，再运行 accept.sh。核对上次启停设置、网络映射、OpenList 用户及每个存储、Lucky 业务配置、FRPS、Samba、Cron、Netdata 和主题。冷启动和热重启后复查。出现异常先阅读 [恢复指南](RECOVERY.md)。

### 容量及备份边界

不改变 32 MiB EFI 和 1024 MiB 基础根分区。构建检查 EFI 两份 FAT 和至少 10 MiB 可用空间。外部模式把配置存入独立盘并重新只读挂载回读。EFI 票据包含 UUID、随机目录、SHA256、展开字节数。目标在 mount_root 后、服务启动前只读核对并提取。无专用盘时保留最多 8 MiB 小归档路径，大配置必须使用专用盘。展开上限 512 MiB，需另留验证和系统余量；有足够磁盘也不保证任意数量的小文件或任意压缩比可恢复。若用户提供的归档可能超过限制，应先离线迁移。助手不接受自定义 Lucky 路径。存在用户备份规则时应先核对归档范围。

OpenClash 使用 -u 排除与 ROM 完全相同的文件，保留用户配置、订阅、覆写、GeoData、自定义核心、模型及训练数据。明确选择 Smart 且恢复了可执行 ELF 核心时保留用户选择。其他不同核心或模型沿用 previous.* 备份策略。默认仍为 Developer Alpha，不随镜像预装 Smart。签名 APK 验证后，仅在构建根目录追加桌面 CSS。不将 CSS 加入保留列表。若自行备份过整个 /www 或保留旧覆盖文件，需在克隆上核查。

下文为历史版本及回退说明。旧版直接 -f 小归档操作不适用于本轮首次大配置迁移。


使用官方 `25.12.2`、`r38135-0c4cd0f9920a`、`generic`、SquashFS 和 UEFI。目标根分区 1024 MiB，内核软件包版本 `6.12.103~0413601b1c3f0490e17f340fe09229ea-r1`。工作流主动触发，测试固件作为 GitHub Actions artifact 留存 30 天。

## 从 Phase3 迁移或遇到 preinit STOP

1. 若旧候选停在 `mount_root blocked`，关机保留故障盘副本及串口记录。从**升级前**的完整 PVE 备份还原到隔离克隆机。不要在故障盘上清除 GPT、重建 Overlay、删除事务标记或强行跳过保护。若没有可用的升级前备份，请先离线保全整盘及 EFI 中的配置归档，暂停刷写。
2. 保持 Q35、UEFI、SATA 和原磁盘容量。克隆机不可与生产机同时接入相同 LAN、拨号或占用同一 PCI 设备。按下方指南停服并另存应用数据。Phase3 没有 pve-backup，需要自行检查备份归档内实际文件，尤其是 OpenList、Lucky 和 OpenClash。核对本轮 IMG.GZ 哈希，执行 sysupgrade -T，准备下一步的配置归档。不要使用强制升级。
3. Phase3 克隆上停服并确认无写入后，使用 `sysupgrade -u -b /tmp/phase3.tgz` 排除与旧 ROM 相同的文件。先独立保存完整数据和原有核心。校验 `gzip -t /tmp/phase3.tgz`、`wc -c </tmp/phase3.tgz`、归档成员和解出后的数据库。8 MiB 是本项目 EFI 备份上限，超出要单独迁移应用数据，禁止截断归档。用 `sysupgrade -T /tmp/fw.img.gz` 检查已核验的镜像，确认备份完整后才在隔离克隆机执行 `sysupgrade -f /tmp/phase3.tgz /tmp/fw.img.gz`。小写 -f 指定备份，不能跳过镜像检查。重复升级使用新系统的 pve-backup。第一次迁移若把旧 ROM 中未修改的大文件一并恢复到 Overlay，会增加下次备份超限的风险。
4. 第一次启动内核在 preinit 之前可能仍打印 2163232 与 4194303 的差异。检查后续串口是否通过 GPT 验证、完成 mount_root。2 GiB 磁盘运行 `pve-disk plan` 应见 `GPT_backup=4194303`、根分区 `sectors=4126208`、`write=0`。检查 `df -h /overlay`、应用记录和网络。再冷启动与热重启核对，两次均不得重复改表。出现 STOP 或数据不符请回退整盘备份，勿在生产盘上尝试修复。
5. [磁盘布局与拒写条件](DISK.md#phase3-同布局迁移) 仅覆盖已核实的镜像。相同的 peer 值不能单独证明任意历史磁盘可修复。

## PVE 9.3.1 专项步骤

> [!WARNING]
> Phase 4 验收期间以 [构建报告](BUILD-REPORT.md) 所列镜像摘要为准。旧版 Release、自动更新后的新镜像与本轮产物不能互换测试结论。实机已恢复 OpenList 两个存储，Lucky 自更新为 3.10.0。候选使用官方 3.10.0 Beta 签名包。先对副本验证，不能用空库覆盖原备份。

1. **离线回滚点**　记录接口与 MAC 对应关系、EFI 变量盘、直通设备、存储挂载和启动顺序。停机后完整备份 PVE 虚拟机与外置数据盘，保留原盘。克隆机仅接隔离网桥，禁用自动启动，绝不同时接入两台同地址或同直通设备的虚拟机。
2. **配置与数据库**　在源系统先核对 Lucky、OpenList 实际数据目录。停止有写入的服务，在独立本地存储保留整个数据目录与权限。OpenList 默认 /etc/openlist/data.db。可在副本上用 SQLite 的 `.backup` 创建一致性备份，再运行 `PRAGMA integrity_check;`。不要单独复制活动主库或丢弃 WAL。保留历史库和新建库两套副本，分别核对用户、挂载与实际读取。已确认源系统备份列表覆盖 OpenList 和全部 56 个 Lucky 文件。仍须保留独立副本，升级后确认两个存储都能访问，Lucky 配置、证书和转发正常。
3. **备份核对**　仅在本地检查 `sysupgrade -l`，再用 `sysupgrade -b /tmp/pve-backup.tar.gz` 备份并转移到安全存储。查看归档成员，覆盖 /etc/config、/etc/dropbear、/etc/crontabs、/etc/openclash、/etc/config/lucky.daji、/etc/openlist、/etc/samba、FRPS 实际配置和自定义 SSH 文件。目标固件新增 keep.d 仅能影响之后的备份。本次备份由源系统决定。缺项单独保留，避免整份 overlay、模块、旧包数据库和白化设备。检查 firewall include，跳过已废弃的服务，保留 ZeroTier 三项引用。
4. **克隆验证**　PVE 选择 Q35、OVMF、CPU host、4 核、2048 MiB、2 GiB 磁盘并开启 Guest Agent。克隆升级保留原磁盘控制器。新部署可将 QCOW2 作为已有磁盘导入，设为启动盘，LAN 使用 VirtIO，WAN 初测接隔离网络。先用 `sha256sum` 校验制品。虚拟磁盘比镜像大时，在离线副本上用可信维护环境的 `sgdisk -v` 确认布局，仅在备份完成且确认为备用表位置问题后再评估 `sgdisk -e`，复查 GUID、边界与校验结果。不要调整根分区。
5. **保留配置升级**　在克隆机上传 IMG.GZ 至 /tmp，核对可用内存和摘要，执行 `sysupgrade -T /tmp/pve.img.gz`。无法识别磁盘、布局变化或日志异常立即停止。确认预检通过且备份可恢复后，仅在克隆机执行 `sysupgrade /tmp/pve.img.gz`。若旧系统 tar 提示 cron.update 消失，应停止操作。等 Cron 启动完成，重新创建备份，核对 gzip 完整性和 tar 清单。需要复用同次已核验备份时，可在副本上执行 `sysupgrade -f /tmp/pve-backup.tar.gz /tmp/pve.img.gz`。小写 -f 指定备份，仍需进行镜像预检。不要使用强制选项或全 Overlay 恢复。系统将重启，用原 LAN 地址连接。
6. **实机验收**　执行 `sh accept.sh` 和独立只读 `sh boot-probe.sh`，检查 PVE Guest Agent 实际响应、连续冷热启动、I210 直通、PPPoE 重拨、IPv6 PD 和代理、Lucky DDNS 与证书、外部 FRPC、端口映射、Samba 权限及定时任务。确认 OpenClash 订阅可用且无 Smart 策略组。不要把自己的日志、配置、备份或数据库提交到仓库。
7. **回滚**　断开候选机所有网络并关机。恢复原盘、EFI 变量盘和原数据快照，核实直通设备只有一个使用者。按原顺序启动旧机并复测 WAN、DNS、存储和转发。避免在旧版程序上直接使用已被新版迁移过的数据库。

## 新装默认 Developer 和网络精简

新装会启用 OpenClash 服务并将 `openclash.config.enable` 设为 `1`。未配置本地文件或订阅时，开机跳过重启和流量接管，导入有效配置后在 LuCI 保存并应用。可用 `/etc/init.d/openclash enabled && echo enabled` 检查启动链接，`uci -q get openclash.config.enable` 检查配置开关。有配置时再用 `pidof clash` 验证核心。保留配置升级应对照升级前的两个开关核查，用户主动禁用时无需为了让验收脚本通过而开启。

若已有 YAML 但解析失败，OpenClash 可能自行把 UCI 开关置为 0。修正配置后在 LuCI 重新启用、保存并应用，确认核心进程和 DNS 正常。

已移除高级重启及中文包。保留定时重启及中文包、CoreMark 和 RAMFree。旧系统自定义备份中若包含旧插件文件或第三方自动装包脚本，请在克隆上检查，不要把整份旧 Overlay 直接覆盖到新系统。

OpenClash 0.48.024 使用 [Developer 分支 Meta 核心](https://github.com/vernesong/OpenClash/tree/b39bb7f427773b2058e2458b05d2903165150a09/dev/meta) 的 linux-amd64-v3 版本，固定为 alpha-gaf0c8cd。Developer 对应 release_branch=dev，Smart 关闭。虚拟机须向客体暴露 x86-64-v3 指令集，特别是 AVX2、BMI2、FMA。建议 KVM 使用支持 v3 的宿主 CPU 直通。此核心不支持 type: smart。升级前必须在克隆机迁移依赖 Smart 的策略组。

保留配置升级会将恢复到标准路径的不同旧核心及 Model.bin 备份到 /etc/openclash/previous.XXXXXX，并切换至 Developer Alpha。外部存储和小闪存模式请另行检查。请在克隆机核对 /etc/openclash/core/clash_meta -v、核心架构及更新分支。静态默认值不会清空用户备份。已移除蜂窝协议、ModemManager、WireGuard 和基于 WireGuard 的 UNet，保留以太网、PPPoE 和 IPv6。升级前确认管理通路不依赖已移除接口，单独检查旧配置中的对应接口、路由和防火墙关联。新装包含 attendedsysupgrade 中文翻译，使用在线升级前仍需确认远端能够提供本项目的自定义 APK。

## 原版审计

- 比较官方 `openwrt-24.10` 的 `24a662bd8309844ccf51aba419de4978f4de3876` 和 Fork 的 `8ed3fbd9cb31a33c81d7b8bf474a822bd32af075`。Fork 领先 18 个提交、落后 15 个提交。GitHub 的三点比较出现 8 个文件，全部位于 `target/linux/mvebu`，涉及 QNAP QHora-321/322 的设备树、网络、LED、镜像和升级路径。 [固定提交比较](https://github.com/immortalwrt/immortalwrt/compare/24a662bd8309844ccf51aba419de4978f4de3876...DHDAXCW:8ed3fbd9cb31a33c81d7b8bf474a822bd32af075)
- 原发布标签指向项目提交 `667271299a0cd3f9e9479099a12d902444e8cd04`。标签内的 `defconfig` 选择 `x86/64 generic`，根分区设为 1028 MiB，选择 OpenClash、Lucky、Argon 和部分 nftables/iptables 组件。发布工作流在运行时拉取 Fork 的 24.10 分支并更新 feeds，发布步骤清理了 manifest 和 buildinfo。当前基线列表含 `base-files 1880~a5509690bb`，两边的源码仓库均可解析此提交。标签和基线分别用于审计，无法据此证明发布资产的完整输入。 [历史提交](https://github.com/DHDAXCW/OpenWRT_x86_x64/tree/667271299a0cd3f9e9479099a12d902444e8cd04) [原发布资产](https://github.com/DHDAXCW/OpenWRT_x86_x64/releases/tag/2026%E5%B9%B402%E6%9C%8823%E6%97%A5)
- 对非 Docker 发布资产校验 GitHub 提供的 SHA256 后，直接读取 GPT、SquashFS 和 opkg 数据。该镜像为 `24.10-SNAPSHOT r0-06337b5`、内核 `6.6.119`、根分区 1028 MiB，含 773 个包。资产内的 OpenClash 是 `0.47.055`，Lucky 是 `2.27.2-r1`，与现有系统的 786 包基线有 770 个同名包。镜像源码修订对应 `06337b564965eb6a0c0651ba259c2a2f01a699`，与当前官方 24.10 固定提交比较后领先 15 个提交、落后 292 个提交，三点比较依然只列出 8 个 `mvebu` 文件。最终迁移差异和版本下限按现有系统基线生成。 [原发布资产](https://github.com/DHDAXCW/OpenWRT_x86_x64/releases/tag/2026%E5%B9%B402%E6%9C%8823%E6%97%A5) [历史源码比较](https://github.com/immortalwrt/immortalwrt/compare/24a662bd8309844ccf51aba419de4978f4de3876...DHDAXCW:06337b564965eb6a0c0651ba259c2a2f01a699)
- 历史 `diy-part1.sh` 替换 Argon 和 v2ray-geodata，并克隆 helloworld、PassWall2、Nikki、dhdaxcw-app、iStore、5G-Modem-Support、Lucky、MosDNS 与 v2ray-geodata。脚本使用浮动分支，其中 MosDNS 指向 `v5`。`diy-part2.sh` 对 `config_generate` 设置新的 IP 和主机名。 [diy-part1.sh](https://github.com/DHDAXCW/OpenWRT_x86_x64/blob/667271299a0cd3f9e9479099a12d902444e8cd04/immortalwrt/diy-part1.sh) [diy-part2.sh](https://github.com/DHDAXCW/OpenWRT_x86_x64/blob/667271299a0cd3f9e9479099a12d902444e8cd04/immortalwrt/diy-part2.sh)
- 历史 `scripts/init-settings.sh` 设置 Argon、注释 ULA、删除两个开机链接，并留有一行已注释的关闭签名校验命令。`preset-clash-core.sh` 使用浮动核心和 geodata URL，`hook-feeds.sh` 可替换 feeds。标签下所审计的三个工作流只调用两段 `diy`，未找到对这些辅助脚本的调用。 [历史 scripts](https://github.com/DHDAXCW/OpenWRT_x86_x64/tree/667271299a0cd3f9e9479099a12d902444e8cd04/scripts)
- 失败运行在 rootfs 生成后调用 ISO 所需的 `mkisofs`。`prepare_rootfs` 会清理 rootfs 内的 `/boot`。x86 镜像规则从独立内核构建目录放入 `vmlinuz`，随后尝试复制可选的 `/boot`。现在只在目录存在时复制，最终检查 EFI ISO 中的内核及 EFI 启动文件。 [原失败运行](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/48124583365)

## 软件包与签名

- `release-lock.json` 固定 ImageBuilder、SDK、官方发行说明和七个 APK 索引的 SHA256。准备阶段使用官方钥匙验签，再由 APK 从固定的本地镜像索引解析及验证依赖和包内容。CI 保留 APK 签名检查。
- Phase 4 使用 [PVE world](pve/world) 重新解析依赖，仅对已确认移除的默认组件应用负向选择。owut-build.json 保留为旧版审计材料。最终包名变化需人工审核。
- OpenClash 正式版 APK `0.48.002` 低于 `0.48.019`。使用官方 `dev` 固定提交配方构建 `0.48.024`，仅提供 Developer `alpha-gaf0c8cd`。 [OpenClash 发布](https://github.com/vernesong/OpenClash/releases/tag/v0.48.002) [OpenClash 源码](https://github.com/vernesong/OpenClash/tree/c44feb081b9e260b52bb7f0d787e8fbe9b858307) [Mihomo 发布](https://github.com/MetaCubeX/mihomo/releases/tag/v1.19.35)
- Lucky `3.10.0-r1`（官方 Beta 渠道）、LuCI 和中文翻译 APK 来自官方项目发布站，按公钥和固定 SHA256 验证。SDK 回退使用固定 LuCI 和 Init 配方，以及官方闭源 Lucky x86_64 二进制。工作流可用 `test_lucky_sdk` 显式测试这个重新打包路径。 [Lucky 3.10.0 Beta 官方发布站](https://release.66666.host/v3.10.0beta/)
- OpenList 项目的 `SNAPSHOT-x86_64` 发布包包含 `4.2.10-r1`，当前找不到适用于该 APK 的可信上游验证公钥。因此使用官方 SDK、固定 OpenList 源码与前端、发行版对应的 Go 1.26.8 编译。新安装启动时创建数据库，并使用 TLS 校验。 [OpenList OpenWrt 发布](https://github.com/OpenListTeam/OpenList-OpenWRT/releases/tag/v4.2.10)
- `plugins.json` 记录每个置入的插件 APK 的版本、架构、来源、SHA256 和依赖。SDK 包使用本次构建的本地密钥签名。构建输出不包含私钥。FRPS 和 Argon 使用官方 ImmortalWrt 仓库。

## 迁移步骤

1. 在本地备份原虚拟机磁盘和配置，保留可冷启动的完整副本。把配置备份留在本地，包含 OpenClash 配置目录、Lucky 数据目录、OpenList 数据目录及 FRPS 设置。记录两块网卡的 MAC、LAN/WAN 映射、原分区起止位置和 UEFI 设置。
2. 下载完成构建的 Actions artifact，在解压目录执行 `sha256sum -c SHA256SUMS`。查看 `migration-diff.md`、`plugins.json`、`qemu-results.json`，确认自用的额外软件包和数据目录。QCOW2 用于新建测试虚拟机，`squashfs-combined-efi.img.gz` 用于升级验证。
3. 在隔离克隆上先用 `sysupgrade -l` 核对备份范围，按下文确认服务数据都已独立保存。再对 `squashfs-combined-efi.img.gz` 执行 `sysupgrade -T`。若报告分区布局变化，核对克隆使用的 GPT、EFI 和分区大小，再在克隆上试跑升级与配置恢复。遇到校验失败先排查镜像和磁盘，避免使用强制选项。
4. 仅在上述检查通过的隔离克隆执行 `sysupgrade /tmp/candidate.img.gz`（将已核验的升级镜像复制到该路径），保持默认配置保留，勿用 `-F` 或 `-n`。针对 24.10 → 25.12 的切换，保留网络、DHCP、Firewall4、LuCI 及各服务需要的数据，使用 25.12 自带的 APK 目录和软件源。FRPS 升级前用新版 `frps verify -c` 校验配置，检查绑定地址、认证和端口。
5. 在克隆机检查 LAN、Web 管理、PPPoE 认证、IPv6 前缀委派和四项核心服务。新刷使用 `10.10.10.2`、`OpenWrt` 与 Argon，保留配置的升级沿用原有 LAN、主机名、主题与 ULA。确认克隆和回滚磁盘都可启动后，再安排实际迁移。

## 克隆验收与回滚

先让源虚拟机关机，复制整个系统盘、外置数据盘和 OVMF 变量，记录虚拟网卡顺序及直通设备。用隔离网桥启动副本，确认备份可用。另将 sysupgrade -b 的配置备份留在本地加密存储。检查 sysupgrade -l 对照实际路径。Lucky 默认用 /etc/config/lucky.daji，OpenList 默认用 /etc/openlist，均可由 UCI 改写。先停止服务再备份整个目录，SQLite 运行中需使用一致性在线备份。恢复前在副本做 integrity_check，核对用户、存储、TLS 和重启后的访问。避免单独复制活动的 data.db。

克隆机用 sh accept.sh > /tmp/acceptance.txt 生成本地报告。PASS 仅表示所列探针通过，FAIL 需排查，SKIP 表示条件不足，MANUAL 表示需要人工操作。实体 WAN 切换前先断开原机，避免重复拨号和 MAC 冲突。逐一验证 DDNS、证书、转发、共享读写和 Netdata。回滚时关闭新机，恢复原系统盘、同一时间点的数据盘、OVMF 和网卡映射，再启动原机并检查拨号与服务。避免旧程序打开已迁移的唯一数据库副本。

## 第三阶段整合候选

新装 LAN 为 10.10.10.2，掩码 255.255.255.0。默认地址池 10.10.10.100 至 10.10.10.249。隔离测试时可将管理机设为同网段空闲地址。自定义地址、主题、主机名和 ULA 通过保留配置迁移。

## 当前发布流程

从[最新 Release](https://github.com/Jonekadsen/OpenWRT_x86_x64/releases/latest) 下载 IMG.GZ 或 QCOW2，用 sha256sum 对照 GitHub 在附件旁显示的 SHA256。完整报告和 SHA256SUMS 在对应的 Actions 产物中。每周一北京时间 04:17 自动检查，按需构建、测试和发布。没有更新时保留上次发布。旧版 [PR 验收记录](PHASE3.md) 仅供历史审计。

## Phase 4.1 磁盘验收与回滚

首次进入控制台后先等 `readlink /overlay/.fs_state` 返回 `2`。若长时间未就绪、出现 STOP 或没有真实 F2FS 挂载，请停止操作并保留故障副本。具体判据见 [磁盘管理说明](DISK.md)。

仅在断网的 PVE 克隆上使用。关机后备份整个虚拟机、EFI 变量盘、系统盘及独立数据盘，实际恢复到另一台离线虚拟机试启动。快照需要足够的存储余量。原盘与副本不能同时挂到一台虚拟机，复制的 PARTUUID 会产生歧义。

1. 选择同一个 combined EFI 镜像，导入空白虚拟盘，确认启动顺序。仅支持 512 字节逻辑扇区、标准三分区、未启用 extroot 的布局。先按 2 GiB 验证。保留串口与 PVE 控制台。
2. 默认 auto。首次开机前如需禁用，在离线 EFI 分区的 `boot/pve-mode` 中写一行 `disabled`。已启动时用 `pve-disk gpt-only`、`pve-disk disabled` 或 `pve-disk auto` 设定下一次启动策略，再正常关机、调整 PVE 容量、开机。切勿缩盘。模式存于 EFI，整盘升级会重写 EFI，不能假定升级后保留非默认模式。
3. 执行 `pve-disk --dry-run`、`df -k /overlay`、`sh accept.sh`。记录分区、可用空间和关键数据哈希，另存到安全位置。初次启动早期可能有内核 GPT 提示，以本次写后读回和下一次冷启动结果为准。
4. 升级前另做停机全盘备份。核对下载 SHA256、`sysupgrade -T /tmp/fw.img.gz`、实际分区结构及 `sysupgrade -l`。预期仅第二分区长度变化。若有其他差异或额外分区，禁止整盘写入。停掉所有自定义写入端及监控拉起任务。维护窗口运行 `pve-backup --stop-services`，会停止 Cron、OpenClash、Lucky、OpenList，失败也不会自动恢复服务。检查备份内容及回读结果，另存到离线加密介质。检查实际 Lucky 数据目录、Samba 权限、独立存储、FRP 和自定义规则，不能只凭命令退出码判断备份完整。超过容量限制要另行迁移，不能删库凑空间。
5. 仅在已验证的同版克隆上用 `sysupgrade -f /tmp/pve-upgrade/config.tgz /tmp/fw.img.gz`。小写 f 复用验过的配置归档，不跳过镜像检查。整盘覆盖会清空旧 Overlay，归档之外的文件需要从独立备份恢复。绝不在主路由上试验。核对 EFI 启动、容量、数据库完整性、网盘记录和 Lucky 实际服务，再做关机、热重启和配置回读。
6. 出现 STOP、pve.busy、CRC 异常或容量不符，立即保留串口输出，关闭虚拟机，复制故障盘留证。离线只读挂载 EFI 查看 boot/pve.busy 与 boot/gpt.before。后者仅含扩容前前 34 个扇区和原备用表的 33 个扇区，不含用户数据。不要清除状态标记、格式化、恢复旧分区边界或对挂载卷运行 resize.f2fs。优先恢复扩盘前完整备份和匹配 EFI 变量盘，隔离确认应用数据后再切回。单独刷旧镜像不能恢复 Overlay。

> [!CAUTION]
> 若怀疑 GPT 原先损坏，不要先开机检查。在本次隔离实验中，OVMF 在进入 GRUB 时已经改写了错误的备用 GPT 头。disabled 无法限制 Linux 启动前的写入。请在宿主离线只读检查副本，见 [实测边界](DISK.md#ovmf-在-linux-启动前的写入边界)。

### 固件内置官方上游套件

安装带有 upstream 套件的整盘镜像后，在「系统 → 官方更新」查看本机包和上游渠道，在「服务 → AdGuard Home」使用 MinimaxFlora 界面。保留官方 adguardhome 服务，中文包随界面安装。没有启用自建源，检测更新不会安装软件。安装和回滚按钮仅处理另行审核、由管理员放置的 AdGuard Home 界面包。

OpenList、Lucky 和 AdGuard Home 界面按套件管理。OpenClash 使用 Dev 和 amd64-v3 Alpha。不要把旧的 /etc/apk/world 或旧 APK 数据库覆盖回新系统。升级前在 PVE 克隆机上验证备份恢复，停止写入后备份 SQLite 和 Lucky 数据，保留可恢复的整盘快照。使用本项目同布局镜像进行保留配置升级。官方 ASU 无法提供这些独立命名的包，不要用它重建此镜像。回滚优先恢复完整快照。
