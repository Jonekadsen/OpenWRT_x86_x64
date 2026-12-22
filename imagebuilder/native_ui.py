"""Compare ROM assets with the pinned upstream build recipe."""
import hashlib
import json
import subprocess
import tarfile


def verify(source, lock, disk, offset, output, image):
    if hashlib.sha256(source.read_bytes()).hexdigest() != lock['source'][1]:
        raise ValueError('OpenClash source digest')
    version = lock['minimum']['luci-app-openclash'].encode()
    files = {}
    with tarfile.open(source) as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith(('.css','.js','.htm','.html')):
                continue
            path = member.name.partition('/luci-app-openclash/')[2]
            if path.startswith('root/www/'):
                name = path[5:]
            elif path.startswith('luasrc/view/openclash/'):
                name = 'usr/lib/lua/luci/'+path[7:]
            else:
                continue
            expected = archive.extractfile(member).read()
            if path.startswith('luasrc/') and path.endswith('.htm'):
                expected = expected.replace(b'@OPENCLASH_VERSION@', version)
            actual = subprocess.check_output(['unsquashfs','-processors','1','-offset',str(offset),'-cat',disk,name])
            if actual != expected:
                raise ValueError('Modified OpenClash UI: '+name)
            files[name] = hashlib.sha256(actual).hexdigest()
    if not all(any(n.endswith(suffix) for n in files) for suffix in ('/status.htm','/oc-client.css','.js')):
        raise ValueError('Incomplete OpenClash assets')
    (output/'openclash-ui.json').write_text(json.dumps(dict(native=True,image=image,files=files),indent=2))
