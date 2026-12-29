#!/usr/bin/env python3
import functools
import firmware_plugins as fw
from luci_dates import format_change
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

from build import HERE, PLUGINS, POLICY, RELEASE, checksum, compare, fail_unless, run


def manifest(path):
    packages = {}
    for line in path.read_text().splitlines():
        if line.strip():
            name, version = line.split(' - ', 1)
            fail_unless(name not in packages, f'{path}: duplicate package {name}')
            packages[name] = version
    return packages


def report(apk, output, current):
    previous = manifest(HERE / 'baseline-packages.txt')
    added = current.keys() - previous.keys()
    removed = previous.keys() - current.keys()
    replacements = {old: new for old, new in POLICY['replacements'].items()
                    if old in removed and new in current}
    replacements.update({k:v for k,v in fw.REPLACE.items() if k in removed and v in current})
    fail_unless(fw.REQUIRED <= current.keys() and not current.keys() & fw.REPLACE.keys(),'Incorrect firmware suite')
    # The ABI suffix was absent in older ImmortalWrt manifest entries.
    for old in sorted(removed):
        if not old.startswith('lib'):
            continue
        candidates = [new for new in added if new.startswith(old)
                      and new.removeprefix(old).lstrip('-').isdigit()]
        if len(candidates) == 1:
            replacements[old] = candidates[0]
    version_order = functools.partial(compare, apk)
    changed_format = {}
    upgraded, downgraded, equivalent = {}, {}, {}
    for name in sorted(current.keys() & previous.keys()):
        if current[name] != previous[name]:
            # Some IPK producers use -N for the package revision. APK represents
            # the same revision as -rN and rejects the bare IPK suffix.
            previous_apk_version = re.sub(r'-(\d+)$', r'-r\1', previous[name])
            order = version_order(current[name], previous_apk_version)
            if order == '>':
                upgraded[name] = [previous[name], current[name]]
            elif order == '<' and format_change(name, previous[name], current[name]):
                changed_format[name] = [previous[name], current[name]]
            elif order == '<':
                downgraded[name] = [previous[name], current[name]]
            elif order == '=':
                equivalent[name] = [previous[name], current[name]]
    missing = sorted(set(POLICY['required']) - current.keys())
    if current.get('netdata')!=RELEASE.get('netdata_native','1.38.1-r4'):
        missing.append('Netdata version mismatch')
    if current.get('kernel') != RELEASE['kernel']:
        missing.append(f'kernel={RELEASE["kernel"]}')
    for plugin in PLUGINS.values():
        for name, minimum in plugin['minimum'].items():
            name=fw.REPLACE.get(name,name)
            if name not in current or version_order(current[name], minimum) not in ('=', '>'):
                missing.append(f'{name}>={minimum}')
    for plugin in json.loads((output / 'plugins.json').read_text()):
        if current.get(plugin['name']) != plugin['version']:
            missing.append(f'{plugin["name"]}={plugin["version"]} (resolved plugin APK)')
    explicit = json.loads((output / 'package-selection.json').read_text())['explicit_removals']
    excluded = set(POLICY['excluded'])
    for name in current:
        if name.startswith('luci-i18n-') and any(part in name for part in
                ('wireguard','modem','quectel','wwan','-3g-','-mbim-','-qmi-','-ncm-','-unet-')):
            excluded.add(name)
    unexpected = sorted((set(explicit) | excluded) & current.keys())
    delta = {
        'baseline_count': len(previous), 'image_count': len(current),
        'added': {name: current[name] for name in sorted(added)},
        'removed': {name: previous[name] for name in sorted(removed)},
        'luci_format_changes': changed_format, 'upgraded': upgraded, 'downgraded': downgraded, 'equivalent_versions': equivalent,
        'replaced': replacements,
        'missing_required': missing, 'unexpected_explicit_removals': unexpected,
    }
    (output / 'migration-diff.json').write_text(json.dumps(delta, indent=2) + '\n')
    parts = ['# 软件包迁移差异', '', f'基线 {len(previous)} 个，镜像 {len(current)} 个。']
    for label, rows in [('关键功能缺失', missing), ('负向包仍由依赖安装', unexpected),
                        ('新增', delta['added'].items()), ('删除', delta['removed'].items()),
                        ('LuCI 版本命名变化（APK 排序降低，日期未回退）', changed_format.items()), ('升级', upgraded.items()), ('降级', downgraded.items()),
                        ('版本等价，修订写法不同', equivalent.items()),
                        ('替换（含按库 ABI 后缀匹配的候选）', replacements.items())]:
        rows = list(rows)
        parts.extend(['', f'## {label}（{len(rows)}）', ''])
        for row in rows:
            if isinstance(row, str):
                parts.append(f'- `{row}`')
            else:
                name, value = row
                pretty = ' → '.join(value) if isinstance(value, list) else value
                parts.append(f'- `{name}` {pretty}')
    (output / 'migration-diff.md').write_text('\n'.join(parts) + '\n')
    fail_unless(not missing, f'Firmware misses required packages or ABI: {missing}')
    fail_unless(not unexpected, f'Explicitly removed packages still present: {unexpected}')
    return delta


