<div align="center">
  <img src="docs/assets/immortalwrt.svg" width="100%" alt="ImmortalWrt x86/64 · UEFI · SquashFS · 1024 MiB">
  <p><strong>面向 x86 软路由与虚拟机的中文固件</strong> · 官方 ImageBuilder + SDK · 每日按需更新</p>

[![最新发布](https://img.shields.io/github/v/release/Jonekadsen/OpenWRT_x86_x64?label=Release&color=0f9386&style=flat-square)](https://github.com/Jonekadsen/OpenWRT_x86_x64/releases/latest)
[![自动检查](https://img.shields.io/github/actions/workflow/status/Jonekadsen/OpenWRT_x86_x64/daily-monitor.yml?branch=main&label=Actions&style=flat-square)](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/workflows/daily-monitor.yml)
[![下载次数](https://img.shields.io/github/downloads/Jonekadsen/OpenWRT_x86_x64/total?label=Downloads&color=5866c5&style=flat-square)](https://github.com/Jonekadsen/OpenWRT_x86_x64/releases)

**[📥 下载最新固件](https://github.com/Jonekadsen/OpenWRT_x86_x64/releases/latest)　·　[迁移与回滚](imagebuilder/MIGRATION.md)　·　[只读验收](imagebuilder/accept.sh)　·　[构建记录](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions)**

</div>

## PVE 原生精简

**Phase 4.3 · PVE 9.3.1 单盘实机验收通过**　[实机记录](imagebuilder/TEST-REPORT.md) · [单盘部署](imagebuilder/PVE.md) · [升级指南](imagebuilder/MIGRATION.md) · [故障恢复](imagebuilder/RECOVERY.md)

| 当前环境 | 推荐操作 |
| --- | --- |
| 4.3 同布局，512 MiB 启动分区 | 在 LuCI 上传核验过的 IMG.GZ，勾选保留配置。常规升级无需迁移盘 |
| 4.2 双盘，32 MiB 启动分区 | 先完整备份，用一次性助手过渡。恢复验收并正常关机后仅分离 VirtIO0 |
| 全新 PVE | 导入 QCOW2，使用 Q35、OVMF、CPU host 和至少 2 GiB 系统盘。始终保留 EFI Disk |

本版采用原生 OpenClash 界面和 Developer Alpha 核心。Lucky 3.10.0 Beta 是单独批准的官方签名包，仍属于预发布软件。其签名公钥、三个 APK、可执行文件及来源均锁定，其他 Beta 不获自动授权。

[Phase 4 设计与限制](imagebuilder/PHASE4.md) · [实机软件包差异](imagebuilder/PACKAGE-DIFF.md) · [验收报告](imagebuilder/BUILD-REPORT.md)

固件内置 **MinimaxFlora 适配版 LuCI 与简体中文包**，沿用 ImmortalWrt 的 AdGuard Home 核心、服务用户和配置目录。管理入口在「服务 → AdGuard Home」。新装不自动接管 DNS。

「系统 → 官方更新」显示本机版本和上游渠道。只有另行在本机放置审核过的 AdGuard Home 界面包，才能使用安装和回滚按钮。其他套件随本项目镜像交付。参见[升级与回滚说明](imagebuilder/MIGRATION.md)。

本分支面向 VirtIO LAN 和 Intel I210 WAN。以实机验证的 569 包为审核基线，保留 QEMU Guest Agent、CoreMark、RAMFree 和定时重启及其中文包。DDNS 由 Lucky 接管。升级前请核对 Lucky 版本与 OpenList 备份。

## 选择镜像

打开 [最新 Release](https://github.com/Jonekadsen/OpenWRT_x86_x64/releases/latest)，展开 **Assets**。按扩展名选择同一版固件，按使用场景选一个即可。

| 使用场景 | 下载文件 | 使用方式 |
| :--- | :--- | :--- |
| **升级已有系统** | `…combined-efi.img.gz` | 保留压缩格式，先在克隆机上用 `sysupgrade -T` 检查兼容性 |
| **新建 QEMU / KVM 虚拟机** | `…combined-efi.qcow2` | 作为已有磁盘导入，使用 UEFI 启动，首次启动接入隔离网络 |

Release 只上传 IMG.GZ 和 QCOW2。完整验收报告、软件包清单、迁移助手和 `SHA256SUMS` 请从发布说明中的构建记录进入 **Actions → Artifacts** 下载，保留 30 天。

下载后运行 `sha256sum 文件名`，与 GitHub 附件旁的 SHA256 核对。两个 **Source code** 压缩包用于查看构建源码和版本锁，不能刷写。

> [!IMPORTANT]
> **首次安装**时将电脑接入 LAN，访问 [10.10.10.2](http://10.10.10.2/)，尽快设置管理密码。**保留配置升级**后请继续使用原来的 LAN 地址。避免在已有 DHCP 服务器的网络中直接启动克隆机。

## 固件一览

| 项目 | 配置 |
| :--- | :--- |
| 系统 | ImmortalWrt 25.12 系列 · x86/64 generic · UEFI · SquashFS |
| 存储与资源 | 512 MiB FAT · 1024 MiB 基础根分区 · F2FS 自动扩容 · 测试环境为 4 vCPU、2 GiB 内存、2 GiB 磁盘 |
| 管理 | `10.10.10.2/24` · 主机名 `OpenWrt` · Argon 主题 · LuCI 在线升级中文翻译 |
| 网络 | VirtIO · Intel igb · PPPoE · IPv6 · Firewall4 / nftables |
| 服务 | OpenClash · Lucky · OpenList · AdGuard Home · FRPS · Samba · Netdata · Lucky DDNS |

**OpenClash** 新装默认开机自启。未配置时等待导入，保留配置升级沿用用户开关。使用 Developer Alpha `linux-amd64-v3`。请确认宿主机支持 x86-64-v3，并向虚拟机透传相应 CPU 指令集。旧配置如含 `type: smart` 策略组，请先在副本上调整并验证。此版本不带 Smart 核心、蜂窝网络、WireGuard 或 UNet。

## 从旧系统迁移

1. **备份**　导出系统配置，单独备份插件数据、证书与数据库。停机后创建整盘快照，保留可启动的原盘。
2. **试升**　在隔离克隆机核对网卡 MAC、LAN / WAN 顺序及镜像摘要。兼容性检查失败时停止升级，切勿强刷。
3. **验收**　按 [中文迁移指南](imagebuilder/MIGRATION.md) 运行 [本地只读脚本](imagebuilder/accept.sh)，再验证拨号、IPv6 前缀、代理、存储和端口转发。
4. **切换**　在实际虚拟化平台连续冷启动和热重启，确认稳定后再替换原机。出现异常时先关闭新机，再挂回原盘。

> [!NOTE]
> QEMU TCG 环境曾出现连续热重启超时。自动测试不能覆盖物理 I210 直通、运营商认证或个人服务数据。详见 [阶段验收记录](imagebuilder/PHASE3.md)。

## 每日更新如何运行

**每天北京时间 08:17（UTC 00:17）**，[每日固件更新检测](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/workflows/daily-monitor.yml) 计划检查官方 25.12 系列、签名软件源和插件。无适用更新时跳过构建与发布。

仅由 GitHub Actions 定时触发。北京时间 **09:37、12:07、16:07** 分别补查运行记录。各时段串行，按 UTC 日期去重，主检查漏跑或失败时补检，成功后跳过。GitHub 可能延迟或遗漏定时事件。手动运行每日检测也会去重，需要重新扫描时可使用下方 ImageBuilder 的 `daily` 入口。

有更新时，检测工作流调用 ImageBuilder 工作流，复用同一次运行的候选锁，在检测记录下展开 `firmware` 查看构建和发布步骤。随后执行 SDK 和 ImageBuilder 构建。签名、依赖、软件包清单、QEMU 启动和原版升级测试通过后，才会从 `main` 发布两份镜像。发行版固定 25.12.2，新发行版单独审核。

OpenClash 仅跟踪 Dev 插件目录（包含同版本代码变动），Mihomo 仅跟踪 amd64-v3 Alpha。OpenList 使用官方核心与 OpenWRT Release 配方，核对 Web 版本。MinimaxFlora 只更新适配界面和中文包。Lucky 同时记录 Beta 和正式版，仅已审核的 3.10.0 Beta 可以发布，后续正式版需验签。AdGuard Home 核心与 Netdata 仅使用签名的 ImmortalWrt 索引，Netdata 新版必须通过服务启停和关机回归。无关索引变化不单独触发固件编译。

<details>
<summary><strong>查看手动运行模式与版本追溯方法</strong></summary>

进入 [Actions → Run workflow](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/workflows/immortalwrt-imagebuilder.yml)，选择运行模式。

| 模式 | 行为 |
| --- | --- |
| `daily` | 执行完整检查，有更新且通过测试才发布，兼容旧入口 `weekly` |
| `verify` | 有更新时构建并校验发布条件，允许同日复测，不写入标签或发布 |
| `audit` | 仅核验渠道和候选差异，不构建、不发布 |
| `build` | 默认只构建。仅 main 新构建可显式勾选发布、原版升级和重启矩阵，全部通过后才发布 |
| `plugins` | 仅检查插件 |
| `release` | 仅检查官方发行版与软件源 |

每次发布以构建完成时的 UTC 日期作为标题和标签，例如 **2026年12月20日**。同一天已发布时不会覆盖原镜像。下一次检查从最新发布标签读取锁定文件与索引清单，保持 `main` 不变。完整日志、清单和迁移报告可在对应 Actions 运行的 Artifacts 中获取，保留 30 天。

</details>

---

### 鸣谢与使用说明

基于 [ImmortalWrt](https://github.com/immortalwrt/immortalwrt) 和 [OpenWrt](https://github.com/openwrt/openwrt)，接续 [DHDAXCW 原项目](https://github.com/DHDAXCW/OpenWRT_x86_x64) 的 x86/64 固件维护。感谢 [Lean](https://github.com/coolsnowwolf/lede)、[P3TERX](https://github.com/P3TERX/Actions-OpenWrt) 与 [SuLingGG](https://github.com/SuLingGG/OpenWrt-Rpi) 的贡献。

请遵守所在地法律法规。本项目固件禁止用于商业盈利用途。个人维护，不承诺提供技术支持或保证无缺陷。请自行评估使用风险，维护者不承担使用造成的损失。
