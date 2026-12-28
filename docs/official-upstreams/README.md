# 独立追踪官方上游

[本次版本清单](status.md) · [机器可读结果](status.json) · [上游记录](upstream.json)

## 可复用的已有功能

固件发现沿用 weekly.py、discover.py、plugin_candidates.py 和发行版签名检查。从上次 Release 恢复构建输入只发生在 runner 临时检出目录。新任务只有 contents:read，不能写入仓库、发布固件或访问路由器。原固件工作流没有改动。

监测任务每周六北京时间 04:21 执行，需合入默认分支。手动运行 Official upstream audit 可选 sdk。检测结果放入 Actions Summary 和 detection 归档。应先看任务是否通过，再查看 status.json。历史版本见 imagebuilder/upstreams/history.json，仅包含曾经报告的版本号。未实时采集的运行版本显示为空。OpenList 和 Lucky 的套件版本只表示上游发布批次，不能用来比较中文包日期版本。Smart 与 Alpha 仅分别记录标识，不切换核心。

系统依赖、驱动、AdGuard Home 核心使用七个发行版签名索引。OpenList 核心和 Web、OpenWRT 配方必须协调审核。Lucky 以官方发布站稳定目录为准，不能拿 GitHub 历史 IPK 或较旧稳定版替代 3.10.0 Beta。优先使用发布者签名且无需改动的原包。使用独立名称和禁止直接更新核心时需要重新封装。OpenClash 单独比较稳定和开发版。MinimaxFlora 是跨项目适配，不按日期排序。Netdata 同时跟踪 upstream 和 ImmortalWrt 配方提交。上游修复不意味着发行版已包含修复。

## 构建和验证边界

新任务独立使用原 SDK、IB 中的宿主工具和 sdk-build.sh 临时副本，不运行 make image。SDK 输入使用审核过的源码锁，不自动把发现结果当作构建输入。更新前检查 source-lock.json、candidate.py 的版本下限、plugins-lock.json 和 cohort.py 的套件修订号。套件成员变动必须推进套件修订号。需要私有独立维护的构建输入应先在分支中测试，不直接更新主线固件锁。

保留官方 OpenList 源码和数据库保护、libgcc 及 TLS 默认修复。Netdata 继续应用 netdata-loop.patch。AdGuard Home 适配只选取基础 JS 与中文，复用小写 UCI 及官方服务，排除上游卸载钩子及核心下载机制。Lucky 先核验固定官方公钥、三个 APK 及二进制摘要。OpenClash 独立插件不包含核心，关闭直接替换插件的更新脚本并移除新包的危险卸载逻辑。补丁上下文失效时终止构建。

没有生成或发布第三方软件源。SDK 构建归档只是测试材料，保留 14 天。临时公钥只验证构建内一致性，不得导入生产设备。check.py 在空根中检查 13 个本地包及签名官方索引的依赖模拟，不执行安装钩子。旧版 [PR #9 合成环境证据](../apk-feed-52039224374/) 仅供回归参考，不能证明本批次运行兼容。

## 本地安装与版本约束

test-local.sh 只在空目录、无软件源、无网络的 APK 数据库操作。先按本地文件安装四个临时签名包，再按独立名称重新声明，最后由精确依赖三个组件的套件独立持有 world 项。升级到第二版后重复上述过程，拒绝高版本冲突包。此方法依赖每次更新同时提供完整组件和新套件。禁止把测试里的 del 命令直接套在生产上，缺少套件依赖会真的卸载组件。

生产部署仍需完成原名包迁移、旧卸载脚本防护、完整本地包验签、恢复演练和断电恢复。安装文件若来自不受信任的本地包，必须停下。优先采用官方已信任签名，需重建时由使用者在可信构建机审核并签名，不需要托管仓库。不要将同批下载的公钥直接视为可信。更新前模拟完整事务，比较 world 和依赖闭包，仅允许指定插件变动，保留 base-files、kernel、libc。失败时回退同代 APK、world 和数据，不覆盖其他服务。新旧包名迁移另行验收，不在本任务中执行。

## 统一入口设计，尚未实施

ImmortalWrt 的 luci-app-package-manager 调用 list-available 和 list-installed，未找到同时匹配上述渠道和补丁的现成 LuCI 页面。先使用 Actions 查看和检查更新。可选的本地页面只读取已验证的检测结果，并把本机 APK 版本与本地可信运行版本交叉核对。检查接口只接受项目枚举，安装接口只接受已完成验证的候选摘要，禁止自由命令、URL 和任意路径。安装前要求单独确认、互斥、可恢复的旧包、PVE 快照及服务一致性备份。缺一项时安装不可用。不在路由器保存 GitHub 写入凭据。不自动上传任何运行数据。需要适配各项目版本格式、LuCI ACL 和恢复流程，开发此页面前需另行确认。

## 本次验收

- 原 [52190713580](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52190713580) 对 OpenClash 核心调用二进制 compare 时返回 HTTP 422。现在从新提交向前沿真实父链查找，最多读取 500 条记录，不完整或分叉则中止。原 Git blob 和归档摘要检查保留。已直接复核 b39bb7f4 到 53a0e9a7 的祖先关系。
- [首次复验](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52263186249)暴露 weekly.py 自复制候选索引和空测试根未经初始化两个问题。分别跳过同一路径的复制、先创建空数据库再模拟；清单完整性仍强制验证。
- [完整 SDK 及发现](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52263675385) 对应 1bc108ba22eb5496ba104d534b4905cd0ecf5204。13 个 APK、7 份官方索引验签通过，105 个包的依赖模拟通过。四个合成包实际完成两版安装、约束收敛和冲突拒绝。[测试归档](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52263675385/artifacts/18037453643) 的 GitHub ZIP 摘要为 40789799ee19eec355c996e726362c6fb170fb90d5dc12e46bf8341c536b0a00。
- [统一检测及 26 项测试](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52263853446)对应 5ab025f，未重编 SDK。页面样例为本次本地抓取并验证的清单，非生产记录。任务没有启用安装、生产签名、Pages 或任何第三方索引发布功能。
- 尚未验收真实 13 包的完整安装事务、服务重启、数据恢复、原名到独立名的跨代回退或正式定时触发。原固件工作流需合入修复后才能使用新逻辑。不能直接将这些测试包用于路由器。
