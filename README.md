# x86-x64 每天自动更新插件和内核版本。<img src="https://img.shields.io/github/downloads/Jonekadsen/OpenWRT_x86_x64/total.svg?style=for-the-badge&color=32C955"/>
## 👉使用本固件前，请严格遵守国家互联网使用相关法律规定,不要违反国家法律规定！👈
## 本固件在任何组织和个人不得用于任何商业盈利用途。

### 默认编译  
- 官方 ImageBuilder 新装管理地址为 **10.10.10.2/24**，主机名 OpenWrt，主题 Argon。历史源码版使用 192.168.11.1。
- 固件下载地址：https://github.com/Jonekadsen/OpenWRT_x86_x64/releases
- 
### 固件特色
1. 集成 iStore 应用商店，可根据自己需求自由安装所需插件
2. 集成应用过滤插件，支持游戏、视频、聊天、下载等 APP 过滤
3. 集成在线用户插件，可查看所有在线用户 IP 地址与实时速率等
4. 集成部分常用有线、无线、3G / 4G / 5G 网卡驱动 可在issues提支持网卡，看本人能力了。。。
5. 支持后台升级固件，从2024.03.27之后就能通过后台升级
6. 特调优化irq中断分配网卡绑定cpu

### 固件截图
<img width="1107" alt="sssss" src="https://github.com/user-attachments/assets/d76cee28-2dce-4644-a3e7-9e68ec225187">

### 特别提示 [![](https://img.shields.io/badge/-个人免责声明-FFFFFF.svg)](#特别提示-)

- **因精力有限不提供任何技术支持和教程等相关问题解答，不保证完全无 BUG！**

- **本人不对任何人因使用本固件所遭受的任何理论或实际的损失承担责任！**

- **本固件禁止用于任何商业用途，请务必严格遵守国家互联网使用相关法律规定！**

## 鸣谢

特别感谢以下项目：

Openwrt 官方项目：

<https://github.com/openwrt/openwrt>

Lean 大的 Openwrt 项目：

<https://github.com/coolsnowwolf/lede>

immortalwrt 的 OpenWrt 项目：

<https://github.com/immortalwrt/immortalwrt>

P3TERX 大佬的 Actions-OpenWrt 项目：

<https://github.com/P3TERX/Actions-OpenWrt>

SuLingGG 大佬的 Actions 编译框架 项目：

https://github.com/SuLingGG/OpenWrt-Rpi

## 官方 ImmortalWrt 候选固件

参阅 [中文迁移与回滚说明](imagebuilder/MIGRATION.md)。ImageBuilder 手动入口支持 build、plugins 和 release。独立检查工作流需在默认分支登记后才能定时运行。自动候选目前覆盖同版签名索引和 Mihomo 稳定版。其他插件和跨发行版变更需维护者审查配方与信任密钥。缓存按两个锁文件的内容分区，仅保存工具归档与官方 APK 镜像，受仓库缓存配额和闲置淘汰限制。固件产物保留 30 天。

当前新装默认使用 OpenClash Developer 的 linux-amd64-v3 Alpha 核心，要求虚拟机支持 x86-64-v3。已加入在线升级中文包，移除蜂窝网络、WireGuard 和 UNet。仅打包 Developer Alpha，升级前请替换所有 type: smart 策略组。

第三阶段历史 Smart 和 Standard 镜像、校验值、升级及重启对照结果见[候选验收报告](imagebuilder/PHASE3.md)。
