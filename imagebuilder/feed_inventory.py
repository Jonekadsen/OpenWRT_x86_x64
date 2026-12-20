import gzip
import json
import re
import sys
from pathlib import Path

from build import RELEASE, HERE, checksum, compare, fail_unless, run


def inventory(ib, mirror, lock=RELEASE):
    packages = {}
    for path, digest in lock['repositories'].items():
        index = mirror / path / 'packages.adb'
        fail_unless(checksum(index) == digest, f'Unexpected index {path}')
        apk = ib / 'staging_dir/host/bin/apk'
        run(apk, '--keys-dir', ib/'keys', 'verify', index)
        dump = run(apk, '--keys-dir', ib/'keys', 'adbdump', index, capture=True)
        entries = re.findall(r'^  - name: (\S+)\n    version: (\S+)', dump, re.M)
        fail_unless(len(entries) == int(re.search(r'packages: # (\d+)', dump)[1]), path)
        packages[digest] = dict(entries)
    return packages


def changes(apk, path, old_digest, new_dump):
    with gzip.open(HERE/'feed-inventory.json.gz', 'rt') as stream:
        previous = json.load(stream)[old_digest]
    current = dict(re.findall(r'^  - name: (\S+)\n    version: (\S+)', new_dump, re.M))
    fail_unless(len(current) == int(re.search(r'packages: # (\d+)', new_dump)[1]), path)
    rows = {}
    for name in sorted(previous.keys() | current.keys()):
        old, new = previous.get(name), current.get(name)
        if old == new:
            continue
        if not old:
            kind = '新增'
        elif not new:
            kind = '移除'
        else:
            kind = {'>':'升级','<':'降级','=':'等价'}[compare(apk,new,old)]
        rows[name] = [kind, old, new]
    return rows


if __name__ == '__main__':
    packages = inventory(Path(sys.argv[1]), Path(sys.argv[2]))
    (HERE/'feed-inventory.json.gz').write_bytes(gzip.compress(json.dumps(packages,sort_keys=True).encode(),mtime=0))
