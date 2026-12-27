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
- 每周六北京时间 03:41 比较上游记录。GitHub 只按默认分支计划触发。无变化跳过构建。有变化停在复核，检查版本、SDK feed、具体源码提交和摘要，更新 feed-lock.json、plugins-lock.json 与套件修订号，重新验收。当前没有无人值守信任新源码、删除补丁或安装的路径。开发分支 push 和手动触发用于候选。测试密钥每次生成，只上传公钥。
- 正式发布需要另行审核合入 main。仓库设置独立的 apk-production 受保护环境，仅准 main、要求人工批准。可信离线环境生成独立 P-256 私钥，权限 0600，离线加密备份。将 PEM 通过 GitHub 环境 Secret APK_SIGNING_KEY 注入，仅签名步骤使用。用 openssl pkey -in private.pem -pubout 得到的公钥 PEM 文件 SHA256 保存为环境变量 APK_PUBLIC_SHA256，并在独立可信渠道留存指纹。不得沿用测试密钥、将私钥发到聊天或提交进仓库。密钥轮换先部署新公钥，交叉验证并保留旧公钥至回滚期结束。
- 手动触发 publish 只对 main 新构建生效。SDK、真实依赖、KVM、浏览器与退出检查通过后才进入独立签名任务。签名机不执行 APK 脚本。仅修正 host adbsign 加载 --keys-dir 的顺序，最终用未修改的官方 APK 工具验证。发布任务无私钥，通过快进推送独立 apk-site 分支保存当前和历史版本。拒绝并发覆盖。常规报告留 Actions，保留 30 天。生产前评估 GitHub Pages 站点容量与单文件限制，长期历史应配合对象存储，不能无限增长。
- 建议 Pages 从 apk-site 根目录部署，预期索引路径 /OpenWRT_x86_x64/25.12.2/x86_64/packages.adb。当前未启用，不能当成可用 URL。部署后先在克隆机检查公开 URL、HTTPS、响应内容、缓存更新、签名与离线回退。任何测试构建不能作为正式签名来源。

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
