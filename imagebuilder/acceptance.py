"""Bind release evidence to the current build, including browser and transfer logs."""
import json
import re
import sys
from pathlib import Path
from build import fail_unless, checksum

out=Path(sys.argv[1])
def read(name):
    return json.loads((out/(name+'.json')).read_text())

static=read('pve-static')
disk=read('disk-report')
roll=read('rolling')
history=read('history')
info=read('build-info')
sha=checksum(out/info['raw_image'])
fail_unless(sha==roll['target']==history['target']==static['img_sha256']==disk['img_sha256'],'Image mismatch')
fail_unless(checksum(out/'pve-backup')==history['helper'],'Migration helper mismatch')
lines=['# 单盘升级验收', '', '构建 `'+info['commit']+'`，运行 '+str(read('provenance')['run']),
       '','IMG.GZ `'+sha+'`','',f"启动分区可用 {static['efi_free_bytes']} 字节。",
       '', '| 合成输入 | 入口 | 实际归档字节 | 归档 SHA256 |','|---|---|---:|---|']
browser=0
for i,key in enumerate(('1','8','24','32','58','60','128','256')):
    checks=roll['cases'][key]
    web=checks.get('LuCI SHA256 and keep')=='pass'
    browser+=web
    log=(out/f'rolling-{i}.log').read_text(errors='replace')
    matches=set(re.findall(r'Verified backup bytes=(\d+) expanded=(\d+) SHA256=([a-f0-9]{64})',log))
    fail_unless(len(matches)==1 and checks['upgrade']=='pass' and set(checks.values())=={'pass'},key)
    size,expanded,h=matches.pop()
    expected=60452391 if key=='58' else int(key)<<20
    fail_unless(expected<=int(size)<expected+(8<<20) and int(expanded)<=512<<20,'Archive size '+key)
    lines.append(f'| {expected} B | {"LuCI" if web else "CLI"} | {size} | `{h}` |')
fail_unless(browser>=2 and roll['cases']['0']['SQLite']=='pass','Browser or database coverage')
errors=[p.name for p in out.glob('*.log') if re.search(r'METASYNC.*segfault',p.read_text(errors='replace'))]
legacy = [n for n in errors if n=='sata-phase3.log' or (n.startswith('history-') and n.endswith('-old.log'))]
current = sorted(set(errors)-set(legacy))
lines+=['','## 容量记录','']+[f"- {m['size_GiB']} GiB {m['stage']}，Overlay 可用 {m['free_KiB']} KiB。" for m in disk['measurements']]
lines+=['','## 限制','', '升级前旧镜像的 METASYNC 段错误日志 '+(', '.join(legacy) or '未检出'), '', '目标镜像 METASYNC 段错误日志 '+(', '.join(current) or '未检出'),
        '','仅使用合成数据。真实 I210、ISP、授权数据与突然断电恢复须另行验证。']
(out/'TEST-REPORT.md').write_text('\n'.join(lines)+'\n')
fail_unless(not current, 'Netdata shutdown regression: '+str(current))
