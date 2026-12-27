"""Compare the HTTP mirror with the trusted local signed snapshot."""
import functools, http.server, subprocess, sys, tempfile, threading
from pathlib import Path

site=Path(sys.argv[1]).resolve()
prefix='25.12.2/x86_64'
root=site/prefix
if sys.argv[2]=='local':
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),
        functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(site)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}'
else:
    url=sys.argv[2].rstrip('/')
    if url.lower()!='https://jonekadsen.github.io/openwrt_x86_x64':
        raise ValueError(url)
with tempfile.TemporaryDirectory() as d:
    work=Path(d)
    for path in sorted(root.rglob('*')):
        if not path.is_file():
            continue
        dest=work/path.relative_to(root)
        dest.parent.mkdir(exist_ok=True)
        subprocess.run(['curl','-fsS','--max-time','120','--retry','3','-o',dest,
                        url+'/'+path.relative_to(site).as_posix()],check=True)
        subprocess.run(['cmp',path,dest],check=True)
    subprocess.run(['sha256sum','-c','SHA256SUMS'],cwd=work,check=True)
    if len(sys.argv)>3:
        db=work/'db'
        db.mkdir()
        repo=work/'repo'
        repo.write_text(f'{url}/{prefix}/packages.adb\n')
        apk=[sys.argv[3],'--root',db,'--arch','x86_64','--keys-dir',root/'keys','--repositories-file',repo]
        subprocess.run(apk+['add','--initdb','--usermode','--no-scripts'],check=True)
        subprocess.run(apk+['update'],check=True)
        listing=subprocess.check_output(apk+['list','--available'],text=True)
        for p in root.glob('*.apk'):
            if p.stem+' ' not in listing:
                raise ValueError(p)
print('PASS signed snapshot HTTP mirror')
