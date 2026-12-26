"""Real apk-tools solver, signed fixtures, disposable root, no host repositories."""
import os, tempfile, subprocess, sys, json
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from pathlib import Path

def test(tool, directory):
    os.chdir(directory)
    def run(*cmd,fail=False):
        p=subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if (p.returncode!=0)!=fail:
            raise RuntimeError((cmd,p.returncode,p.stdout))
        return p.stdout.strip()
    def path(s): return Path(s).resolve()
    for s in ('keys','official','custom','db','empty'):
        path(s).mkdir()
    run('openssl','ecparam','-name','prime256v1','-genkey','-noout','-out','key')
    run('openssl','ec','-in','key','-pubout','-out','keys/test.pem')
    def pkg(repo,name,version,deps='',provides=''):
        f=path(repo)/(name+'-'+version+'.apk')
        extra=['-I','provides:'+provides] if provides else []
        run(tool,'mkpkg','--sign-key','key','-I','name:'+name,'-I','version:'+version,
            '-I','arch:noarch','-I','depends:'+deps,*extra,'-F','empty','-o',f)
        return f
    def index(repo):
        run(tool,'--keys-dir',path('keys'),'mkndx','--sign-key','key','-o',path(repo)/'packages.adb',*sorted(path(repo).glob('*.apk')))
    def apk(*args,fail=False):
        return run(tool,'--root',path('db'),'--arch','x86_64','--keys-dir',path('keys'),
                   '--repositories-file',path('repos'),'--no-network',*(['--no-scripts'] if args[0] in ('add','del','upgrade') else []),*args,fail=fail)
    def sources(tag=''):
        path('repos').write_text(str(path('official/packages.adb'))+'\n'+tag+str(path('custom/packages.adb'))+'\n')
    result={'version':run(tool,'--version')}
    pkg('official','sample','26.298.29275')
    pkg('custom','sample','4.2.4')
    pkg('official','netdata','1.38.1-r3')
    pkg('official','dashboard','1','netdata')
    pkg('custom','pve-netdata','1.38.1-r4',provides='netdata=1.38.1-r4')
    index('official')
    index('custom')
    sources('@project ')
    apk('add','--usermode','--initdb','sample@project')
    result['tag']=apk('list','--installed','sample')
    pkg('custom','placeholder','1')
    path('custom/sample-4.2.4.apk').unlink()
    index('custom')
    result['tag_removed']=apk('upgrade','--simulate')
    result['tag_removed_list']=apk('list','--upgradable')
    apk('del','sample')
    sources()
    def group(v):
        pkg('custom','pve-sample',v,'!sample')
        pkg('custom','pve-ui',v,'pve-sample='+v)
        pkg('custom','pve-zh',v,'pve-ui='+v)
        index('custom')
    group('1')
    result['update']=apk('update')
    apk('add','pve-zh','pve-ui','pve-sample','dashboard','pve-netdata')
    result['conflict']=apk('add','sample','--simulate',fail=True)
    group('2')
    apk('update')
    result['available']=apk('list','--upgradable')
    apk('add','--upgrade','pve-zh','pve-ui','pve-sample')
    result['installed']=apk('list','--installed')
    for n in ['sample','ui','zh']:
        assert 'pve-'+n+'-2 ' in result['installed']
    path('repos').write_text(str(path('official/packages.adb'))+'\n')
    result['offline']=apk('upgrade','--simulate')
    assert 'Downgrading' not in result['offline'] and 'Purging' not in result['offline']
    sources()
    apk('add','pve-zh=1','pve-ui=1','pve-sample=1')
    for f in path('custom').glob('*-2.apk'): f.unlink()
    index('custom')
    apk('add','pve-zh','pve-ui','pve-sample')
    result['rollback']=apk('list','--installed')
    assert 'pve-sample-1 ' in result['rollback']
    local=pkg('custom','localtest','1')
    apk('add',local)
    world=path('db/etc/apk/world')
    assert 'localtest><' in world.read_text()
    index('custom')
    apk('add','localtest')
    result['world']=world.read_text().splitlines()
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(path('custom'))))
    worker=Thread(target=server.serve_forever,daemon=True)
    worker.start()
    try:
        db=path('http-test')
        db.mkdir()
        path('http-repo').write_text('http://127.0.0.1:%d/packages.adb\n'%server.server_port)
        def remote(*args):
            return run(tool,'--root',db,'--arch','x86_64','--keys-dir',path('keys'),
                       '--repositories-file',path('http-repo'),*args)
        remote('add','--usermode','--initdb','--no-scripts','pve-zh')
        result['http']=remote('update')
        group('2')
        remote('update')
        result['http_updates']=remote('list','--upgradable')
        assert 'pve-zh-2 ' in result['http_updates']
        remote('add','--no-scripts','--upgrade','pve-zh')
        assert 'pve-sample-2 ' in remote('list','--installed')
    finally:
        server.shutdown()
        server.server_close()
        worker.join()
    assert all(x.isalnum() or x.replace('-','').isalnum() for x in result['world'])
    bad=path('custom/packages.adb')
    buf=bytearray(bad.read_bytes())
    buf[-10]^=1
    bad.write_bytes(buf)
    run(tool,'--keys-dir',path('keys'),'verify',bad,fail=True)
    result['tamper']='rejected'
    return result

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps(test(str(Path(sys.argv[1]).resolve()),d),indent=2))
