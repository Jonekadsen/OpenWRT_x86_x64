# 当前候选 · OpenClash Developer Alpha

[下载 IMG.GZ、QCOW2、manifest 和报告](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50614524940/artifacts/17361846246) · [升级复测](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50614524940) · [官方 Developer 版本检查](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50612602142)

仅构建 OpenClash 0.48.024 的 linux-amd64-v3 Developer Alpha，版本 alpha-gaf0c8cd。虚拟机须支持 x86-64-v3。升级会切换核心并将标准路径中恢复的不同旧核心与 Model.bin 移至 /etc/openclash/previous.XXXXXX。请在升级前替换 type: smart 策略组。详见 [迁移指南](MIGRATION.md)。

[构建 b5e3297](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50612599956) 首次升级检查早于初始化完成。测试提交 d27c3d3 等待首次启动脚本完成和 LAN 就绪，校验原产物摘要后再次通过新装与原版升级。新装验证中文翻译文件、状态页面移除、核心设置和代理连接，升级验证 Alpha 生效与合成旧文件备份。未重跑冷热重启矩阵。

|镜像|SHA256|
|---|---|
|IMG.GZ|12c7dc56a2576ae807b1ed6020d8c5c1bf253a6efe4d2c780e0f9889ea6463f6|
|QCOW2|4fc2dd79d50a26c3deaa0075a27dd7665dfd202c58d66abcc43ea6ae3fc47432|

707 包。较上一个 740 包镜像移除蜂窝网络、WireGuard、UNet 及相应依赖共 34 包，增加 luci-i18n-attendedsysupgrade-zh-cn。对原始 786 包基线，新增 34，移除 113，降级 0，必需组件缺失 0。以下 Smart 和 Standard 记录仅供历史审计，不适用于当前镜像。

---

# 第三阶段候选验收

