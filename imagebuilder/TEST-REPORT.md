# Phase 4.3 · PVE 9.3.1 实机与自动化验收

用户在 PVE 9.3.1 实机确认双盘转单盘、512 MiB FAT、GPT/F2FS 自动扩容、配置恢复、单盘冷启动、热重启及 LuCI 保留配置升级通过。该结论限于 [51191773310](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/51191773310) 的 IMG.GZ，SHA256 为 `c97f431614b4bcf9f4e0bb5a106ccc69ecca43d2f3809624b91e19b7681bc918`。正式 main 构建独立验收，摘要见当次发布。

自动化使用合成数据。八次连续升级涵盖 3 次 Chromium LuCI（1 MiB、60,452,391 字节、256 MiB 输入）和 5 次 CLI。最大归档 268,671,330 字节。16 组容量、19 组安全、42 项启动服务、29 项原作者升级通过。TCG、KVM 各三次冷启动和三次连续热重启通过。2 GiB 新装 Overlay 可用 1,323,304 KiB，恢复后 1,322,740 KiB。75 个 ROM 界面文件与上游配方匹配。

旧系统 Netdata 1.38.1-r3 关闭事件循环后错误地再次调用 uv_loop_close。单独复现第一次返回 0，重复关闭退出 139。目标系统使用 SDK 修复包 1.38.1-r4。旧系统的 9 份日志仍有 METASYNC 段错误，目标系统未检出。历史失败包括 51075485166 的网页超时和过早重启触发的 pending Overlay 拒绝。修复后继续要求初始化完成、实际重启及数据校验，不删除中断保护。物理直通、ISP 及真实授权不属于 CI 证明范围。

---

# Phase 4.2 · 测试报告

[构建身份与校验值](BUILD-REPORT.md) · [Actions 51007880405](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/51007880405) · [原始结果索引](pve/phase42/)

## 迁移与备份

**PASS**　使用真实历史镜像，核对源 SHA256，在隔离 SATA 盘上运行一次性助手，挂载专用 ext4 盘，写入 60 MiB 不可压缩数据，校验恢复后的合成 Lucky 文件、OpenClash 文件、禁用状态、容量和事务状态。六个来源为 Phase3、Phase4、Phase4.1、Final、GPT Hotfix 和当时的上一正式版。另有原作者公开旧固件升级 29 项，走原系统小归档路径。后者不代表 24.10 支持大归档助手。[历史镜像摘要](pve/phase42/history.json) · [原作者升级](pve/phase42/reference-upgrade.json)

**PASS**　同一 KVM 磁盘执行八次普通 sysupgrade，配置保留开启。独立迁移盘备份后卸载、只读挂载回读，EFI 只传递校验票据。每轮恢复后核验 SHA256、LAN、主题、Cron、OpenClash 开关、Lucky 进程与合成记录、SQLite quick_check、integrity_check、外键、用户和存储数量、逐轮增加的设置项、F2FS、GPT 与事务状态。[逐轮结果](pve/phase42/rolling.json) · [逐轮归档 SHA256](pve/phase42/transfer-report.json)

| 随机输入 | 实际压缩归档字节数 |
|---|---:|
| 1 MiB | 1,119,601 |
| 8 MiB | 8,464,127 |
| 24 MiB | 25,252,375 |
| 32 MiB | 33,646,194 |
| 60,452,391 字节 | 60,560,760 |
| 60 MiB | 63,024,549 |
| 128 MiB | 134,371,776 |
| 256 MiB | 268,671,386 |

未接触用户备份。输入大小和归档大小不同。旧版本助手会在配置保留写盘前校验目标镜像 SHA256、目标协议及 sysupgrade -T，默认路径依赖正式下载校验。无法保证任意断电时点都自动恢复。

## 磁盘与异常

