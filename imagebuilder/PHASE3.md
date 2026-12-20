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

BLOCKED 自动新建 PR 需要仓库允许 GitHub Actions 创建 PR。仅 propose 作业使用 contents 和 pull-requests 写入权限及 actions 读取权限，无自动合并或自动批准步骤。MANUAL 默认分支接纳工作流后核对首次 schedule、组织策略和无变化时的跳过记录。无需授予管理令牌。

[克隆验收和回滚指南](MIGRATION.md) · [只读脚本](accept.sh)
