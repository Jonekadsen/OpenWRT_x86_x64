import json,sys,os,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import build as b
from pack import NAMES
import cohort

def candidate(work):
    work=work.resolve()
    work.mkdir(parents=True,exist_ok=False)
    out=work/'reports'
    out.mkdir()
    stage=work/'feed'
    stage.mkdir()
    code=work/'recipe'
    code.mkdir()
    os.environ.update(PVE_STAGE=str(stage),PVE_CODE=str(here))
    script=(b.HERE/'sdk-build.sh').read_text()
    anchor="printf '%s\\n' '# CONFIG_ALL is not set'"
    b.fail_unless(script.count(anchor)==1,'SDK hook moved')
    script=script.replace('    cp "${files[0]}" "$output/"', '    case "$name" in luci-app-adguardhome|luci-i18n-adguardhome-zh-cn) continue;; esac\n    cp "${files[0]}" "$output/"')
    (code/'sdk-build.sh').write_text(script.replace(anchor,'. "$PVE_CODE/hook.sh"\n'+anchor))
    shutil.copy(b.HERE/'netdata-loop.patch',code)
    b.HERE=code
    lock=json.loads((here/'feed-lock.json').read_text())
    b.PLUGINS['openclash']['source']=lock['openclash']
    b.PLUGINS['openclash']['minimum']['luci-app-openclash']='0.48.026'
    url,digest=lock['adguardhome']
    b.download(url,work/'downloads/agh.tgz',digest)
    ib=work/'ib'
    name,digest=b.RELEASE['imagebuilder']
    b.unpack(b.download(b.TARGET_URL+'/'+name,work/name,digest),ib)
    b.run('make','-s','_check_keys',cwd=ib)
    apk=ib/'staging_dir/host/bin/apk'
    b.download(b.TARGET_URL+'/feeds.buildinfo',out/'feeds.buildinfo',b.RELEASE['release_metadata']['feeds.buildinfo'])
    lucky=b.PLUGINS['lucky']
    pub=work/'publisher'
    url,digest=lucky['key']
    b.download(url,pub/'lucky.pem',digest)
    for n,(rel,digest) in lucky['apks'].items():
        asset=b.download(lucky['release_url']+rel,work/'official'/Path(rel).name,digest)
        b.run(apk,'--keys-dir',pub,'verify',asset)
        if n=='lucky':
            dest=work/'lucky-proof'
            dest.mkdir()
            b.run(apk,'--keys-dir',pub,'extract','--destination',dest,asset)
            b.fail_unless(b.checksum(dest/'usr/bin/lucky')==lucky['binary_sha256'],'Lucky publisher mismatch')
    b.install_plugins(work,ib,apk,out,['openlist','lucky'])
    packages=sorted(stage.glob('*.apk'))
    keys=work/'sdk-keys'
    assert len(packages)==len(NAMES)
    actual={}
    for p in packages:
        meta,info=b.apk_metadata(apk,keys,p)
        assert meta['arch'] in ('noarch','x86_64','all')
        actual[meta['name']]=meta['version']
    assert set(actual)=={'pve-'+x for x in NAMES}
    cohort.make(b,apk,work,stage,actual)
    packages=sorted(stage.glob('*.apk'))
    b.run(apk,'--keys-dir',keys,'mkndx','--sign-key',ib/'keys/local-private-key.pem','-o',stage/'packages.adb',*packages)
    b.run(apk,'--keys-dir',keys,'verify',stage/'packages.adb',*packages)
    shutil.copy(keys/'migration-sdk.pem',stage/'test.pem')
    (out/'versions.json').write_text(json.dumps(actual,indent=2))
    (stage/'SHA256SUMS').write_text(''.join(f'{b.checksum(p)}  {p.name}\n' for p in sorted(stage.iterdir())))
    print(actual)
if __name__=='__main__':
    candidate(Path(sys.argv[1]))