[整合 PR #4](https://github.com/Jonekadsen/OpenWRT_x86_x64/pull/4) 包含 #1、#2、#3 的提交。只需审阅整合 PR。保留人工批准。#5 只用于受控实验，不应合并。

## 固件与证据

[Smart 全量构建](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50578160210) 的固件提交为 `ad6ffdf2640e50eb6fa659dd96f658bf3c863362`。后续变更仅涉及重启测试、测试机权限与文档。[完整产物](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50578160210/artifacts/17347391663) 保留 30 天。[独立核验后提取的报告](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50580114387/artifacts/17347197683) 不含镜像，所在运行稍后在单线程 TCG 等待网桥时失败。以完整产物内的 SHA256SUMS 为准。

|文件后缀|SHA256|
|---|---|
|squashfs-combined-efi.img.gz|7f44d0bf798e17ae8f6d3053576877eb21dbf33e7572cb75ee5475ab0d03882b|
|squashfs-combined-efi.qcow2|ab9d995bf0059278fc1c18a919dd9e8822beb3701c0a9605b73790c8927b80ee|

- PASS 新机 25 项和原版升级 18 项检查。升级使用公开镜像 r0-06337b5，非用户实际 r33991。保留合成 192.168.76.1、ULA、主题、主机名和 Smart 标记文件。备份清单显式包含核心与模型。OpenList 验证一致性 SQLite 样本、启动和重启后的记录与 TLS 设置。
- PASS 10.10.10.2/24、LuCI 登录挑战、SSH 横幅、LAN DNS、DHCP 池和监听、WAN DHCP、模拟网关路由、NAT 规则、TProxy 规则语法、TUN 创建、Lucky 重启、FRPC 认证转发。隔离 slirp 不提供 DHCP 网关，测试仅在临时虚拟盘上使用 netifd 添加网关。未做外部 LAN 客户端租约或公网转发验证。
- PASS Smart 使用 [OpenClash 官方归档](https://github.com/vernesong/OpenClash/tree/b39bb7f427773b2058e2458b05d2903165150a09/dev/smart) 的 linux-amd64-compatible 静态核心 alpha-smart-gfbac0b0，归档 Git 对象 2fcf7cdc41417f8fbfc25a3d9aa14b198152cbd9。锁定的 Model.bin 对应 [LightGBM 官方资产](https://github.com/vernesong/mihomo/releases/tag/LightGBM-Model) 530723858。合成 smart 策略组、模型加载及通过代理访问本地 HTTP 通过。DIRECT 探针不证明真实节点选择效果。现有文件保留测试只验证标记内容。
- PASS [Standard 和 Lucky SDK 回退](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50578161854) 是独立构建。IMG.GZ 为 8b39582567c75003f7e442fb98ee3356e93d6e89d01d2c2287b489fd231b238f，QCOW2 为 4262f4affdc15bb8dc49f16ab2cac87e5115be6f0ccbf9466dd837baa23db9b0。SDK 重新打包官方闭源 Lucky。标准 Mihomo v1.19.35 本地解析相同 smart 组明确报 unsupported type，不能替代 Smart。
- PARTIAL 基线 786 包，当前 740 包，新增 33，移除 79，升级 624，版本等价 1，[翻译格式变化 2](TRANSLATIONS.md)，其余降级 0，必需包缺失 0。替换项是移除和新增中的对应关系。Samba、DDNS、Netdata、QEMU Guest Agent、DiskMan 在内。注意 Argon Config、iStore、MosDNS、Nikki、SSR Plus 和外部脚本依赖。详见产物 package-compatibility-audit.md。

## 重启矩阵

[最终工作流复测](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50582363743) 使用测试提交 `32a607a60918ac84b77b4479dbc0133b2070f9e2`，复核构建提交和全部摘要，再次通过启动、原版升级及矩阵。[含重启串口的完整产物](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50582363743/artifacts/17349065752) 中两个镜像 SHA256 与全量构建一致。本轮 TCG 和 KVM 分别通过三次冷启动和三次连续热重启。TCG 第二次热重启两次检查相隔约 212 秒。结合下列相同镜像对照，TCG 长期稳定性仍为 PARTIAL，无法由一次通过判定修复。

均使用上述 Smart QCOW2 的写时复制盘，QEMU 8.2.2、q35、OVMF 4M、VirtIO 块设备、2 GiB 内存和磁盘，默认 4 vCPU。每组启动三块独立临时盘，首块盘原地连续重启，遇到超时保留日志并结束该链。每次检查 UEFI、内核、SquashFS、LAN、dnsmasq、Dropbear、uHTTPd 和 fw4。应用层完整测试单独执行。

|参数与运行|冷启动|连续热重启|
|---|---|---|
|[KVM host](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50581313803)|3/3|PASS 3/3|
|[TCG max、多线程及单线程](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50580745025)|各 3/3|FAIL 首次在 GRUB 后超时|
|[TCG qemu64、max 关闭 LA57](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50581607253)|各 3/3|FAIL 首次分别停在 GRUB 后和 machine restart|
|[TCG 单 vCPU、关闭 SMM、增加 RNG](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50582389323)|各 3/3|FAIL 前两组第二次停在 GRUB 后，RNG 组首次最后输出为 igb 初始化|

KVM 也出现 GRUB search 命令提示，随后能正常引导。现有证据不足以认定 GRUB 或 igb 为根因。最初 KVM 冷启动第二次进程因设备权限被拒，使用临时 Runner 的 kvm 组修复。单线程 TCG 早期控制台出现时驱动尚未加载，现把网桥就绪与服务断言分开计时。保留热重启失败门槛。实际平台需复测克隆机，暂不推荐 TCG 生产迁移。

## 更新流程

[插件](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50580131797)和[软件源](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50580133901)的手动发现没有产生候选。25.12.99 为模拟测试，覆盖候选 ABI 路径和跨大版本拒绝，模拟下载和验签不代表新发行版已验证。

[受控流程](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50578171242) 仅在测试分支把 Standard 设为 1.19.34，从上游发现 1.19.35。第一次旧机升级遇到 RCU 停顿后超时。第二次通过 workflow_call 完成构建与升级，推送仅修改插件锁的分支，[自动建 PR 被 GitHub 拒绝](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50578171242/job/156075070935)。维护连接建立草稿 #5 后第三次成功更新已有 PR。测试不依赖机器人 push 再触发 CI。

### 权限开放后的独立验收

默认分支尚未登记新工作流。测试分支将插件工作流放到已登记的手动入口，仅调整复用工作流的相对路径，未向工作流注入个人令牌。正式 Smart 镜像仍使用上文摘要。

|验收|结果与证据|
|---|---|
|从零创建|PASS [首次运行](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50589275169) 用独立分支将 Standard 设为 1.19.34，发现真实 1.19.35。候选锁 SHA256 为 f485aaa10641923515bba3a37f2ce52c7b671d24099b516ae1794c6dfe6256f5，与 #4 相同。|
|测试先于推送|PASS 构建、启动及原版升级在 UTC 06:21:41 完成，06:21:43 才开始 [propose](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50589275169/job/156103698836)，06:21:49 由 github-actions 创建全新[草稿 #6](https://github.com/Jonekadsen/OpenWRT_x86_x64/pull/6)。只改插件锁，未使用 #5。|
|故障拦截|PASS [负向实验](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50589296742) 只在一次性验证工作区破坏源码摘要，构建因 SHA256 不符失败，提案跳过，无推送和 PR。|
|无更新|PASS [插件检查](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50589270855) 无候选，跳过验证与提案，分支未变化。[官方检查](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50589277467) 确认 25.12.2 仍为最新稳定版，七个索引签名、摘要及 ABI 通过。|

[重复运行](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50590708273) 的首次尝试在原版升级第九项后遇到串口超时，提案正确跳过。原条件重跑后，构建、升级、提案均通过。PASS [推送日志](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/50590708273/job/156113370567) 显示 Everything up-to-date。仅更新 #6 的报告链接，前后均为一个提交 a94cdafef7308b3ba4e2a215c28d069b5b7eb085，未创建重复 PR 或空合并提交。验收后已关闭 #6 并删除本次四个临时分支。

重复构建的 IMG.GZ 摘要为 0e7351398f0c3b5ffe5c6649e1ea96e06d0d13833fc4b4ef4fb07c4c02d41a9a，QCOW2 为 c14777c0b28f9fca2961b56be2721e41fe8fa34a317dd2d29fdfa4fe233a7baf。相同输入的两次独立构建未实现逐字节相同。每次报告只适用于当次镜像。

首次受控 Standard 构建的 IMG.GZ 摘要为 22fb6f0da2cbeab5e0b581a583b18a0bac32ff547eec921a5a7c7588941975c0，QCOW2 为 04b00353691c76edebe7d7d5ec3fd02cb285ae97423aaf59d9801643c0ac285c。它只用于权限验收。

PASS 发现和构建只读。仅 propose 作业使用 contents 和 pull-requests 写入权限及 actions 读取权限，无自动合并或自动批准步骤。MANUAL 默认分支接纳工作流后核对首次 schedule、组织策略和无变化时的跳过记录。无需授予管理令牌。

[克隆验收和回滚指南](MIGRATION.md) · [只读脚本](accept.sh)
