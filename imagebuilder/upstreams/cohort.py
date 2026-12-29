"""Versioned transaction packages, not version pins in /etc/apk/world."""
def groups(names):
    for key in ('openlist','lucky','adguardhome'):
        members=sorted(n for n in names if key in n)
        assert len(members)==(2 if key=='adguardhome' else 3)
        yield key,members

def make(b,apk,work,stage,actual,keyfile=None):
    for key,members in groups(list(actual)):
        name='upstream-set-'+key
        # This is a packaging revision of the suite, independent of component versions.
        version={'openlist':'4.2.10-r1','lucky':'3.10.0-r1','adguardhome':'1.1.3-r3'}[key]
        fs=work/('suite-'+key)
        doc=fs/'usr/share/upstream-feed'
        doc.mkdir(parents=True)
        deps=' '.join(n+'='+actual[n] for n in members)
        (doc/(key+'.txt')).write_text(deps+'\n')
        b.run(apk,'mkpkg','--sign-key',keyfile or work/'ib/keys/local-private-key.pem','-I','name:'+name,
              '-I','arch:noarch','-I','description:Validated '+key+' package set',
              '-I','version:'+version,'-I','depends:'+deps,'-F',fs,'-o',stage/(name+'-'+version+'.apk'))
        actual[name]=version
