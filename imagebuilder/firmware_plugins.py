"""Use the independently tested SDK recipes in every firmware build."""
from upstreams.pack import NAMES
from upstreams import cohort
import json, shutil, os

REPLACE = {n:'upstream-'+n for n in NAMES}
SETS = {'upstream-set-'+s for s in ('openlist','lucky','adguardhome')}
REQUIRED = set(REPLACE.values()) | SETS | {'luci-app-upstream'}
EXTRAS = SETS | {'f2fsck','losetup','luci-app-upstream',REPLACE['luci-i18n-adguardhome-zh-cn']}

def agh(b):
    if 'adguardhome' in b.PLUGINS:
        return b.PLUGINS['adguardhome']['source']
    return json.loads((b.HERE/'upstreams/source-lock.json').read_text())['adguardhome']

def prepare(b,work):
    code=b.HERE/'upstreams'
    stage=work/'isolated'
    stage.mkdir()
    os.environ.update(UPSTREAM_STAGE=str(stage),UPSTREAM_CODE=str(code),FIRMWARE_SUITE='1')
    url,digest=agh(b)
    b.download(url,work/'downloads/agh.tgz',digest)

def assemble(b,work,ib,apk,output,signed):
    stage=work/'isolated'
    keys=work/'sdk-keys'
    key=ib/'keys/local-private-key.pem'
    publisher=[p for p in signed if "lucky" in p["name"]]
    (output/'lucky-inputs.json').write_text(json.dumps(publisher,indent=2))
    actual={'lucky':next(p['version'] for p in signed if p['name']=='lucky')}
    for path in stage.glob('*.apk'):
        m,_=b.apk_metadata(apk,keys,path)
        actual[m['name']]=m['version']
    b.fail_unless(set(actual)==set(REPLACE.values())|{'lucky'},'SDK suite incomplete')
    version=b.PLUGINS.get('adguardhome',{}).get('version','1.1.3')
    for name in ('upstream-luci-app-adguardhome','upstream-luci-i18n-adguardhome-zh-cn'):
        b.fail_unless(actual[name]==version+'-r3', 'MinimaxFlora build mismatch')
    cohort.make(b,apk,work,stage,actual,key)
    ui=work/'upstream-ui'
    shutil.copytree(b.HERE/'upstreams/ui',ui)
    b.run(apk,'mkpkg','--sign-key',key,'-I','name:luci-app-upstream','-I','arch:noarch',
          '-I','version:1.0.0-r1','-I','depends:luci-base rpcd curl jsonfilter','-F',ui,
          '-o',stage/'luci-app-upstream-1.0.0-r1.apk')
    for p in signed:
        if p['name'] in REPLACE:
            for path in (ib/'packages').glob(p['name']+'-[0-9]*.apk'):
                path.unlink()
    signed[:]=[p for p in signed if p['name'] not in REPLACE]
    for path in sorted(stage.glob('*.apk')):
        m,_=b.apk_metadata(apk,keys,path)
        name=m['name']
        b.fail_unless(name in REQUIRED,'Unexpected SDK package '+name)
        signed.append(b.add_apk(apk,keys,path,name,None,ib/'packages',
            'Signed SDK / '+('MinimaxFlora '+agh(b)[0] if 'adguardhome' in name else 'firmware upstream suite')))
    b.fail_unless(REQUIRED <= {p['name'] for p in signed},'Missing firmware packages')
