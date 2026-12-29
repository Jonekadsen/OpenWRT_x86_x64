"""Read back GPT, SquashFS and APK metadata from the actual build."""
import json
import re
import struct
import subprocess
import zlib
from build import PLUGINS, HERE, RELEASE, apk_metadata, fail_unless, checksum


def layout(disk):
    size = disk.stat().st_size
    last = size // 512 - 1
    fail_unless(size <= 2**31 and size % 512 == 0, 'Disk exceeds 2 GiB or is unaligned')
    with disk.open('rb') as f:
        mbr = f.read(512)
        fail_unless(mbr[510:] == b'\x55\xaa' and mbr[450] == 238 and
                    struct.unpack_from('<II', mbr, 454) == (1, last), 'Invalid protective MBR')
        tables = []
        for own, backup in [(1, last), (last, 1)]:
            f.seek(own*512)
            header = bytearray(f.read(512))
            length, crc = struct.unpack_from('<II', header, 12)
            header[16:20] = bytes(4)
            fail_unless(header[:8] == b'EFI PART' and 92 <= length <= 512 and
                        zlib.crc32(header[:length]) == crc and
                        struct.unpack_from('<QQ', header, 24) == (own, backup), 'Invalid GPT header')
            offset, count, stride, expected = struct.unpack_from('<QIII', header, 72)
            fail_unless(2 <= count <= 4096 and stride == 128, 'Invalid GPT entries')
            f.seek(offset*512)
            entries = f.read(count*stride)
            fail_unless(zlib.crc32(entries) == expected, 'GPT array CRC')
            tables.append(entries)
        fail_unless(tables[0] == tables[1], 'GPT copies differ')
        start, end = struct.unpack_from('<QQ', entries, 160)
        fail_unless(1 < start < end < last, 'Invalid root extent')
        f.seek(start*512)
        sb = f.read(96)
        used, = struct.unpack_from('<Q', sb, 40)
        fail_unless(sb[:4] == b'hsqs' and 0 < used <= (end-start+1)*512, 'Invalid SquashFS')
        return dict(raw_bytes=size, squashfs_bytes=used, root_bytes=(end-start+1)*512,
                    backup_lba=last, pmbr_sectors=last, unused_on_2GiB=2**31-size)


