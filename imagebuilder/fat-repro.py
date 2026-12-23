"""Reproduce the observed FAT geometry on a disposable copy, not a host device."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import tarfile
import tempfile

source=Path(sys.argv[1])
assert source.is_file()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    fat=d/'efi.fat'
    archive=d/'synthetic.tgz'
    with gzip.open(source) as f:
        f.seek(512*512)
        fat.write_bytes(f.read(65536*512))
    with tarfile.open(archive,'w:gz',compresslevel=1) as t:
        item=tarfile.TarInfo('etc/openclash/fixture.bin')
        item.size=60452391
        t.addfile(item,io.BytesIO(random.Random(42).randbytes(item.size)))
    subprocess.run(['gzip','-t',archive],check=True)
    subprocess.run(['tar','tzf',archive],check=True,stdout=subprocess.DEVNULL)
    def mcopy(src,dst):
        return subprocess.run(['mcopy','-i',fat,src,dst],capture_output=True)
    def free():
        b=fat.read_bytes()
        sector,cluster,reserved,copies,roots,total=struct.unpack_from('<HBHBHH',b,11)
        total=total or struct.unpack_from('<I',b,32)[0]
        length=struct.unpack_from('<H',b,22)[0]
        count=(total-reserved-length*copies-(roots*32+511)//512)//cluster
        assert 4085<=count<65525
        return struct.unpack_from(f'<{count}H',b,reserved*sector+4).count(0)*cluster*sector
    available=free()
    assert available==24952832,available
    original=fat.read_bytes()
    failed=mcopy(archive,'::/sysupgrade.tgz')
    assert failed.returncode!=0,failed
    # mtools can roll back a partial file. Explicitly reproduce the Linux
    # ENOSPC end state on an independent copy, without claiming the write order.
    fat.write_bytes(original)
    truncated=d/'cut'
    truncated.write_bytes(archive.read_bytes()[:available])
    assert not mcopy(truncated,'::/sysupgrade.tgz').returncode
    assert free()==0
    marker=d/'zero'
    marker.touch()
    assert not mcopy(marker,'::/boot/pve.busy').returncode
    marker.write_text('PVE42:prepare\n')
    assert mcopy(marker,'::/boot/pve.busy.new').returncode!=0
    for command in (['gzip','-t'],['tar','tzf']):
        assert subprocess.run([*command,truncated],capture_output=True).returncode!=0
    print(json.dumps(dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        available_bytes=available,synthetic_archive_bytes=archive.stat().st_size,
        overflow=failed.stderr.decode().strip(),truncated_gzip_rejected=True,truncated_tar_rejected=True,
        forced_partial_state=True,empty_marker_possible=True,nonempty_marker_refused=True),indent=2))
