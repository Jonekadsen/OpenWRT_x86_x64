# ImmortalWrt x86/64 每周检查更新 <img src="https://img.shields.io/github/downloads/Jonekadsen/OpenWRT_x86_x64/total.svg?style=for-the-badge&color=32C955"/>
## 👉使用本固件前，请严格遵守国家互联网使用相关法律规定,不要违反国家法律规定！👈
## 本固件在任何组织和个人不得用于任何商业盈利用途。

### 固件下载与每周更新

[最新 Release](https://github.com/Jonekadsen/OpenWRT_x86_x64/releases/latest) · [唯一构建工作流](https://github.com/Jonekadsen/OpenWRT_x86_x64/actions/workflows/immortalwrt-imagebuilder.yml) · [迁移与回滚](imagebuilder/MIGRATION.md)

- SquashFS、UEFI、1024 MiB RootFS，新装 LAN 为 **10.10.10.2/24**，主机名 OpenWrt，主题 Argon。
- 每周一北京时间 04:17 检查官方 25.12 系列、软件源和插件。未发现适用更新时跳过构建。发现更新后合并候选输入，通过签名、清单、启动及原版升级测试后自动发布 IMG.GZ 和 QCOW2。跨大版本需要人工审查信任密钥。
- 手动选择 `weekly` 重走定时流程，`build` 只按仓库锁构建，`plugins` 和 `release` 只检查。只有 main 可发布。每次自动更新沿用最新 Release 标签源码中的锁和索引清单，不自动修改 main。Actions 完整产物保留 30 天。
- OpenClash 使用 Developer Alpha linux-amd64-v3，虚拟机须支持 x86-64-v3。包含在线升级中文包，移除蜂窝网络、WireGuard 和 UNet。升级前请替换 type: smart 策略组。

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
