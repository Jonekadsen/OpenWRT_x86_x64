## 官方上游观察
历史基线，未连接设备。所有项目均未获生产安装批准。

|组件|APK|运行记录|渠道|上游版本与日志|判断|路径|待验证|
|---|---|---|---|---|---|---|---|
|openlist|4.2.10-r1|4.2.10|OpenListTeam|[v4.2.10](https://github.com/OpenListTeam/OpenList/releases/tag/v4.2.10)|相同版本|SDK|核对 Web、数据库、TLS、libgcc|
|luci-app-openlist|4.2.4-r1|—|OpenList-OpenWRT 套件|[v4.2.10](https://github.com/OpenListTeam/OpenList-OpenWRT/releases/tag/v4.2.10)|随套件复核|SDK|核对 Web、数据库、TLS、libgcc|
|luci-i18n-openlist-zh-cn|0.261119.12481|—|OpenList-OpenWRT 套件|[v4.2.10](https://github.com/OpenListTeam/OpenList-OpenWRT/releases/tag/v4.2.10)|随套件复核|SDK|核对 Web、数据库、TLS、libgcc|
|lucky|3.10.0-r1|3.10.0|Lucky 首选|[v3.10.0beta](https://release.66666.host/v3.10.0beta/)|相同版本|官方签名 APK 优先|核对三包、二进制和发布者|
|luci-app-lucky|3.0.0-r31|—|Lucky 首选|[v3.10.0beta](https://release.66666.host/v3.10.0beta/)|相同版本|官方签名 APK 优先|核对三包、二进制和发布者|
|luci-i18n-lucky-zh-cn|0.261104.04254|—|Lucky 首选|[v3.10.0beta](https://release.66666.host/v3.10.0beta/)|相同版本|官方签名 APK 优先|核对三包、二进制和发布者|
|lucky|3.10.0-r1|3.10.0|Lucky 参考|[v3.8.1](https://release.66666.host/v3.8.1/)|禁止降级|官方签名 APK 优先|核对三包、二进制和发布者|
|luci-app-lucky|3.0.0-r31|—|Lucky 参考|[v3.8.1](https://release.66666.host/v3.8.1/)|禁止降级|官方签名 APK 优先|核对三包、二进制和发布者|
|luci-i18n-lucky-zh-cn|0.261104.04254|—|Lucky 参考|[v3.8.1](https://release.66666.host/v3.8.1/)|禁止降级|官方签名 APK 优先|核对三包、二进制和发布者|
|luci-app-openclash|0.48.026|—|Dev|[0.48.027](https://github.com/vernesong/OpenClash/commit/28c9c7e1ef8ffeeb35522a295ba36cd848e285da)|较新候选|SDK|验证升级脚本、卸载保护及依赖|
|mihomo|—|alpha-eaaec36|Alpha amd64-v3|[alpha-g13b484b](https://github.com/vernesong/OpenClash/commit/10649bf295013b4d219276962ebb8a900678de6d)|核对实际提交|官方核心|需验证 CPU 与运行环境|
|adguardhome|1.0.1-r1|—|ImmortalWrt 25.12.2|[1.0.3-r1](https://github.com/immortalwrt/packages/tree/openwrt-25.12/net/adguardhome)|较新候选|原生 APK|保留 procd 和 DNS|
|netdata|1.38.1-r4|—|ImmortalWrt 25.12.2|[1.38.1-r3](https://github.com/immortalwrt/packages/tree/openwrt-25.12/admin/netdata)|禁止降级|原生 APK|验证 METASYNC 补丁|
|luci-app-adguardhome|26.298.29275~c84adb9|—|MinimaxFlora|[v1.1.3](https://github.com/MinimaxFlora/luci-app-adguardhome/releases/tag/v1.1.3)|跨项目适配|SDK|排除核心下载、服务替换和 DNS 重定向|
|luci-i18n-adguardhome-zh-cn|—|—|MinimaxFlora|[v1.1.3](https://github.com/MinimaxFlora/luci-app-adguardhome/releases/tag/v1.1.3)|跨项目适配|SDK|排除核心下载、服务替换和 DNS 重定向|
