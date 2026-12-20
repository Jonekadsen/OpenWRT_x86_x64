# PVE 原生精简固件

[镜像验收记录](BUILD-REPORT.md) · [172 项移除审计](PACKAGE-DIFF.md) · [克隆与回滚](MIGRATION.md) · [本地只读检查](accept.sh)

## 取舍与输入

目标为 PVE 9.3.1、Q35、OVMF、4 vCPU、2 GiB RAM、2 GiB 系统盘。新装管理地址为 10.10.10.2/24，主机名 OpenWrt，主题 Argon。LAN 使用 VirtIO，WAN 需要 igb。原 25.12.2 官方内核内建 VirtIO 块设备、PCI 与网络支持，模块包数量不能等同于驱动能力。

开发从已合并 #4 后的 main `e7200da` 开始。原始参考镜像与当时 main 的 Alpha 发布不同。只提取了包名和版本，不上传设备归档、用户配置或数据库。

| 文件 | 用途 |
|---|---|
| [world](pve/world) | 319 项显式需求，保留两个虚拟能力。校验包名后与默认包、必要组件、插件约束一起交给 APK |
| [removed](pve/removed) | 172 项实机删除记录。仅在目标默认选择中做减法，不能强制破坏依赖 |
| [runtime.manifest](pve/runtime.manifest) | 审核基线。对最终依赖闭包做集合差，不用固定数量替代包名校验 |
| [package-policy.json](package-policy.json) | 关键包、明确禁用项和替换关系 |
| [pve_metrics.py](pve_metrics.py) | 比对软件包、镜像布局、模块、APK 架构和 kernel 依赖 |

原先的 OWUT 请求留作历史参考。新增或缺少包时查看 pve-diff.json，按依赖来源人工审核，必要时同步修改策略和基线。不能以忽略依赖或卸载 ROM 软件包消除差异。USB ACM 是实机保留的通用设备类驱动，不恢复 ModemManager 和拨号协议。传统 DDNS 由 Lucky 接管，ZeroTier 的防火墙引用保持原样。

## 组件和运行版本

- 继续沿用 [OpenClash 官方 Developer 发布](https://github.com/vernesong/OpenClash/tree/b39bb7f427773b2058e2458b05d2903165150a09/dev/meta) 的 linux-amd64-v3，版本 alpha-gaf0c8cd，压缩包 SHA256 为 `433834b3856d02e683ffe123390150c27f42c8dbd0ec89a5c6cb93d5a827f495`。未把用户报告的 alpha-eaaec36 当作可验证下载。构建只安装一个核心，不附带 Smart 模型或训练数据。升级时不同旧核心与模型由既有脚本另存，管理员可以在 LuCI 后续切换。初装无订阅时不强制启用。
- 用户运行 Lucky 3.10.0，APK 登记 3.8.1-r1。[官方索引](https://release.66666.host/) 本次检查最高列到 v3.8.1，v3.10.0/apk/lucky-apk-public.pem 返回 404。保留签名验证过的 3.8.1-r1，拒绝修改版本号。SDK 备用路径只重新打包闭源程序。**3.10.0 写入的数据可能无法由 3.8.1 读取，禁止直接在唯一数据库上试运行。**
- OpenList 登记 4.2.10-r1，其管理界面单独版本为 4.2.4-r1。用户当前 SQLite 完整性通过不代表历史账号与存储恢复，合成数据库升级测试也不能证明真实历史数据完整。

## 启动与磁盘

[ubox 6f78fa49](https://github.com/openwrt/ubox/blob/6f78fa496bf36c55864a41e353df7d13f04b1077/kmodloader.c#L563-L602) 用 glob 枚举 *.ko，在 get_module_info 打开失败时报错并向上传递错误。仅验证 modules.d 引用无法排除扫描失败。字符设备 0:0 与早期扫描解释一致，未在实机跟踪具体失败的系统调用。构建检查 SquashFS 本身、启动日志和备份清单，不删除 Whiteout，不屏蔽日志。

| 根分区 | 2 GiB 盘约剩余空间 | 建议 |
|---|---:|---|
| 1024 MiB | 991.7 MiB | 保留默认，和现有分区一致，实机旧 Overlay 仍有约 535 MiB 可用 |
| 1536 MiB | 479.7 MiB | 若写入明显增长可在副本评估，尚未构建 |
| 2014 MiB | 1.7 MiB | 几乎耗尽布局余量，不推荐，尚未构建 |

后两行按相同启动区与对齐开销估算。当前 ptgen 的部分镜像末尾只有空白区。仅在主表 CRC、分区数组、保护 MBR 和空白区符合已知布局时补写备用 GPT，同时保留分区边界、GUID、总字节数与启动代码。两份表经 CRC 和互指检查。更大的虚拟盘仍需独立处理备用 GPT 位置。保留分区升级也可能沿用旧磁盘上的表。

[common.sh](https://github.com/immortalwrt/immortalwrt/blob/0c4cd0f9920a/package/base-files/files/lib/upgrade/common.sh#L168-L245) 对标准 GPT 的根 PARTUUID 要求特定后缀并从磁盘 GUID 反推。[platform.sh](https://github.com/immortalwrt/immortalwrt/blob/0c4cd0f9920a/target/linux/x86/base-files/lib/upgrade/platform.sh) 在预检与写入都依赖该识别。任意改写的 PARTUUID 仍有风险。实机预检失败时应停止，优先新建干净虚拟机并迁移经过审核的数据。通用修复方向为按 /rom 的 mountinfo 主次号经 sysfs 找父盘，再用 blkid 交叉验证根 PARTUUID 与唯一性，不在本候选中修改系统升级脚本。

## 自动维护

保留单一工作流和每周计划。仅 main 的有效更新经过完整签名、构建和虚拟机检查后可自动发布。日期标签持有实际锁。独立 propose 作业按内容生成分支，检查树及允许修改的路径后为已发布锁提 PR，供人工同步到 main。不依赖 GITHUB_TOKEN 创建的 PR 再触发测试。锁相同则不创建，已存在同内容 PR 时复用。此 PR 用来同步锁，不承担发布前审批。首次部署本分支需要人工决定何时合并和发布。