- **PASS**　真实 Phase3 SATA 2163232 → 4194303，重复升级回到 2163262 再恢复到 4194303。热重启、冷启动、冲突尾部拒写。2/4/8/16 GiB 新装、2→4→8 GiB、三档策略、重复升级及实际大文件读写。[SATA](pve/phase42/phase3-sata.json) · [容量记录](pve/phase42/disk-report.json)
- **PASS**　SATA、VirtIO Block、VirtIO SCSI、NVMe、重复 PARTUUID、空 busy、未知与 GPT/F2FS 阶段、恢复中断标记、准备及完成残留、满 EFI 已扩盘重启。24 MiB 外部盘无法存储 35,000,000 字节测试文件，助手返回失败，数据与主表区哈希保持不变。[故障与服务](pve/phase42/disk-safety.json)
- **PASS**　本地 18 项单测，含 CRC、主备不一致、FAT 双表冲突、gzip/tar 截断。旧 571→569 包 Final EFI 的 [mtools 复现](pve/phase42/fat-reproduction.json) 验证 24,952,832 字节余量。完整写入报 Disk full。另行构造截断状态，tar/gzip 均拒绝，空标记可创建、写入非空标记失败。未假定 mtools 与 Linux 具有同一失败后清理行为。
- **PASS**　使用交付 IMG.GZ 的单独 TCG 实验。迁移盘归档不匹配票据，收到 [SHA256 拒绝和 STOP](pve/phase42/sha-rejection.txt)，未进入 tar 配置恢复环节。
- **PARTIAL**　中断测试采用阶段标记与文件损坏注入，未逐扇区模拟写入途中掉电。未对全部容量、控制器和模式进行笛卡尔积覆盖。没有证明介质故障或突然断电后自动恢复。

## 服务、界面和未解决事项

- **PASS**　[42 项 QEMU 检查](pve/phase42/qemu-results.json) 和 [ROM 清单](pve/phase42/pve-static.json)。无退役模块或模块 Whiteout，归档日志未检出两类 kmodloader 报错。测试范围包括 LuCI、SSH、DNS、DHCP、QGA、虚拟 igb、VirtIO、IPv6 ULA、PPPoE 模块、TUN、NAT、TProxy 规则、FRPC/FRPS、本地代理及服务重启。
- **PASS**　[Chromium](pve/phase42/openclash-ui.json) 使用本轮镜像提取的状态卡片片段及公共和客户端 CSS。375/768 布局与原版一致，769/1024/1440 控件中心偏差 0.0078125 px。补丁仅追加到客户端 CSS，原版 HTML 或 CSS 摘要变化会阻止未经复核的构建。没有修改 Argon 和按钮事件。
- **PARTIAL**　Samba 仅检查进程。CoreMark 检查可执行文件，RAMFree 和 AutoReboot 检查菜单和 ACL。未测试真实共享权限、CoreMark 分数、定时重启触发、完整 LuCI 浏览器交互或真实 Smart 核心。Lucky 验证签名、版本、管理页、服务和合成文件，未证明真实反代、DDNS、端口转发规则能正确执行。OpenList 测试为合成数据库及 Web 启动，未连接真实网盘。
- **FAIL**　Netdata HTTP 能响应，但 9 份滚动串口日志均出现关机阶段 METASYNC 在 libuv 中段错误。先前候选已有该问题，根因和对历史指标的影响尚未确认。测试未把该进程异常当成 GPT 写入失败，不能据此判定系统完全稳定。
- **MANUAL**　PVE 9.3.1、i5-4590T host 指令集、I210 直通、运营商 PPPoE 和 IPv6 PD、真实订阅、授权、共享、域名与服务。LuCI 上传并保留配置没有完整实测。普通 CLI 路径已验证。周更检查新增上一正式版和滚动、UI 门禁。未从 main 执行定时发布或自动创建正式版本。

## 失败历史

50997104085 和 50998670915 暴露串口提示符、自动挂载和状态变量问题。51001073528 暴露 ubus 切换时控制台返回提示符问题。51004257080 的模式读回使用了未赋值变量。修复后整轮 51007880405 成功。最终结果仅采用最后运行的镜像及其追加反例。
