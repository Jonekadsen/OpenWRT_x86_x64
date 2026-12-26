"""Install real packages in a disposable root. Never execute target hooks on the runner."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json, shutil, sys, subprocess
from candidate import b, NAMES

def verify(work):
    work=work.resolve()
    repo=work/'feed'
    out=work/'reports'
    root=work/'sandbox'
    root.mkdir()
    apk=work/'ib/staging_dir/host/bin/apk'
    keys=work/'verify-keys'
    keys.mkdir()
    shutil.copy(work/'ib/keys/immortalwrt-25.12.pem',keys)
    shutil.copy(repo/'test.pem',keys)
    for package in repo.glob('*.apk'):
        b.run(apk,'--keys-dir',keys,'verify',package)
    mirror=work/'mirror'
    indexes=[repo/'packages.adb']
    for path in b.RELEASE['repositories']:
        index=b.download(b.BASE+'/'+path+'/packages.adb',mirror/path/'packages.adb')
        b.run(apk,'--keys-dir',work/'ib/keys','verify',index)
        indexes.append(index)
    (out/'indexes.json').write_text(json.dumps({str(p.relative_to(work)):b.checksum(p) for p in indexes},indent=2))
    conf=work/'repositories'
    conf.write_text(''.join(str(p)+'\n' for p in indexes))
    def cmd(*args):
        return b.run(apk,'--no-network','--root',root,'--keys-dir',keys,'--arch','x86_64',
                     '--repositories-file',conf,*args,capture=True)
    names=['pve-set-openlist','pve-set-lucky','pve-set-adguardhome','pve-netdata','pve-luci-app-openclash']+['luci-app-netdata','kernel='+b.RELEASE['kernel']]
    # Resolve the complete PVE selection using ImageBuilder's own defaults,
    # before populating the smaller disposable installation root.
    profiles=b.download(b.TARGET_URL+'/profiles.json',out/'profiles.json',b.RELEASE['release_metadata']['profiles.json'])
    profile=json.loads(profiles.read_text())['profiles'][b.RELEASE['profile']]
    base=b.resolve_packages(work/'ib',out,profile,{})
    selected=(base-set(NAMES)-{'kernel'})|set(names)
    full=cmd('fetch','--recursive','--simulate','--url',*sorted(selected)).splitlines()
    feed_urls={Path(u).name for u in full if Path(u).parent==repo}
    assert feed_urls=={p.name for p in repo.glob('*.apk')},feed_urls
    (out/'imagebuilder-simulation.txt').write_text('\n'.join(sorted(Path(u).name for u in full))+'\n')
    print('ImageBuilder PVE simulation:',len(full),'packages,',len(feed_urls),'feed packages')
    urls=cmd('fetch','--recursive','--simulate','--url',*names).splitlines()
    def get(url):
        p=Path(url)
        if p.parent==repo: return
        rel=p.relative_to(mirror)
        assert str(rel.parent) in b.RELEASE['repositories'] and p.suffix=='.apk'
        b.download(b.BASE+'/'+rel.as_posix(),p)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(get,urls))
    print(cmd('add','--initdb','--usermode','--no-scripts',*names))
    print(cmd('update'))
    (out/'installed.txt').write_text(cmd('list','--installed'))
    (out/'world').write_text((root/'etc/apk/world').read_text())
    assert set(names[:-2]) <= set((out/'world').read_text().splitlines())
    assert not (root/'etc/openlist/data.db').exists()
    assert 'tls_insecure_skip_verify \'0\'' in (root/'etc/config/openlist').read_text()
    assert b.checksum(root/'usr/bin/lucky')==b.PLUGINS['lucky']['binary_sha256']
    assert not (root/'etc/init.d/AdGuardHome').exists()
    assert (root/'etc/init.d/adguardhome').exists()
    assert not (root/'usr/share/AdGuardHome/update_core.sh').exists()
    assert not (root/'etc/openclash/core/clash_meta').exists()
    for title in ('openlist','lucky','adguardhome'):
        assert list(root.glob('usr/lib/lua/luci/i18n/'+title+'.zh-cn.lmo')),title
    for title in ('openlist','adguardhome','openclash','lucky','netdata'):
        assert (root/'etc/init.d'/title).is_file(),title
    print(cmd('fix','--simulate'))
    conf.write_text(''.join(str(p)+'\n' for p in indexes[1:]))
    offline=cmd('upgrade','--simulate')
    (out/'offline.txt').write_text(offline)
    assert not any('pve-' in line and any(k in line for k in ('Downgrading','Purging','Replacing')) for line in offline.splitlines())
    print('PASS dependency resolution, offline solver and filesystem safety checks')
if __name__=='__main__':
    verify(Path(sys.argv[1]))
