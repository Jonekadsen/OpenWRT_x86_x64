import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

out = Path(os.environ['OUTPUT'])
out.mkdir(exist_ok=True)
start = Path(os.getenv('RUNNER_TEMP', '/tmp')) / 'firmware-start'
lines = []


def read(name):
    path = out / name
    return json.loads(path.read_text()) if path.exists() else {}


def audit(current):
    diff = read('migration-diff.json')
    aliases = dict(zip('libblobmsg-json20240329 libjson-script20240329 libruby3.3 libubox20240329 libubus20250102'.split(),
                       'libblobmsg-json20260213 libjson-script20260213 libruby3.4 libubox20260213 libubus20251202'.split()))
    excluded = set(read('package-policy.json').get('excluded', []))
    retired = set(Path(__file__).with_name('pve').joinpath('removed').read_text().split())
    rows = []
    for name, version in diff['removed'].items():
        target = None
        status, reason, impact, action = '待确认', '目标依赖解析未选入', '依赖该组件的自定义脚本可能失效', '在克隆机检查调用方'
        if name in retired:
            status, reason, impact, action = 'PVE 已移除', '原 ROM 与精简清单差异', '不再内置该组件', '见 PACKAGE-DIFF.md，新增依赖需复审'
        elif name in excluded or name == 'luci-i18n-modem-zh-cn':
            status, reason, impact, action = '用户排除', '移除蜂窝网络和 WireGuard 组件', '相关接口不可用', '升级前检查旧接口和路由'
        elif name == 'luci-app-argon-config' and current.get('luci-theme-argon') == '3.1.4-r20261113':
            target = 'luci-theme-argon'
            status, reason, impact, action = '合并', '签名 LuCI 索引 5d6fad33 的 provides 明确声明', '配置入口由主题提供', '核实旧主题参数'
        elif name == 'opkg':
            target = 'apk-openssl'
            status, reason, impact, action = '替代', '发行版切换 APK', 'IPK 安装脚本失效', '使用官方 APK'
        elif aliases.get(name) in current:
            target = aliases[name]
            status, reason, impact, action = 'ABI 变化', '同一库新版接口', '旧二进制可能失效', '重编译外部依赖'
        elif 'store' in name or name.startswith('app-meta'):
            status, reason, impact, action = '生态兼容性待确认', '旧应用商店未纳入', '无法沿用旧商店安装流程', '使用签名 APK'
        elif name.startswith('luci-i18n'):
            status, reason, impact, action = '翻译缺失', '未安装此语言包', '中文界面可能缺失', '核对对应应用'
        elif name.startswith(('lib', 'boost')):
            status, reason, impact, action = '旧依赖待核实', '已安装包无需该包名', '外部程序可能缺库', '核对 ELF 依赖'
        elif name.startswith(('kmod-', 'usb', 'pci')) or 'modem' in name:
            status, reason, impact, action = '硬件支持待核实', '目标未选择', '设备识别或诊断能力可能减少', '按实际设备核对驱动'
        elif any(key in name for key in ('mosdns','nikki','ssr','shadowsocks','proxy','trojan','hysteria','v2ray','tuic','dns2tcp','xray')):
            status, reason, impact, action = '功能缺口', '未纳入代理或 DNS 组件', '原有规则或协议可能不可用', '先确认用途并检查端口及防火墙冲突'
        rows.append([name, version, target, current.get(target), status, reason, impact, action])
    fields = ['旧包','旧版本','新包','新版本','状态','原因','影响','建议']
    focus = 'samba4-server netdata ddns-scripts luci-app-store luci-app-mosdns luci-app-nikki luci-app-ssr-plus luci-app-passwall luci-app-passwall2 luci-app-argon-config qemu-ga luci-app-diskman kmod-igb kmod-tun firewall4'.split()
    focus += sorted(k for k in current if k.startswith(('kmod-usb','kmod-nft','kmod-crypto','kmod-drm')))
    data = {'focus':{k:current.get(k) for k in focus}, 'removed': [dict(zip(fields, row)) for row in rows], 'changes': diff}
    md = ['# 软件包兼容性审计', '|'+ '|'.join(fields)+'|', '|'+ '---|'*8]
    md.extend('|'+'|'.join(x or '—' for x in row)+'|' for row in rows)
    for key in ['added','upgraded','downgraded','luci_format_changes','equivalent_versions']:
        md.extend(['', '## '+key, ''])
        md.extend(f'- {k} {v}' for k,v in diff[key].items())
    md.append('\nLucky 与 OpenList 中文翻译的 26.xxx 与 0.26xxx 使用不同版本格式，APK 排序降低，具体源码和日期见 TRANSLATIONS.md。')
    for name in focus:
        value = current.get(name, '未安装')
        if name == 'luci-app-argon-config' and current.get('luci-theme-argon') == '3.1.4-r20261113':
            value = '由 luci-theme-argon 提供'
        md.append(f'- {name} {value}')
    (out/'package-compatibility-audit.md').write_text('\n'.join(md))
    (out/'package-compatibility-audit.json').write_text(json.dumps(data, ensure_ascii=False, indent=2))


