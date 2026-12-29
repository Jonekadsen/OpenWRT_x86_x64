# 官方上游与本地安装验收

[版本观察](status.md) · [检测数据](upstream.json) · [升级预检](upgrade-preflight.json)

## 版本与安装分离

普通软件、驱动及内核模块由 ImmortalWrt 25.12.2 签名索引管理。基础组件 base-files、kernel、libc 的保护不变。下列渠道只产生候选。页面不会按上游版本直接下载并执行程序。

| 项目 | 版本依据 | 审核及安装边界 |
|---|---|---|
| OpenList | OpenListTeam/OpenList 核心及 Web、OpenListTeam/OpenList-OpenWRT 发布套件 | 分别检查，SDK 保留数据库保护、libgcc 和 TLS 安全默认值。套件内部依赖每个组件真实版本，三者无需同号。 |
| Lucky | 官方站目录，识别 Beta 和稳定版 | 以不降级为前提，较新版本优先，同一数字版本优先展示 Beta。Beta 未识别时参考稳定版。官方签名 lucky 保持原名，核对公钥、二进制和版本。SDK 只封装禁用直接换核心的管理界面和中文包。新 Beta 不继承旧版的发布许可。 |
| OpenClash | 官方 Dev 的 Makefile 和提交 | 独立 UI 不携带核心，不允许直接覆盖 APK 的更新脚本。旧版卸载存在删除配置和调整防火墙 include 的风险，原名转换限一次性隔离机。 |
| Mihomo | 官方 OpenClash core/dev/meta 的 Alpha linux-amd64-v3 | 验证提交祖先、Git Blob、归档和 ELF 摘要、ELF 架构及内嵌版本，解析实际 Mihomo 提交。只解压 UPX 副本。KVM 在临时目录运行 -v，安装插件不替换已有核心。运行前检查目标 CPU 的 v3 支持。 |
| AdGuard Home | 原生 adguardhome 走 ImmortalWrt；管理界面来自 MinimaxFlora | 仅适配安全的基础 JS、服务状态和中文，不移植核心下载、DNS 管理、第二套 init、递归卸载等功能。不包含原项目全部页面。 |
| Netdata | 仅 ImmortalWrt | 保留原生 1.38.1-r4 和 METASYNC 修复。独立任务不编译 Netdata。官方更高版本须复核源码并通过正常关机回归，之后才可替代。 |

## 检测与构建

Official upstream audit 每周六北京时间 04:21 在默认分支检测，手动 sdk 选项才会单独编译和运行 KVM。分支测试不触发正式发布。复用 weekly.py 与 discover.py，检测报告读本次核验的官方索引。history.json 是历史版本示例，不会收集现场信息。status.py 可在本地读取相同格式的版本 JSON，不应上传私人配置。

构建锁仅用于重现已审核的候选。SDK 使用 plugins-lock.json 及 upstreams/source-lock.json，不直接执行最新远端配方。适配补丁失效或组件版本变化时，需要复核应用版本下限、套件修订号和迁移白名单。独立构建输出包括官方签名 Lucky 和临时签名的兼容包。不要在生产机导入归档中的临时公钥。正式分发建议在离线可信机核对源码、构建记录与包元数据后单独签名，并通过独立渠道核对公钥指纹。私钥不进入 CI 或路由器。APK 信任不按项目隔离。

## LuCI 使用范围

系统 → 官方更新。读取本机 APK 登记和核心文件版本。渠道参考可能来自构建记录，点击检查上游后查看操作记录，网络失败时不将旧缓存当作新检查结果。原生组件沿用发行版管理器。菜单授权由独立 rpcd ACL 控制，不修改系统软件包管理器。写操作只有固定方法，不接受用户输入命令、URL 或文件名。

当前浏览器安装与回滚只开放固定的 AdGuard Home 界面包组合，需离线管理员事先审核并在设备本地配置仅 root 可读写的批准目录，且服务必须处于停止状态。旧包依靠原版签名 packages.adb 和 apk fetch 校验；独立包要求签名和逐文件摘要。互斥运行。出现 interrupted 标记须先离线核查数据库、world 和已安装文件，不可直接清除后重试。KVM 使用临时信任和合成配置，不能照搬到生产设备。其他组件只提供版本、更新来源和复核提示。

## 升级和恢复

- 独立名称使用 upstream-。world 只保留协调套件和单独插件名，确有需要的原生服务保持原名。包文件安装产生的校验约束通过离线按名称声明收敛；只有套件依赖得到确认才可去除多余组件声明。严禁照搬 guest.py 中的临时迁移命令。
- 对公用 ASU 先检查全部包是否可见。七个官方索引缺少独立包，且 Netdata 低于已验证版本。当前不应直接使用公共 ASU 或 owut 升级这套组合。compat.py 输出离线预检，不会向远程提交构建请求，也不改变现场升级行为。
- ImageBuilder 需使用经验证的本地 APK、可信公钥、同一发行版与内核 ABI，在独立构建中替换冲突的旧 UI 名称并保留原名修复版 Netdata。现有主线固件默认选择未切换。sysupgrade 备份包含文件不代表升级后自动恢复这些包。
- 生产前必须另行授权。先准备 PVE 可还原快照及离机配置、原 APK 和 world 备份。停止服务或用数据库一致性备份，保留同一代 SQLite、WAL、LevelDB、Lucky 数据和 OpenClash 目录。先克隆验证迁移、回退和网络状态，再决定是否操作生产。

## 真实测试记录

[Actions 52458189353](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52458189353) 在提交 c462b7b49680dd09b6ad7d472c9001ea718da522 运行。后续提交只整理记录及工作流，取消历史归档复验入口，KVM 只接收同次运行产物，并自动输出 ASU 预检。

- [12 个候选 APK](versions.json) 归档 SHA256 为 4ab370468834e6cdc8e747414091e642d7e23c1d997d470781e6661af3f89da0。另有 luci-app-upstream 1.0.0-r1 随 KVM 证据归档，后者的 SHA256 为 3bda3148bf73a1f02feb9820ed7ce0c63b0189b91ca78e794a5be4c7f49594b3。均为测试用途。
- [KVM 记录](guest.json) 使用公开 4.3 基线的临时副本。原有 Lucky 核心已经匹配，检查前后摘要不变。OpenList 保留合成 SQLite 数据库及测试用户和两条存储记录。旧 OpenClash 卸载可能改变 include，先确认无其他防火墙差异后恢复测试机基线，再检查摘要。保留原核心，独立执行 Alpha 探测。关机未见 METASYNC 段错误。
- [安装前](install.png) · [回滚入口](rollback.png) · [迁移后](updated.png) · [增强界面](luci.png)。浏览器实际点击安装、确认和回滚，旧包由官方签名索引校验。独立测试篡改套件后安装被拒绝。未覆盖所有操作中断，未使用生产数据。
- 备份检查涵盖 sysupgrade -l 和停止 OpenList、Lucky 后执行 sysupgrade -b，提取到独立目录后验证配置、合成 Lucky 文件及 SQLite 完整性。未将整套系统刷入另一镜像，未确认真实数据库跨版本迁移或恢复后自动重装。
