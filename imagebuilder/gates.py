"""Exercise the SDK fallback boundary using the build's real apk-tools."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from build import RELEASE, PLUGINS, add_apk, checksum, compare, fail_unless, run


def exercise(ib, output):
    apk = ib/'staging_dir/host/bin/apk'
    keys = ib/'keys'
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        lucky, = (ib/'packages').glob('lucky-[0-9]*.apk')
        meta = add_apk(apk,keys,lucky,'lucky',PLUGINS['lucky']['minimum']['lucky'],work,'candidate')
        results['签名和架构'] = meta['arch']
        try:
            add_apk(apk,keys,lucky,'lucky','9999.0.0',work,'negative-test')
        except ValueError as error:
            fail_unless('version below' in str(error),str(error))
            results['拒绝低版本'] = 'PASS'
        damaged = work/'damaged.apk'
        damaged.write_bytes(lucky.read_bytes()[:256])
        fail_unless(checksum(damaged) != checksum(lucky),'Fixture corruption failed')
        try:
            run(apk,'--keys-dir',keys,'verify',damaged)
        except subprocess.CalledProcessError:
            results['拒绝损坏包'] = 'PASS'
        for label, spec in [('依赖冲突','lucky=9999.0.0'), ('ABI 冲突','kernel=0.0.0-r1')]:
            command = [apk,'--root',work,'--keys-dir',keys,'--arch',RELEASE['architecture'],
                       '--repositories-file',ib/'repositories','--repository',ib/'packages/packages.adb',
                       'fetch','--simulate','--recursive','--url',spec]
            response = subprocess.run(command, capture_output=True,text=True)
            fail_unless('unable to select packages' in response.stderr and spec in response.stderr and not response.stdout.strip(), response.stderr)
            results[label] = 'PASS'
        version = meta['version']
        fail_unless(compare(apk,version,version) == '=', 'Invalid equality')
        results['同版本'] = 'PASS'
        fail_unless(len(results) == 6, 'Negative test unexpectedly succeeded')
    (output/'plugin-gates.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(results)


if __name__ == '__main__':
    exercise(Path(sys.argv[1]),Path(sys.argv[2]))
