import os, sys, tempfile, json
from pathlib import Path
from promote import b,sign,NAMES

def test(apk):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        root=d/'empty'
        root.mkdir()
        (root/'marker').write_text('nonempty payload')
        stage=d/'stage'
        stage.mkdir()
        for name in ('build','release'):
            b.run('openssl','ecparam','-name','prime256v1','-genkey','-noout','-out',d/name)
            b.run('openssl','pkey','-in',d/name,'-pubout','-out',d/(name+'.pem'))
        trust=d/'trust'
        trust.mkdir()
        (trust/'build.pem').write_bytes((d/'build.pem').read_bytes())
        for n in NAMES:
            n='pve-'+n
            b.run(apk,'mkpkg','--sign-key',d/'build','-I','name:'+n,'-I','version:1','-I','arch:noarch','-F',root,'-o',stage/(n+'-1.apk'))
        target=d/'repo'
        checksum=b.checksum(d/'release.pem')
        sign(apk,d/'release',checksum,stage,target,{},trust)
        for i,(fp,old) in enumerate([('wrong',{}),(checksum,{'pve-openlist':'2'})]):
            try:
                sign(apk,d/'release',fp,stage,d/str(i),old,trust)
            except ValueError as error:
                assert str(error) in ('Signer identity mismatch','downgrade: pve-openlist')
            else:
                raise ValueError('accepted invalid promotion')
        print('PASS re-sign, signed index, wrong identity and downgrade refusal')
if __name__=='__main__':
    test(Path(sys.argv[1]))
