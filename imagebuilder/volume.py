"""Compare like-for-like byte counts against reviewed PVE output."""
from pathlib import Path
import json
import sys

from build import HERE, checksum, fail_unless

KEYS = ('compressed_bytes','raw_bytes','squashfs_bytes','root_bytes','apk_bytes','modules','luci_apps','package_count')


def compare_volume(current, packages, baseline):
    deltas = {k:current[k]-baseline[k] for k in KEYS}
    review = [k for k in KEYS if deltas[k] > baseline[k] * 0.10]
    old = baseline['sizes']
    growth = {k:v['size']-old.get(k,0) for k,v in packages.items() if v['size'] > old.get(k,0)}
    return dict(deltas=deltas,review=review,
                growth_bytes=dict(sorted(growth.items(),key=lambda item:-item[1])))


def main(out):
    def read(name):
        return json.loads((out/name).read_text())
    info = read('pve-static.json')
    manifest = read('build-info.json')
    packages = read('apk-audit.json')
    fail_unless(checksum(out/manifest['raw_image']) == info['img_sha256'], 'Unrelated static report')
    baseline = json.loads((HERE/'pve/volume.json').read_text())
    fail_unless(info['efi_bytes']==512<<20,'Boot volume')
    baseline['raw_bytes'] += 480<<20
    result = compare_volume(info,packages,baseline)
    result['planned_boot_growth_bytes'] = 480<<20
    result['baseline_sha256'] = baseline['img_sha256']
    result['current_sha256'] = info['img_sha256']
    (out/'volume-diff.json').write_text(json.dumps(result,indent=2))
    print('PVE 体积变化', result['deltas'])
    print('安装体积增长最多的软件包（字节）',list(result['growth_bytes'].items())[:12])
    fail_unless(not result['review'], 'Growth over 10%, review volume-diff.json: '+str(result['review']))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
