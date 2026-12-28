## 官方上游观察
历史基线，未连接设备。所有项目均未获生产安装批准。

|组件|APK|运行记录|渠道|上游版本与日志|判断|路径|待验证|
|---|---|---|---|---|---|---|---|
|openlist|4.2.10-r1|4.2.10|OpenListTeam|[v4.2.10](https://github.com/OpenListTeam/OpenList/releases/tag/v4.2.10)|相同版本|SDK|核对 Web、数据库、TLS、libgcc|
|luci-app-openlist|4.2.4-r1|—|OpenList-OpenWRT 套件|[v4.2.10](https://github.com/OpenListTeam/OpenList-OpenWRT/releases/tag/v4.2.10)|随套件复核|SDK|核对 Web、数据库、TLS、libgcc|
|luci-i18n-openlist-zh-cn|0.261119.12481|—|OpenList-OpenWRT 套件|[v4.2.10](https://github.com/OpenListTeam/OpenList-OpenWRT/releases/tag/v4.2.10)|随套件复核|SDK|核对 Web、数据库、TLS、libgcc|
|lucky|3.10.0-r1|3.10.0|Lucky 稳定套件|[3.8.1](https://release.66666.host/)|禁止降级|官方签名三包优先|保留已审 Beta，核对二进制与发布者|
|luci-app-lucky|3.0.0-r31|—|Lucky 稳定套件|[3.8.1](https://release.66666.host/)|禁止降级|官方签名三包优先|保留已审 Beta，核对二进制与发布者|
|luci-i18n-lucky-zh-cn|0.261104.04254|—|Lucky 稳定套件|[3.8.1](https://release.66666.host/)|禁止降级|官方签名三包优先|保留已审 Beta，核对二进制与发布者|
|luci-app-openclash|0.48.026|—|stable|[v0.48.002](https://github.com/vernesong/OpenClash/releases/tag/v0.48.002)|禁止降级|SDK|验证升级脚本、卸载保护及依赖|
|luci-app-openclash|0.48.026|—|dev|[0.48.027](https://github.com/vernesong/OpenClash/commit/8a15c63cb58075eaba5b304c73b0e6309f25ca09)|较新候选|SDK|验证升级脚本、卸载保护及依赖|
|mihomo|—|alpha-eaaec36|MetaCubeX stable|[v1.19.36](https://github.com/MetaCubeX/mihomo/releases/tag/v1.19.36)|仅参考|官方核心|不跨渠道|
|mihomo|—|alpha-eaaec36|OpenClash Developer|[alpha-g1014944](https://raw.githubusercontent.com/vernesong/OpenClash/53a0e9a7df31e3f197fe991b8506f4bc384745b1/dev/core_version)|标识不同，核对提交|官方核心|核验架构和摘要，不切换核心|
|smart|—|—|OpenClash Developer|[alpha-smart-g71d0268](https://raw.githubusercontent.com/vernesong/OpenClash/53a0e9a7df31e3f197fe991b8506f4bc384745b1/dev/core_version)|未采集|官方核心|核验架构和摘要，不切换核心|
|adguardhome|1.0.1-r1|—|ImmortalWrt 25.12.2|[1.0.3-r1](https://github.com/immortalwrt/packages/tree/openwrt-25.12/net/adguardhome)|较新候选|官方 APK|保留 procd 和 DNS|
|netdata|1.38.1-r4|—|ImmortalWrt 25.12.2|[1.38.1-r3](https://github.com/immortalwrt/packages/tree/openwrt-25.12/admin/netdata)|禁止降级|SDK|验证 METASYNC 补丁|
|luci-app-adguardhome|26.298.29275~c84adb9|—|MinimaxFlora|[v1.1.3](https://github.com/MinimaxFlora/luci-app-adguardhome/releases/tag/v1.1.3)|跨项目适配|SDK|排除核心下载、服务替换和 DNS 重定向|
|luci-i18n-adguardhome-zh-cn|—|—|MinimaxFlora|[v1.1.3](https://github.com/MinimaxFlora/luci-app-adguardhome/releases/tag/v1.1.3)|跨项目适配|SDK|排除核心下载、服务替换和 DNS 重定向|
|netdata|1.38.1-r4|—|Netdata 上游|[v2.13.1](https://github.com/netdata/netdata/releases/tag/v2.13.1)|较新候选|SDK|上游版本不代表发行版配方可用|
