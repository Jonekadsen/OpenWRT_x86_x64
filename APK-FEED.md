# ImmortalWrt 25.12.2 · 第三方 APK 源

当前为隔离候选。请勿在生产路由器导入 Actions 测试公钥、测试仓库或执行 guest.py 中的指令。后者会在一次性 QCOW2 副本上创建合成数据、设置测试口令和替换软件包。没有生产连接、可恢复快照、旧包与独立服务备份时不做迁移。

## 为什么不用来源标签

使用官方 SDK apk-tools 3.0.5、两个真实签名的测试索引。sample@project 最初选 4.2.4。保留项目索引但撤下此包，未标记源的 26.298.29275 重新出现在 list --upgradable 和 upgrade --simulate 中。调换源顺序或把日期当作更高的版本不能隔离来源。独立包名配合冲突依赖能拒绝原包共存。Netdata 使用带版本的 provides 满足原 luci-app-netdata。无 replaces、无强制覆盖。不能保护授信密钥被滥用的情形，APK 密钥信任不按仓库隔离。

目标 world 只声明下列五个名称，不含等号或校验值。套件自身精确依赖同次验收的组件，下一版发布新套件即可更新，不用定期手改 world。每个组件的 APK 内容变化都必须推进其正常版本或打包修订号，包含语言包变更时应同步推进套件修订号。不能把同版本不同内容视为升级。

| 目标 world | 原组件 | 来源及维护边界 |
|---|---|---|
| pve-set-openlist | openlist、luci-app-openlist、luci-i18n-openlist-zh-cn | OpenListTeam/OpenList-OpenWRT v4.2.10，原官方提交 6b69a85，SDK 保留 libgcc 依赖、TLS 默认修复、不安装 data.db。无需仅为来源重装。 |
| pve-set-lucky | lucky、luci-app-lucky、luci-i18n-lucky-zh-cn | 官方站稳定 3.8.1，特批 3.10.0 Beta。核验官方三个 APK、发布者密钥及二进制，SDK 封装闭源程序，阻止 LuCI 的直接核心替换。闭源 Web 内部自更新仍需禁用并另核实。 |
| pve-set-adguardhome | luci-app-adguardhome、luci-i18n-adguardhome-zh-cn | MinimaxFlora v1.1.3 的精简 JS 状态和基础设置页及简中。不带 YAML 编辑器、日志页、内核下载、DNS 控制、第二套 init 和卸载钩子。保留小写 UCI/procd/jail、官方 adguardhome 核心。 |
| pve-luci-app-openclash | luci-app-openclash | 跟踪 dev 0.48.026，稳定版 0.48.002 不可降级。停用插件自更新脚本与新包危险卸载钩子。核心和模型单独保留，不从插件包安装 Alpha 或 Smart，不切换用户选项。 |
| pve-netdata | netdata | 官方 packages 源 r3 不含本项目 METASYNC 修复。复用 SDK r4 补丁。上游主线与 SDK 配方分开监测。配方版本或补丁不匹配必须人工复核，不能自动撤补丁。 |

base-files、kernel、libc 继续使用原固件约束。官方 adguardhome 也应显式保留。不要把临时本地安装文件当更新通道，本地路径安装会产生 ><Q1…，先核验来源，再从仓库按名称定向请求并复查 world。不能一键清空 world。不要全局升级。

## 上游调查

本轮核查上述五个项目的公开源码树、最新 Release 及 Lucky 官方站的 APK 目录。没有在前四个项目找到符合本项目要求的、可直接订阅的签名 packages.adb。Lucky 的 MANIFEST.json、SHA256SUMS 和单包公钥不构成仓库。OpenList 的 SNAPSHOT 归档既不提供目标发行版信任链，又包含 data.db。MinimaxFlora 原始 APK 安装会 enable、restart，卸载递归删除工作目录。OpenClash 稳定版不满足本机开发版下限。Netdata 在 ImmortalWrt 有正式仓库，当前不能取代修复版。发现证据和上游链接见 imagebuilder/feed/upstream.json。没有把未发现索引解释为项目永久不提供索引。

## 构建、信任和发布

- .github/workflows/apk-feed.yml 独立运行，使用官方 IB 提供的 apk 和 SDK，不执行 make image。测试虚拟机只使用摘要固定的公开 Phase 4.3 QCOW2。固件工作流及 Release 附件不变。

### 管理员一次性操作

在自己信任的 Linux、macOS 或 WSL 电脑上使用 Python 3、OpenSSL、GitHub CLI。先检查脚本，确认使用仓库所有者账号。不要在 Actions、路由器、公共终端或其他人的电脑上生成密钥。

```bash
gh auth login --hostname github.com --web
gh repo clone Jonekadsen/OpenWRT_x86_x64 apk-admin -- --branch feature/apk-feed --single-branch
cd apk-admin
git rev-parse HEAD
cat scripts/setup-apk-production.py
python3 scripts/setup-apk-production.py
```

