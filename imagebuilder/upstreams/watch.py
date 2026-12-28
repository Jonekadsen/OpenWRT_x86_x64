"""Collect reviewable upstream records without changing the production world."""
import json, subprocess, re, sys
from pathlib import Path
def fetch(url):
    return subprocess.check_output(["curl","--proto","=https","--proto-redir","=https","--retry","4","--max-time","35","-fsSL",url],text=True)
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
    recipe=fetch('https://raw.githubusercontent.com/vernesong/OpenClash/'+sha+'/luci-app-openclash/Makefile')
    report['OpenClash-dev']={'commit':sha,'version':re.search('(?m)^PKG_VERSION:=(.+)$',recipe)[1]}
    lucky=fetch('https://release.66666.host/')
    stable=re.findall('href="[.]/v([0-9]+[.][0-9]+[.][0-9]+)/"',lucky)
    report['Lucky-site']=max(stable,key=lambda s:tuple(map(int,s.split('.'))))
    report['ImmortalWrt-packages']=api('repos/immortalwrt/packages/commits?sha=openwrt-25.12&path=admin/netdata&per_page=1')[0]['sha']
    core=api("repos/vernesong/OpenClash/commits/core")["sha"]
    url="https://raw.githubusercontent.com/vernesong/OpenClash/"+core+"/dev/core_version"
    alpha,smart=fetch(url).strip().splitlines()[:2]
    if not re.fullmatch("alpha-g[0-9a-f]+",alpha) or not re.fullmatch("alpha-smart-g[0-9a-f]+",smart):
        raise ValueError("Unexpected core metadata")
    report["cores"]={"url":url,"mihomo":alpha,"smart":smart}
    print(json.dumps(report,indent=2))
    out.write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    main(Path(sys.argv[1]))