if sys.argv[1] == 'start':
    start.write_text(str(time.time()))
    cpu = next(line.split(':')[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name'))
    mem = subprocess.check_output(['free','-m'], text=True).splitlines()[1].split()
    lines = ['## 构建服务器', os.getenv('RUNNER_NAME',platform.node()), platform.freedesktop_os_release()['PRETTY_NAME'],
             platform.machine(), f'{cpu}，逻辑核心 {os.cpu_count()}',
             f'内存 MiB 总计 {mem[1]}，使用 {mem[2]}，空闲 {mem[3]}，实际可用 {mem[6]}']
else:
    lines = ['## 构建结果 '+os.getenv('RESULT',''), '运行 '+os.getenv('GITHUB_RUN_ID','本地'), os.getenv('GITHUB_SHA','')]
    if start.exists():
        lines.append(f'总耗时 {time.time()-float(start.read_text()):.0f} 秒')
    lines.extend(Path(os.getenv('RUNNER_TEMP','/tmp'),'phase-times').read_text().splitlines() if Path(os.getenv('RUNNER_TEMP','/tmp'),'phase-times').exists() else [])
    info = read('build-info.json')
    if info:
        packages = dict(line.split(' - ',1) for line in next(out.glob('*.manifest')).read_text().splitlines() if line)
        audit(packages)
        from build import checksum
        trace = {'firmware_commit':info['commit'], 'test_commit':os.getenv('GITHUB_SHA'),
                 'run':os.getenv('GITHUB_RUN_ID'), 'release':info['release'],
                 'images':{key:checksum(out/info[key]) for key in ['raw_image','qemu_image']}}
        static = read('pve-static.json')
        if static:
            lines.extend(['## PVE 原生精简验收',
                          f"SquashFS {static['squashfs_bytes']} 字节，APK 安装体积 {static['apk_bytes']} 字节",
                          f"模块 {static['modules']} 个，LuCI 应用 {static['luci_apps']} 个",
                          f"主表、备用 GPT 和 PMBR 校验通过，备用表位于 LBA {static['backup_lba']}"])
        lines.extend(f"{info[key]} SHA256 {value}" for key,value in trace['images'].items())
        (out/'provenance.json').write_text(json.dumps(trace,indent=2))
        lucky = [item for item in read('plugins.json') if 'lucky' in item['name'] and not item['name'].startswith('upstream-set-')]
        checks = read('qemu-results.json').get('checks',{})
        (out/'lucky-sdk.json').write_text(json.dumps({'trace':trace,'packages':lucky,
            'sdk':any(item['name']=='lucky' and item['provenance'].startswith('SDK ') for item in lucky),
            'checks':{k:v for k,v in checks.items() if 'Lucky' in k}},indent=2))
        lines.extend([info['release'], info['kernel_abi'], f"原始镜像 {info['virtual_bytes']} 字节，共 {len(packages)} 包"])
        lines.extend(f'{p.name} {p.stat().st_size} 字节' for p in out.iterdir() if p.suffix in ['.gz','.qcow2'])
        lines.extend(f'{name} {packages.get(name)}' for name in ['upstream-luci-app-openclash','lucky','upstream-openlist','frps'])
        lines.append('Mihomo '+read('core.json').get('version','未记录'))
        lines.extend(f'{k} {len(v)}' for k,v in read('migration-diff.json').items() if isinstance(v,(dict,list)))
    for report in ['qemu-results.json','reference-upgrade.json']:
        lines.extend(f'{k} {v}' for k,v in read(report).get('checks',{}).items())
disk = subprocess.check_output(['df','-h','.'], text=True).splitlines()[-1].split()
lines.append(f'磁盘总计 {disk[1]}，使用 {disk[2]}，剩余 {disk[3]}，使用率 {disk[4]}')
body = '\n\n'.join(lines)+'\n'
print(body)
for path in [out/'summary.md', Path(os.getenv('GITHUB_STEP_SUMMARY','/dev/null'))]:
    with path.open('a') as stream:
        stream.write(body)
