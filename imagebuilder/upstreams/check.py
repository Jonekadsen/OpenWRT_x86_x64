from candidate import b, Path, sys, shutil, json
w=Path(sys.argv[1]).resolve()
apk=w/'ib/staging_dir/host/bin/apk'
keys=w/'trust'
keys.mkdir()
shutil.copy(w/'ib/keys/immortalwrt-25.12.pem',keys)
shutil.copy(w/'packages/test.pem',keys)
indexes=[]
for path in b.RELEASE['repositories']:
    idx=b.download(b.BASE+'/'+path+'/packages.adb',w/'official-index'/path/'packages.adb')
    b.run(apk,'--keys-dir',keys,'verify',idx)
    indexes.append(idx)
(w/'reports/indexes.json').write_text(json.dumps({str(i.relative_to(w)):b.checksum(i) for i in indexes}))
config=w/'repos'
config.write_text(''.join(str(i)+'\n' for i in indexes))
root=w/'sandbox'
root.mkdir()
packages=sorted((w/'packages').glob('*.apk'))
shutil.copy(w/'packages/lucky.pem',keys)
assert len(packages)==12
b.run(apk,'--keys-dir',keys,'verify',*packages)
def add(*args):
    b.run(apk,'--root',root,'--arch','x86_64','--keys-dir',keys,'--repositories-file',config,
          '--no-network','add','--usermode','--no-scripts',*args)
add('--initdb')
add('--simulate',*packages,'kernel='+b.RELEASE['kernel'])
