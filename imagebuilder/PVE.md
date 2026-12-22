# PVE 单盘运维与克隆机验收

**当前分支用于测试。只有正式 Release 列明支持首次迁移，且完整验收报告与下载摘要匹配时，才在生产环境使用下述流程。**

## 识别磁盘

PVE 的 EFI Disk 保存 OVMF 变量。它和 SATA0 内的 FAT 启动分区是两个独立对象，均须保留。虚拟机选 Q35、OVMF、CPU host、4 核、2048 MiB 内存。系统盘至少 2 GiB。为防止 PPPoE 重拨和地址冲突，先隔离克隆机，避免原机与克隆机共用物理直通设备。

新装用 QCOW2 导入空白虚拟机，扩至 2 GiB 或更大，无需迁移盘。升级只用对应 IMG.GZ。默认管理地址为 10.10.10.2/24，保留配置后以原地址为准。

## 首次迁移

现有 32 MiB 系统先关闭并完整备份 VM，单独保存系统盘、EFI 变量和迁移盘，实际验证可还原。按 [迁移指南](MIGRATION.md) 处理。首次转换会重写系统盘，保留归档只覆盖选中的数据，不能恢复所有 Overlay 内容。不要在原 F2FS 上移动起点或缩容。

## 克隆机只读检查

```sh
pve-disk plan
df -h /boot /overlay
cat /proc/mounts | awk '$2=="/overlay" || $2=="/boot" {print $1,$2,$3}'
for f in /boot/pve.busy* /boot/pve.restore* /etc/pve-transfer; do
    if [ -e "$f" ]; then echo "STOP $f"; fi
done
uci -q get openclash.config.enable
for s in openclash lucky openlist frps samba4 netdata; do
    /etc/init.d/$s enabled && echo "$s enabled" || echo "$s disabled"
done
```

2 GiB 系统盘预期 GPT 尾部 4194303，根分区 3143168 扇区，write=0，F2FS 可写且应用数据存在。pve.last 记录已完成阶段，不等于活动事务。核对原 LAN、PPPoE、前缀委派、所有启停设置、Lucky 规则和证书、OpenList 两个存储的读写、订阅及覆写、共享权限、转发及定时任务。SQLite 停服后做一致性检查，勿单独复制活动中的 data.db。不要把验收结果中的隐私内容发到公开仓库。

## 分离 VirtIO0

确认所有业务和配置恢复、无活动事务、无需从外部盘再次恢复、已保留独立离线备份。执行正常关机 `poweroff`，等待 PVE 状态变为 stopped。仅分离已核实为 PVE-XFER 的 VirtIO0，先保留为未使用磁盘。**不要删除 SATA0 或 EFI Disk。** 单盘冷启动并重复检查，再热重启。出现 STOP 时不要清理标记或格式化，先按 [恢复指南](RECOVERY.md) 回退。完成单盘升级复验且有完整回滚备份后，才可考虑回收未使用的迁移卷。

## 同布局更新

核对正式发布的 IMG.GZ SHA256 和构建来源，保存可恢复的整机备份。在 LuCI 的系统升级页上传、核对显示的 SHA256，勾选保留配置，不启用强制刷写。若校验失败或页面超时，先看控制台并确定事务状态，禁止重复提交。重启后重复上述检查。超过容量预算的配置应停止升级，先评估专用迁移盘方案。