def main():
    ib, output, prefix = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    images = ib / 'bin/targets' / RELEASE['target']
    manifest_path, = images.glob('*.manifest')
    shutil.copyfile(manifest_path, output / manifest_path.name)
    apk = ib / 'staging_dir/host/bin/apk'
    current = manifest(manifest_path)
    fail_unless({"losetup", "f2fsck"} <= current.keys(), "Missing disk tools")
    delta = report(apk, output, current)
    from pve_metrics import audit, metrics
    audit(output, current, manifest(HERE / "pve/runtime.manifest"))
    raw = images / f'{prefix}-squashfs-combined-efi.img.gz'
    iso = images / f'{prefix}-image-efi.iso'
    run('gzip', '-t', raw)
    # The optional /boot overlay was absent in the old run. Check the actual
    # El Torito EFI image includes the separately staged vmlinuz.
    iso_listing = run('isoinfo', '-R', '-f', '-i', iso, capture=True)
    fail_unless('/boot/vmlinuz' in iso_listing.splitlines(), 'EFI ISO has no vmlinuz')
    fail_unless('/boot/grub/isoboot.img' in iso_listing.splitlines(), 'EFI ISO has no EFI boot image')
    (output / 'iso-contents.txt').write_text(iso_listing)
    sums = images / 'sha256sums'
    expected = {line.split(maxsplit=1)[1].lstrip('*'): line.split()[0]
                for line in sums.read_text().splitlines() if line.strip()}
    fail_unless(checksum(raw) == expected[raw.name], 'ImageBuilder raw image checksum mismatch')
    source_hash = checksum(raw)
    qcow = output / raw.name.replace('.img.gz', '.qcow2')
    disk = ib.parent / 'disk.raw'
    with disk.open('wb') as target:
        subprocess.run(['gzip', '-dc', raw], stdout=target, check=True)
    with disk.open('rb') as stream:
        stream.seek(512)
        header = stream.read(92)
        fail_unless(header[:8] == b'EFI PART', 'Raw image is missing its GPT header')
        entries, count, entry_size = struct.unpack_from('<QII', header, 72)
        fail_unless(count >= 2 and entry_size >= 48, 'GPT has no root partition')
        stream.seek(entries * 512 + entry_size + 32)
        first, last = struct.unpack('<QQ', stream.read(16))
        rootfs_bytes = (last - first + 1) * 512
    fail_unless(rootfs_bytes == RELEASE['rootfs_mib'] * 1024**2,
                f'Unexpected root partition size: {rootfs_bytes} bytes')
    from pve_metrics import complete_gpt
    complete_gpt(disk)
    run('sgdisk', '-v', disk)
    raw = output / raw.name
    with raw.open('wb') as target:
        subprocess.run(['gzip', '-n', '-6', '-c', disk], stdout=target, check=True)
    run('gzip', '-t', raw)
    run('qemu-img', 'convert', '-f', 'raw', '-O', 'qcow2', disk, qcow)
    metrics(ib, output, disk, raw, current)
    disk.unlink()
    run('qemu-img', 'check', '-f', 'qcow2', qcow)
    image_info = json.loads(run('qemu-img', 'info', '--output=json', qcow, capture=True))
    fail_unless(RELEASE['rootfs_mib'] * 1024**2 < image_info['virtual-size'] <= 2 * 1024**3,
                'Image does not fit the expected 2 GiB disk')
    for name in ('release-lock.json', 'plugins-lock.json', 'package-policy.json'):
        shutil.copyfile(HERE / name, output / name)
    info = {
        'release': RELEASE['version'], 'revision': RELEASE['revision'], 'target': RELEASE['target'],
        'profile': RELEASE['profile'], 'filesystem': RELEASE['filesystem'], 'boot': 'UEFI',
        'kernel_abi': RELEASE['kernel'], 'rootfs_mib': RELEASE['rootfs_mib'], 'rootfs_bytes': rootfs_bytes,
        'imagebuilder_sha256': source_hash, 'raw_image': raw.name, 'qemu_image': qcow.name, 'virtual_bytes': image_info['virtual-size'],
        'package_count': delta['image_count'], 'commit': run('git', 'rev-parse', 'HEAD', cwd=HERE, capture=True).strip(),
    }
    (output / 'build-info.json').write_text(json.dumps(info, indent=2) + '\n')


if __name__ == '__main__':
    main()
