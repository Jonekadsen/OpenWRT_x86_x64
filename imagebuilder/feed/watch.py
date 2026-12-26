"""Collect reviewable upstream records without changing the production world."""
import json, subprocess, re, sys
from pathlib import Path
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor

repos=['OpenListTeam/OpenList-OpenWRT','OpenListTeam/OpenList','vernesong/OpenClash',
       'MinimaxFlora/luci-app-adguardhome','gdy666/luci-app-lucky','netdata/netdata','MetaCubeX/mihomo']
def api(endpoint):
    return json.loads(subprocess.check_output(['gh','api',endpoint]))
def project(repo):
    record=api('repos/'+repo+'/releases/latest')
    if record['draft'] or record['prerelease']:
        raise ValueError(repo)
    assets=[a['name'] for a in record['assets']]
    return {'stable':record['tag_name'],'url':record['html_url'],'apk_indexes':[a for a in assets if a.endswith('packages.adb')]}
def main(out):
    with ThreadPoolExecutor(4) as pool:
        report=dict(zip(repos,pool.map(project,repos)))
    sha=api('repos/vernesong/OpenClash/commits/dev')['sha']
    recipe=urlopen('https://raw.githubusercontent.com/vernesong/OpenClash/'+sha+'/luci-app-openclash/Makefile',timeout=30).read().decode()
    report['OpenClash-dev']={'commit':sha,'version':re.search('(?m)^PKG_VERSION:=(.+)$',recipe)[1]}
    lucky=urlopen('https://release.66666.host/',timeout=30).read().decode()
    stable=re.findall('href="[.]/v([0-9]+[.][0-9]+[.][0-9]+)/"',lucky)
    report['Lucky-site']=max(stable,key=lambda s:tuple(map(int,s.split('.'))))
    report['ImmortalWrt-packages']=api('repos/immortalwrt/packages/commits?sha=openwrt-25.12&path=admin/netdata&per_page=1')[0]['sha']
    print(json.dumps(report,indent=2))
    out.write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    main(Path(sys.argv[1]))
