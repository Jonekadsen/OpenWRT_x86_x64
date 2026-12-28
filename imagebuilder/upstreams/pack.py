"""Run from SDK fakeroot. Keep OpenWrt script and owner metadata in sync."""
import os, sys, re, subprocess, tempfile, shutil
from pathlib import Path

NAMES = 'openlist luci-app-openlist luci-i18n-openlist-zh-cn lucky luci-app-lucky luci-i18n-lucky-zh-cn luci-app-openclash netdata luci-app-adguardhome luci-i18n-adguardhome-zh-cn'.split()
def main(args):
    subprocess.run(args,check=True)
    def get(key):
        return next(v.split(':',1)[1] for v in args if v.startswith(key+':'))
    name=get('name')
    if name not in NAMES:
        return
    new='pve-'+name
    ver=get('version')
    out=Path(os.environ['PVE_STAGE'])
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/'fs'
        i=args.index('--files')+1
        shutil.copytree(args[i],root,symlinks=True)
        # SDK rstrip transforms the closed-source executable. Package only the
        # independently verified signed publisher payload, never the stripped ELF.
        if name=='lucky':
            binary=out.parent/'lucky-proof/usr/bin/lucky'
            shutil.copyfile(binary,root/'usr/bin/lucky')
        args[i]=str(root)
        for f in (root/'lib/apk/packages').glob(name+'.*'):
            if f.suffix=='.list':
                f.write_text(f.read_text().replace('/lib/apk/packages/'+name+'.','/lib/apk/packages/'+new+'.'))
            f.rename(f.with_name('pve-'+f.name))
        for i,v in enumerate(args):
            if v.startswith('name:'):
                args[i]='name:'+new
            elif v.startswith('depends:'):
                deps=v[8:].split()
                deps=['pve-'+x if x in NAMES else x for x in deps]
                if name!='netdata':
                    deps.append('!'+name)
                args[i]='depends:'+' '.join(deps)
            elif v.startswith('provides:'):
                args[i]='provides:'+new+'-any'
            elif args[i-1]=='--script':
                kind,file=v.split(':',1)
                dst=Path(tmp)/kind
                dst.write_text(Path(file).read_text().replace('export pkgname="'+name+'"','export pkgname="'+new+'"'))
                dst.chmod(0o755)
                args[i]=kind+':'+str(dst)
        if name=='netdata':
            args+=['--info','provides:netdata='+ver]
        args[args.index('--output')+1]=str(out/(new+'-'+ver+'.apk'))
        subprocess.run(args,check=True)
if __name__=='__main__':
    main(sys.argv[1:])
