"""Offline report. A version observation is never an install decision."""
import gzip, json, os, re, sys
from pathlib import Path

def compare(current, target):
    def number(v):
        match=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-r(\d+))?',v or '')
        return tuple(map(int,match.groups('0'))) if match else None
    a,b=number(current),number(target)
    if not a or not b:
        return '待核实'
    if '-r' not in target:
        a,b=a[:3],b[:3]
    return '较新候选' if b>a else '禁止降级' if b<a else '相同版本'

def render(folder, snapshot):
    source=json.loads((folder/'upstream.json').read_text())
    state=json.loads(snapshot.read_text())
    apk=state['apk']
    runtime=state['runtime']
    with gzip.open(folder/'feed-inventory.json.gz') as f:
        inv=json.load(f)
    lock=json.loads((folder/'release-lock.json').read_text())
    if lock['version']!='25.12.2':
        raise ValueError('new release requires separate review')
    official={}
    for digest in lock['repositories'].values():
        official.update(inv[digest])
    rows=[]
    def row(name,channel,version,link,route,gate,status=None):
        test=status or compare(apk.get(name),version)
        if name in ('lucky','openlist','netdata','adguardhome') and name in runtime and runtime[name].lstrip('v')!=apk.get(name,'').split('-')[0]:
            test='运行与登记不一致，暂停'
        rows.append(dict(name=name,apk=apk.get(name),runtime=runtime.get(name),channel=channel,
                         target=version,change=test,url=link,route=route,review=gate,
                         verified_installable=False))
    ol=source['OpenListTeam/OpenList-OpenWRT']
    core=source['OpenListTeam/OpenList']
    pair='核对 Web、数据库、TLS、libgcc' if ol['stable']==core['stable'] else '上游套件与核心不同步，暂停'
    row('openlist','OpenListTeam',core['stable'],core['url'],'SDK',pair)
    for n in ('luci-app-openlist','luci-i18n-openlist-zh-cn'):
        row(n,'OpenList-OpenWRT 套件',ol['stable'],ol['url'],'SDK',pair,'随套件复核')
    lucky=source['Lucky-site']
    for tag in dict.fromkeys([lucky['beta'],lucky['stable']]):
        if not tag:
            continue
        for n in ('lucky','luci-app-lucky','luci-i18n-lucky-zh-cn'):
            row(n,'Lucky '+('首选' if tag==lucky['selected'] else '参考'),tag,
                'https://release.66666.host/'+tag+'/','官方签名 APK 优先','核对三包、二进制和发布者',
                compare(apk.get('lucky'),re.match(r'v[0-9.]+',tag)[0]))
    dev=source['OpenClash-dev']
    row('luci-app-openclash','Dev',dev['version'],'https://github.com/vernesong/OpenClash/commit/'+dev['sha'],'SDK','验证升级脚本、卸载保护及依赖')
    alpha=source['alpha']
    row('mihomo','Alpha amd64-v3',alpha['version'],'https://github.com/vernesong/OpenClash/commit/'+alpha['commit'],
        '官方核心','需验证 CPU 与运行环境','相同' if alpha['version']==runtime.get('mihomo') else '核对实际提交')
    for n,path in [('adguardhome','net/adguardhome'),('netdata','admin/netdata')]:
        row(n,'ImmortalWrt 25.12.2',official[n],'https://github.com/immortalwrt/packages/tree/openwrt-25.12/'+path,
            '原生 APK','保留 procd 和 DNS' if n=='adguardhome' else '验证 METASYNC 补丁')
    for n in ('luci-app-adguardhome','luci-i18n-adguardhome-zh-cn'):
        agh=source['MinimaxFlora/luci-app-adguardhome']
        row(n,'MinimaxFlora',agh['stable'],agh['url'],'SDK','排除核心下载、服务替换和 DNS 重定向','跨项目适配')
    report=dict(baseline=state,rows=rows)
    (folder/'status.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    lines=['## 官方上游观察','历史基线，未连接设备。所有项目均未获生产安装批准。','',
           '|组件|APK|运行记录|渠道|上游版本与日志|判断|路径|待验证|','|---|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append('|'+ '|'.join(str(v or '—').replace('|','/').replace('\n',' ') for v in
                     [r['name'],r['apk'],r['runtime'],r['channel'],f"[{r['target']}]({r['url']})",r['change'],r['route'],r['review']])+'|')
    body='\n'.join(lines)+'\n'
    (folder/'status.md').write_text(body)
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
            f.write(body)
if __name__=='__main__':
    render(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).with_name('history.json'))