def fat_budget(disk, sectors=65536):
    with disk.open('rb') as f:
        f.seek(512*512)
        volume=f.read(sectors*512)
    sector,cluster,reserved,copies,roots,total=struct.unpack_from('<HBHBHH',volume,11)
    total=total or struct.unpack_from('<I',volume,32)[0]
    fat,=struct.unpack_from('<H',volume,22)
    wide=not fat
    if wide:
        fat,=struct.unpack_from('<I',volume,36)
    fail_unless(sector==512 and (total==sectors or (sectors==1048576 and total==1048572 and wide)) and cluster>0 and copies==2 and fat>0,'EFI BPB')
    clusters=(total-reserved-copies*fat-(roots*32+511)//512)//cluster
    width=4 if wide else 2
    fail_unless((clusters>=65525 if wide else 4085<=clusters<65525) and (clusters+2)*width<=fat*sector,'FAT bounds')
    table=volume[reserved*sector:(reserved+fat)*sector]
    for i in range(1,copies):
        first=(reserved+i*fat)*sector
        fail_unless(volume[first:first+fat*sector]==table,'EFI FAT copies differ')
    free=struct.unpack_from(f'<{clusters}'+('I' if wide else 'H'),table,2*width).count(0)*cluster*sector
    if sectors==1048576:
        fail_unless(free>=480*1024*1024 and b'PVE43-TRANSFER-V1-FAT480' in volume,'Phase 4.3 EFI budget')
        return free
    fail_unless(free>=10*1024*1024 and b'PVE42-TRANSFER-V1-FAT10' in volume, 'EFI capacity or transfer protocol')
    return free


def metrics(ib, output, disk, raw, current):
    report = layout(disk)
    with disk.open('rb') as stream:
        stream.seek(1024)
        entries=stream.read(256)
        fail_unless(struct.unpack_from('<QQ',entries,32)==(512,1049087) and
                    struct.unpack_from('<QQ',entries,160)==(1049088,3146239),'Unexpected Phase 4.3 geometry')
    report['efi_bytes']=512<<20
    report["efi_free_bytes"]=fat_budget(disk,1048576)
    apk = ib/'staging_dir/host/bin/apk'
    records = {}
    for row in (output/'resolved-apks.txt').read_text().splitlines():
        path = ib.parent / row.split('  ', 1)[1]
        meta, info = apk_metadata(apk, ib/'keys', path)
        name = meta['name']
        if current.get(name) != meta['version']:
            continue
        fail_unless(meta['arch'] in ('noarch','all', RELEASE['architecture']), 'APK architecture '+name)
        if name.startswith('kmod-'):
            fail_unless('kernel='+RELEASE['kernel'] in info.split(), 'Kernel dependency '+name)
        match = re.search(r'^  installed-size: (\d+)', info, re.M)
        records[name] = dict(arch=meta['arch'], size=int(match[1]) if match else 0,
                             dependencies=info.partition('  depends:')[2].split('\n  provides:')[0].strip())
    (output/'apk-audit.json').write_text(json.dumps(records, indent=2, sort_keys=True))
    report.update(img_sha256=checksum(raw), compressed_bytes=raw.stat().st_size,
                  package_count=len(current), luci_apps=sum(k.removeprefix('upstream-').startswith('luci-app-') for k in current),
                  apk_bytes=sum(row['size'] for row in records.values()), uncovered=sorted(current.keys()-records.keys()))
    with disk.open('rb') as f:
        f.seek(1024+160)
        start, = struct.unpack('<Q', f.read(8))
    import native_ui
    native_ui.verify(ib.parent/"downloads/openclash-source.tar.gz", PLUGINS["openclash"], disk, start*512, output, report["img_sha256"])
    listing = subprocess.check_output(['unsquashfs', '-offset', str(start*512), '-ls', disk],text=True).splitlines()
    fail_unless(not any('advanced-reboot' in path.lower() or 'advanced_reboot' in path.lower()
                        for path in listing), 'Advanced Reboot files in SquashFS')
    modules = sorted(x for x in listing if re.search(r'\.ko(\.\w+)?$', x))
    (output/'kernel-modules.txt').write_text('\n'.join(modules)+'\n')
    retired = set((HERE/'pve/retired-modules').read_text().split())
    report['resident_forbidden_rom'] = sorted(retired & {x.split('/')[-1].split('.')[0].replace('-','_') for x in modules})
    report['modules'] = len(modules)
    import hashlib
    binary = subprocess.check_output(['unsquashfs','-offset',str(start*512),'-cat',disk,'usr/bin/lucky'])
    report['lucky_binary'] = hashlib.sha256(binary).hexdigest()
    fail_unless(report['lucky_binary'] == PLUGINS['lucky']['binary_sha256'], 'Lucky binary mismatch')
    fail_unless(current['lucky'] == PLUGINS['lucky']['minimum']['lucky'], 'Lucky registration mismatch')
    report['kmod_packages'] = sum(k.startswith('kmod-') for k in current)
    (output/'pve-static.json').write_text(json.dumps(report, indent=2))
    print('PVE static', report)
    fail_unless(not report['uncovered'], 'Missing package metadata')
    fail_unless(any(x.endswith('/igb.ko') for x in modules) and not report['resident_forbidden_rom'],
                'Unexpected ROM driver inventory')


def audit(output, current, baseline):
    import firmware_plugins as fw
    if fw.REQUIRED & current.keys():
        fail_unless(fw.REQUIRED <= current.keys() and not current.keys() & fw.REPLACE.keys(),'Incomplete upstream replacement')
        baseline={fw.REPLACE.get(n,n):v for n,v in baseline.items()}
    extra = sorted(current.keys() - baseline.keys())
    missing = sorted(baseline.keys() - current.keys())
    removed = set((HERE / 'pve/removed').read_text().split())
    changes = {k: [baseline[k], current[k]] for k in sorted(current.keys() & baseline.keys())
               if current[k] != baseline[k]}
    delta = dict(added=extra, missing=missing, returned=sorted(removed.intersection(current)),
                 changed=changes, count=len(current))
    (output/'pve-diff.json').write_text(json.dumps(delta, indent=2))
    print('PVE diff', delta)
    fail_unless(set(extra) <= fw.EXTRAS and not missing, 'Package set changed, review pve-diff.json before accepting')
    (output/'luci-apps.txt').write_text(''.join(k+' - '+v+'\n' for k,v in sorted(current.items()) if k.removeprefix('upstream-').startswith('luci-app-')))


def complete_gpt(disk):
    """Repair only a known ptgen layout with an empty tail. Keep disk length and all GUIDs."""
    size = disk.stat().st_size
    last = size // 512 - 1
    with disk.open('r+b') as f:
        mbr = bytearray(f.read(512))
        primary = bytearray(f.read(512))
        table = f.read(128*128)
        original_crc, = struct.unpack_from('<I', primary, 16)
        primary[16:20] = bytes(4)
        fail_unless(primary[:8] == b'EFI PART' and zlib.crc32(primary[:92]) == original_crc and
                    struct.unpack_from('<QIII', primary, 72) == (2, 128, 128, zlib.crc32(table)),
                    'Invalid source GPT')
        own, other, first, end = struct.unpack_from('<QQQQ', primary, 24)
        if other == last:
            f.seek(last*512)
            if f.read(8) == b'EFI PART':
                return layout(disk)
        fail_unless(own == 1 and first == 34 and end + 33 == other <= last and
                    last-other <= 63 and mbr[450] == 238 and
                    struct.unpack_from('<II', mbr, 454) == (1, other), 'Unknown source geometry')
        f.seek((end+1)*512)
        fail_unless(not any(f.read()), 'Refuse to overwrite nonempty GPT tail')
        struct.pack_into('<I', mbr, 458, last)
        f.seek(0)
        f.write(mbr)
        for index, alternate, offset in [(1,last,2),(last,1,last-32)]:
            h = primary.copy()
            struct.pack_into('<QQ', h, 24, index, alternate)
            struct.pack_into('<Q', h, 48, last-33)
            struct.pack_into('<Q', h, 72, offset)
            struct.pack_into('<I', h, 16, zlib.crc32(h[:92]))
            f.seek(index*512)
            f.write(h)
        f.seek((last-32)*512)
        f.write(table)
    return layout(disk)
