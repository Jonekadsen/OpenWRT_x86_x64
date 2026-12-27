"""Offline signer. Only accepts a verified candidate, never runs SDK or package hooks."""
import json, os, shutil, sys, tempfile
from pathlib import Path
from candidate import b, NAMES as components, here
NAMES = components + ["set-openlist","set-lucky","set-adguardhome"]

def sign(apk,key,expected,packages,target,old,trusted):
    target.mkdir()
    keys=target/'keys'
    keys.mkdir()
    pem=keys/'pve-feed.pem'
    b.run('openssl','pkey','-in',key,'-pubout','-out',pem)
    b.fail_unless(b.checksum(pem)==expected,'Signer identity mismatch')
    actual={}
    for src in sorted(packages.glob('*.apk')):
        b.fail_unless(not src.is_symlink(),'symlink')
        info,_=b.apk_metadata(apk,keys,src)
        n,v=info['name'],info['version']
        b.fail_unless(n not in actual and src.name==f'{n}-{v}.apk' and info['arch'] in ('x86_64','noarch'),'unexpected metadata')
        if n in old:
            b.fail_unless(b.compare(apk,v,old[n])!='<','downgrade: '+n)
        actual[n]=v
        dst=target/src.name
        shutil.copyfile(src,dst)
        b.run(os.environ['ADBSIGN'],'--keys-dir',trusted,'adbsign','--reset-signatures','--sign-key',key,dst)
        b.run(apk,'--keys-dir',keys,'verify',dst)
        before=b.run(apk,'adbdump',src,capture=True).split('# sig ')[0]
        after=b.run(apk,'adbdump',dst,capture=True).split('# sig ')[0]
        b.fail_unless(before==after,'package metadata changed')
    b.fail_unless(set(actual)=={'pve-'+n for n in NAMES},'Incomplete release')
    b.fail_unless(not old or any(old.get(n)!=v for n,v in actual.items()),'No new package versions')
    if old:
        b.fail_unless(set(old)==set(actual),'unexpected change in package set')
        for group in ('lucky','openlist','adguardhome'):
            suite='pve-set-'+group
            if any(group in n and actual[n]!=old[n] for n in actual):
                b.fail_unless(actual[suite]!=old[suite],'unchanged suite revision: '+group)
    idx=target/'packages.adb'
    b.run(apk,'--keys-dir',keys,'mkndx','--sign-key',key,'-o',idx,*sorted(target.glob('*.apk')))
    b.run(apk,'--keys-dir',keys,'verify',idx)
    (target/'versions.json').write_text(json.dumps(actual,indent=2))
    return actual

def main(stage, site):
    reports=stage/'reports'
    packages=stage/'feed'
    check=json.loads((reports/'guest.json').read_text())
    b.fail_unless(check['feed']==b.checksum(packages/'packages.adb') and check['checks'].get('shutdown')=='pass'
                  and check['checks'].get('LuCI')=='pass' and set(check['checks'].values())=={'pass'},'guest gate')
    b.fail_unless(json.loads((reports/'solver.json').read_text())['tamper']=='rejected','solver gate')
    key=os.environ.pop('SIGNING_KEY')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        name,digest=b.RELEASE['imagebuilder']
        b.unpack(b.download(b.TARGET_URL+'/'+name,tmp/name,digest),tmp/'ib')
        apk=tmp/'ib/staging_dir/host/bin/apk'
        b.run('sha256sum','-c','SHA256SUMS',cwd=packages)
        trusted=tmp/'test'
        trusted.mkdir()
        shutil.copyfile(packages/'test.pem',trusted/'test.pem')
        expected=sorted(packages.glob('*.apk'))
        b.run(apk,'--keys-dir',trusted,'verify',packages/'packages.adb',*expected)
        b.run(apk,'--keys-dir',trusted,'mkndx','-o',tmp/'unsigned.adb',*expected)
        def index_data(f):
            return b.run(apk,'adbdump',f,capture=True).split('# sig ')[0].strip()
        b.fail_unless(index_data(tmp/'unsigned.adb')==index_data(packages/'packages.adb'),'index and APK mismatch')
        private=tmp/'private.pem'
        private.write_text(key)
        private.chmod(0o600)
        current=site/'25.12.2/x86_64'
        current.parent.mkdir(parents=True,exist_ok=True)
        old={}
        if current.exists():
            b.fail_unless(b.checksum(current/'keys/pve-feed.pem')==os.environ['PUBLIC_SHA256'],'unexpected key rotation')
            old=json.loads((current/'versions.json').read_text())
            prev=json.loads((current/'build.json').read_text())['run']
            b.fail_unless(str(prev).isdigit(),'bad run ID')
            (site/'history').mkdir(exist_ok=True)
            current.rename(site/'history'/str(prev))
            history=site/"history"
            for entry in sorted(history.iterdir(),key=lambda p:int(p.name),reverse=True)[2:]:
                shutil.rmtree(entry)
        actual=sign(apk,private,os.environ['PUBLIC_SHA256'],packages,current,old,trusted)
        info={'run':os.environ['GITHUB_RUN_ID'],'commit':os.environ['GITHUB_SHA'],
              'release':b.RELEASE['version'],'kernel':b.RELEASE['kernel'],
              'changes':{n:[old.get(n),v] for n,v in actual.items() if v!=old.get(n)}}
        (current/'build.json').write_text(json.dumps(info,indent=2))
        for file in [here/'feed-lock.json',here.parent/'plugins-lock.json',reports/'guest.json',reports/'indexes.json']:
            shutil.copy(file,current)
        (current/'SHA256SUMS').write_text(''.join(f'{b.checksum(p)}  {p.relative_to(current)}\n'
                                                for p in sorted(current.rglob('*')) if p.is_file()))
if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
