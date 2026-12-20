# ImmortalWrt 25.12.2 x86/64 迁移

使用官方 `25.12.2`、`r38135-0c4cd0f9920a`、`generic`、SquashFS 和 UEFI。目标根分区 1024 MiB，内核软件包版本 `6.12.103~0413601b1c3f0490e17f340fe09229ea-r1`。工作流主动触发，测试固件作为 GitHub Actions artifact 留存 30 天。

## 原版审计

- 比较官方 `openwrt-24.10` 的 `24a662bd8309844ccf51aba419de4978f4de3876` 和 Fork 的 `8ed3fbd9cb31a33c81d7b8bf474a822bd32af075`。Fork 领先 18 个提交、落后 15 个提交。GitHub 的三点比较出现 8 个文件，全部位于 `target/linux/mvebu`，涉及 QNAP QHora-321/322 的设备树、网络、LED、镜像和升级路径。 [固定提交比较](https://github.com/immortalwrt/immortalwrt/compare/24a662bd8309844ccf51aba419de4978f4de3876...DHDAXCW:8ed3fbd9cb31a33c81d7b8bf474a822bd32af075)
- 原发布标签指向项目提交 `667271299a0cd3f9e9479099a12d902444e8cd04`。标签内的 `defconfig` 选择 `x86/64 generic`，根分区设为 1028 MiB，选择 OpenClash、Lucky、Argon 和部分 nftables/iptables 组件。发布工作流在运行时拉取 Fork 的 24.10 分支并更新 feeds，发布步骤清理了 manifest 和 buildinfo。当前基线列表含 `base-files 1880~a5509690bb`，两边的源码仓库均可解析此提交。标签和基线分别用于审计，无法据此证明发布资产的完整输入。 [历史提交](https://github.com/DHDAXCW/OpenWRT_x86_x64/tree/667271299a0cd3f9e9479099a12d902444e8cd04) [原发布资产](https://github.com/DHDAXCW/OpenWRT_x86_x64/releases/tag/2026%E5%B9%B402%E6%9C%8823%E6%97%A5)
- 对非 Docker 发布资产校验 GitHub 提供的 SHA256 后，直接读取 GPT、SquashFS 和 opkg 数据。该镜像为 `24.10-SNAPSHOT r0-06337b5`、内核 `6.6.119`、根分区 1028 MiB，含 773 个包。资产内的 OpenClash 是 `0.47.055`，Lucky 是 `2.27.2-r1`，与现有系统的 786 包基线有 770 个同名包。镜像源码修订对应 `06337b564965eb6a0c0651ba259c2a2f01a699`，与当前官方 24.10 固定提交比较后领先 15 个提交、落后 292 个提交，三点比较依然只列出 8 个 `mvebu` 文件。最终迁移差异和版本下限按现有系统基线生成。 [原发布资产](https://github.com/DHDAXCW/OpenWRT_x86_x64/releases/tag/2026%E5%B9%B402%E6%9C%8823%E6%97%A5) [历史源码比较](https://github.com/immortalwrt/immortalwrt/compare/24a662bd8309844ccf51aba419de4978f4de3876...DHDAXCW:06337b564965eb6a0c0651ba259c2a2f01a699)
- 历史 `diy-part1.sh` 替换 Argon 和 v2ray-geodata，并克隆 helloworld、PassWall2、Nikki、dhdaxcw-app、iStore、5G-Modem-Support、Lucky、MosDNS 与 v2ray-geodata。脚本使用浮动分支，其中 MosDNS 指向 `v5`。`diy-part2.sh` 对 `config_generate` 设置新的 IP 和主机名。 [diy-part1.sh](https://github.com/DHDAXCW/OpenWRT_x86_x64/blob/667271299a0cd3f9e9479099a12d902444e8cd04/immortalwrt/diy-part1.sh) [diy-part2.sh](https://github.com/DHDAXCW/OpenWRT_x86_x64/blob/667271299a0cd3f9e9479099a12d902444e8cd04/immortalwrt/diy-part2.sh)
- 历史 `scripts/init-settings.sh` 设置 Argon、注释 ULA、删除两个开机链接，并留有一行已注释的关闭签名校验命令。`preset-clash-core.sh` 使用浮动核心和 geodata URL，`hook-feeds.sh` 可替换 feeds。标签下所审计的三个工作流只调用两段 `diy`，未找到对这些辅助脚本的调用。 [历史 scripts](https://github.com/DHDAXCW/OpenWRT_x86_x64/tree/667271299a0cd3f9e9479099a12d902444e8cd04/scripts)
- 失败运行在 rootfs 生成后调用 ISO 所需的 `mkisofs`。`prepare_rootfs` 会清理 rootfs 内的 `/boot`。x86 镜像规则从独立内核构建目录放入 `vmlinuz`，随后尝试复制可选的 `/boot`。现在只在目录存在时复制，最终检查 EFI ISO 中的内核及 EFI 启动文件。 [原失败运行](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/48124583365)

## 软件包与签名

- `release-lock.json` 固定 ImageBuilder、SDK、官方发行说明和七个 APK 索引的 SHA256。准备阶段使用官方钥匙验签，再由 APK 从固定的本地镜像索引解析及验证依赖和包内容。CI 保留 APK 签名检查。
- owut 的 `diff_packages: true` 交由 ASU 对期望包集合和默认包求差。当前请求包含 378 个顶层包，没有显式负项。顶层包可能通过依赖省略默认项，直接将省略项全部转换成排除项会影响默认功能。`package-selection.json` 记录 ASU 推导的缺省项，以及实际采用的显式排除和审核后的替换。APK 依赖解析可能引入其他包，最终 manifest 是实际安装记录。 [owut 生成请求](https://github.com/efahl/owut/blob/db17536ec5cbcc6a76a51e65f3d192b6a2184abb/files/owut#L1941) [ASU 求差](https://github.com/openwrt/asu/blob/main/asu/util.py#L302)
- OpenClash 正式版 APK `0.48.002` 低于 `0.48.019`。使用官方 `dev` 固定提交配方构建 `0.48.024`，默认 Smart `alpha-smart-gfbac0b0`，Standard 可选 Mihomo `v1.19.35`。 [OpenClash 发布](https://github.com/vernesong/OpenClash/releases/tag/v0.48.002) [OpenClash 源码](https://github.com/vernesong/OpenClash/tree/c44feb081b9e260b52bb7f0d787e8fbe9b858307) [Mihomo 发布](https://github.com/MetaCubeX/mihomo/releases/tag/v1.19.35)
- Lucky `3.8.1-r1`、LuCI 和中文翻译 APK 来自官方项目发布站，按公钥和固定 SHA256 验证。SDK 回退使用固定 LuCI 和 Init 配方，以及官方闭源 Lucky x86_64 二进制。工作流可用 `test_lucky_sdk` 显式测试这个重新打包路径。 [Lucky 3.8.1 官方发布站](https://release.66666.host/v3.8.1/)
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

先备份 /etc/openclash、/etc/config/openclash、实际核心目录和 Smart 模型。标准 Mihomo 的语法检查无法证明 Smart 策略和模型兼容。使用 Smart 的设备先在克隆恢复已校验的原核心与模型，确认权限、架构、配置校验、策略选择和本地连接，再决定切换。旧 FRPS 配置用 frps verify -c 检查，必要时在副本迁移到 TOML。

克隆机用 sh accept.sh > /tmp/acceptance.txt 生成本地报告。PASS 仅表示所列探针通过，FAIL 需排查，SKIP 表示条件不足，MANUAL 表示需要人工操作。实体 WAN 切换前先断开原机，避免重复拨号和 MAC 冲突。逐一验证 DDNS、证书、转发、共享读写和 Netdata。回滚时关闭新机，恢复原系统盘、同一时间点的数据盘、OVMF 和网卡映射，再启动原机并检查拨号与服务。避免旧程序打开已迁移的唯一数据库副本。

### Smart 兼容性

用标准版 1.19.34 和 1.19.35 分别 运行带 type: smart、proxies: [DIRECT] 策略组的合成 YAML，校验明确返回 unsupported type: smart。OpenClash init 在 smart_enable=1 或 core_type=Smart 时检查版本中的 smart/oix 标识，找不到时可能尝试联网下载。升级前在断网克隆机停止 OpenClash 并关闭自动启动，单独保存 /etc/openclash/core/clash_meta、实际软链接目标、模型、策略组和校验值，若使用 /tmp 或外置目录须独立持久化。检查归档中包含所需文件，恢复已确认来源的原核心与模型，核对 SHA256 后再试运行原配置。无法恢复时回滚，避免静默换用标准核心。不要上传任何实际配置。

## 第三阶段整合候选

新装 LAN 为 10.10.10.2，掩码 255.255.255.0。默认地址池 10.10.10.100 至 10.10.10.249。隔离测试时可将管理机设为同网段空闲地址。自定义地址、主题、主机名和 ULA 通过保留配置迁移。

默认 Smart 使用 OpenClash 官方 core 分支固定提交的 linux-amd64-compatible 静态核心，支持 gVisor 和 LightGBM。Standard 为可选的普通 Mihomo。Smart 核心与 Model.bin 的来源和 SHA256 见 plugins-lock.json。升级前必须在旧机核实 sysupgrade -l 包含 /etc/config/openclash、/etc/openclash/core/clash_meta、/etc/openclash/Model.bin 和自己的规则与数据。未列入时先在克隆机将这些路径逐行加入 /etc/sysupgrade.conf 并再次核对备份。临时目录、软链接目标和外置模型必须另存。升级测试使用合成标记文件验证覆盖优先级，真实旧核心需在本地核对摘要并试跑。不要在保留 Smart 配置时选择 Standard。

## 正式合并前后的检查

[权限验收记录](PHASE3.md) 已验证 Actions 自动创建全新草稿、重复运行不增加提交或 PR、无更新跳过和摘要错误拦截。只需审阅 #4，测试草稿不进入正式分支。保留人工批准，禁止将 Standard 权限测试产物用于 Smart 迁移。合并后确认两项定时工作流均在默认分支运行。当前软件源和镜像输入未变，下载 [Smart 完整产物](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50582363743/artifacts/17349065752) 后核对 SHA256SUMS 和 PHASE3.md 中的两项镜像摘要。克隆机必须使用独立网络，核实 10.10.10.0/24 与上游没有冲突。保留配置时请沿用原 LAN 地址。