已经检出审核过的 PR 代码时，只需执行最后一条。脚本会在尚未开启时启用 Pages 的 GitHub Actions 模式，创建缺失的 apk-production 环境，只允许 Branch main，不放行同名标签。已存在但规则不符时停止。脚本不更改分支保护、审核人、现有密钥或其他软件源。需要当前账号具备配置 Pages、部署环境、环境 Secret 和变量的权限。无需把账号凭证交给其他人。

- 设置入口为 [Pages](https://github.com/Jonekadsen/OpenWRT_x86_x64/settings/pages) 和 [Environments](https://github.com/Jonekadsen/OpenWRT_x86_x64/settings/environments)。若手动操作，选择 GitHub Actions，新建 apk-production，在 Deployment branches and tags 选择 Selected branches and tags，仅添加 Branch main。建议设置 Required reviewers。启用后每次签名需要审批。若 github-pages 环境另有限制，也需放行 main。
- 脚本在 ~/.immortalwrt-apk-production 中生成 P-256 私钥 private.pem（0600），通过标准输入交给 gh secret set，写入环境 Secret APK_SIGNING_KEY。公钥 pve-feed.pem 的 SHA256 存入同一环境变量 APK_PUBLIC_SHA256。请将整个目录立即备份至离线加密介质，单独保存公钥指纹。环境 Secret 无法读回。中断后保留目录，已写入 Secret 时禁止重复初始化。
- 先审核 PR，再决定合并。主分支相关路径变更会触发候选构建，手动运行 APK feed candidate 需选择 main 并勾选 publish 才会发布。主分支以外无法通过此流程发布。合并前请确认仓库的 Actions 设置允许 GitHub Actions 创建 PR，自动提案只使用 contents:write 和 pull-requests:write，不自动批准。
- 每周六北京时间 03:41 从默认分支检测上游。无变化跳过 SDK。变化时维护 automation/apk-upstream 分支及草稿 PR，仅记录发现结果。同一结果不重复提交。审核者核对上游签名、摘要、补丁、SDK 配方及版本，更新构建锁和套件修订号。使用 GITHUB_TOKEN 创建提案不会可靠触发下游构建，请对提案分支手动运行 publish 关闭的测试。不要单独合入未经复核的检测记录。
- SDK、依赖、KVM、浏览器、签名预演和本地 HTTP 刷新通过后，签名任务检查既有版本，版本集合未变时跳过发布。拒绝降级、未配套更新的套件和意外换钥。签名机不执行包脚本。主机 adbsign 仅修正加载 --keys-dir 的顺序，最后用未修改的官方工具验证。
- 发布任务不持有私钥，快进写入 apk-site，再将去除 Git 元数据的快照交给 Pages Actions 部署。站点保留当前和最近两期历史，超过 950 MB 停止。旧提交仍占 Git 历史空间，需监控配额。Actions 测试归档保留 30 天，签名快照和 Pages 归档保留 5 天。
- 预期地址为 https://jonekadsen.github.io/OpenWRT_x86_x64/25.12.2/x86_64/packages.adb 。verify-pages 比对远端每个文件与本次签名产物，并用隔离 APK 根验证 update 和包列表。首次通过前不应订阅。发布后校验失败不会自动撤销线上内容，应暂停推广。部署失败优先在归档有效期内重跑失败任务，重新构建相同版本会跳过发布。不得通过关闭签名验证排错。

## 生产迁移前置与回滚

1. 恢复可信 SSH，核对机器、磁盘、ROM/Overlay、APK 真实来源和现有服务。创建并验证 PVE 整机恢复点。分服务建立独立的带时间戳离机备份，保存旧 APK、原公钥、实际版本、world、配置、权限、运行状态和校验。网关、监听、DNS、nft 基线单独保存。
2. 先在克隆机导入指纹核对过的公钥和一条软件源，保留所有官方源。验证 apk update、apk policy、apk list --upgradable 与 LuCI 软件包管理页面一致。断源再测。先模拟按套件安装。独立命名首次切换涉及包所有权交接，不能直接删除旧包或盲删约束。测试 VM 的直接 world 编辑不可用于生产。
3. 先 AdGuard Home。保持运行/自启和小写 UCI 不变，备份实际 YAML、工作目录与规则，核对 DNS 及 ACL。旧核心及旧插件可恢复后才处理。若旧服务在 DNS 链路中，先安排维护窗口。失败仅恢复 A，成功建立新的快照。
4. 再 OpenList。当前已是官方源码，未获单独确认前维持现有安装。后续需要切换来源时先确保无活跃任务，停服完整保存数据目录、同代 WAL/SHM、UCI、JSON、日志和 Lucky 转发记录。副本做一致性备份、integrity_check、外键及用户/存储/设置表计数。恢复 5244、WebDAV、权限和网盘访问后再验重启。不改变 JWT、TLS 和 FTP 安全策略。
5. Lucky、OpenClash、Netdata 另行授权。OpenClash 旧包卸载脚本可能删除整个目录，必须离机保存核心、订阅、模型和覆写。仅有新包安全钩子不能保护旧包卸载。核查旧版本 LuCI 插件按名称查询包状态的兼容性。任何异常立即隔离新数据，恢复同代旧 APK、锁、数据和启停，复查全部相关服务。单项恢复失败再用快照。
6. 后续固件必须在 ImageBuilder 加入同一公钥、冻结索引、五项选择与完整缓存，调整旧 manifest、依赖和白名单，实测 sysupgrade 后重建 world。keep.d 只保留文件，不能保证 APK 恢复。owut/ASU 不一定可见私有命名包，应阻止缺包升级。未完成这些回归前不切换生产。

## 2026-12-27 全新构建与验收

[Actions 52039224374](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52039224374) · 构建提交 25e5af82dfefe29d55c254c45d993352439eb077 · [verified-feed 测试归档](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52039224374/artifacts/17948173490)（截至 2027-01-26 UTC，需登录 GitHub）。[持久化证据](docs/apk-feed-52039224374/)仅包含合成环境报告及截图。校验清单对应下载归档的 feed/ 目录，world 为隔离根目录示例，不能写回路由器。

| 核验项目 | 结果 |
|---|---|
| ZIP SHA256 | df7dbd10aaebe7b396b46bfc17fc7a628b07e42d1f80f0c25310b0185f02dce4 |
| 测试 packages.adb SHA256 | e2a7bc2ec601e2dab752c7cc5e3c9338814fe24ccc01ecfa83ea5693d9a77d75 |
| 公开 QCOW2 基线 | 5e7b71659cad8acd7f0f0028a4465b594528c08d16c182bf1addf30b0789016e |
| SDK、安装、签名 | PASS。10 个组件与 3 个套件，下载后独立核验归档、15 项 SHA256、全部 APK 和索引签名。测试签名只证明归档内部一致性。 |
| HTTP 刷新、同名冲突、断源、回滚 | PASS（夹具）。两个临时密钥环境，目标 APK 3.0.5。隔离 HTTP 服务实测更新与组件联动，模拟断源及旧版恢复，拒绝损坏索引和错误签名身份。实际生产历史包回滚未验证。 |
| [原生 LuCI 更新列表](docs/apk-feed-52039224374/upgrade-visible.png)及[安装结果](docs/apk-feed-52039224374/upgrade-completed.png) | PASS。Chromium 在 KVM 内使用七份官方签名索引的本地副本，点击确认只升级 pve-set-openlist 4.2.10-r0 → r1。r0 是受控套件，核心和 Web 未跨版本。 |
| [AdGuard Home](docs/apk-feed-52039224374/luci.png) | PASS（基础页）。未启动 DNS 服务，验证了未运行状态。原 VM 核心 1.0.1，隔离根和 IB 解析选中 1.0.3，未在生产升级。中文包落盘已查，浏览器以英文验收，未逐条验证翻译。 |
| 服务、配置和 SQLite | PASS（合成数据）。OpenList 保留原库摘要，启动后完整性及指定用户和两项存储通过，5244 响应。Lucky、Netdata、dnsmasq 进程及本地解析通过。旧 OpenClash 卸载会重建防火墙 include 顺序，VM 仅在其余项完全一致时恢复基线，再验证配置及核心摘要。覆盖关机无 METASYNC 段错误。 |
| ImageBuilder 与备份 | PARTIAL。573 个包为依赖模拟结果，含全部 13 个包。sysupgrade -l 已检查四项修改过的 UCI 及 SQLite 路径。未刷机、未迁移真实数据库、未执行 owut/ASU、没有修改原生产固件选择。 |
| 发布 | PARTIAL。临时独立签名与二次验证通过。正式 sign、publish 明确跳过。未建立持久密钥、线上订阅地址、真实版本历史，未在默认分支验证定时器。 |

修复记录包括 SDK 包扫描标记、独立校验清单、Lucky rstrip 改变二进制摘要、Lucky 启动异步注册防火墙规则、受限网络中 LuCI 无法使用官方远程源，以及备份路径应为绝对路径。完整重跑没有使用 REPLAY，也没有关闭校验。Lucky 中文包为 SDK 构建的 0.261212.78587，不能直接套用以前官方预编译包 0.261104.04254 的版本约束。

## PR #9 发布流程复验

- [首次预演](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52072847353)失败于 APK 3.0.5 不支持对 update 使用 --initdb。改由 add 初始化空数据库，再 update。[归档复测](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52072920636)通过。
- [完整 SDK 重建](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52073152947)使用 0d9baae7c929d46e78ba3036e657cdd1a9da575f，无 REPLAY。隔离安装、KVM、LuCI、临时密钥复签、错误身份与降级拒绝、HTTP 文件逐项比对及 APK 刷新均通过，返回 13 个包。[verified-feed 测试 ZIP](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/runs/52073152947/artifacts/17961774536) 的 GitHub 归档摘要为 1529f83a54380886224c8c28e7ddff6a1346bda15179fbc1d43f6e91f59d77da。
- 初始化脚本以模拟 GitHub 接口和临时密钥验证权限、指纹、拒绝覆盖。提案脚本以本地 Git 远端和模拟 PR 接口验证首次创建、重复跳过和后续提交。正式 sign、publish、deploy、verify-pages 以及定时 propose 均跳过。未验证线上密钥、Pages、定时触发或真实自动 PR 权限。
