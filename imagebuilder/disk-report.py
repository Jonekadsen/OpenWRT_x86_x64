"""Verify the downloaded workflow evidence against both disks before reporting it."""
import json
import re
import sys
from pathlib import Path
from build import checksum, fail_unless
from firmware_plugins import EXTRAS, REQUIRED, REPLACE

def report(folder):
    def read(name):
        return json.loads((folder/(name+'.json')).read_text())

    info = read('build-info')
    raw = checksum(folder/info['raw_image'])
    qcow = checksum(folder/info['qemu_image'])
    matrix = read('disk-matrix')
    safety = read('disk-safety')
    upgrade = read('reference-upgrade')
    static = read('pve-static')
    cases = matrix['cases']
    fail_unless(raw == matrix['sha256'] == static['img_sha256'] == upgrade['target_sha256']
                and qcow == matrix['qcow2'] == safety['qcow2_sha256'], 'Unrelated test image')
    required = {'duplicate','sata','nvme','interrupted','rollback','guard','pending','snapshot','mark'}
    if 'scsi' in safety['checks']:
        required.update(['shortage','services','scsi','empty','gpt','fs','restore','prepare','verified','full'])
    fail_unless(required == safety['checks'].keys(), 'Safety coverage')
    groups = {**cases, **safety['checks'], 'upgrade':upgrade['checks'], 'boot':read('qemu-results')['checks']}
    fail_unless(all(set(results.values()) == {'pass'} for results in groups.values()), 'Test failures')
    fail_unless(len(cases)==16 and all('policy' in cases[f'policy-{i}'] for i in range(4)), 'Policy coverage')
    fail_unless(safety['accelerator']=='kvm' and upgrade['accelerator']=='kvm', 'Missing acceleration')
    if (folder/'phase3-sata.json').exists():
        sata = read('phase3-sata')
        fail_unless(sata['target']==raw and sata['accelerator']=='kvm' and sata['controller']=='sata'
                    and sata['source']=='7f44d0bf798e17ae8f6d3053576877eb21dbf33e7572cb75ee5475ab0d03882b',
                    'Unexpected Phase3 source or target')
        for stage,peer in [('phase3',3146302),('migrated',4194303),('repeat',3146302),('final',4194303)]:
            checks=sata['cases'][stage]
            needed={f'offline GPT peer {peer}', 'cold ready'}
            if stage=='phase3':
                needed.update(['archive','conflicting GPT tail refused without writes'])
            if stage in ('phase3','repeat'):
                needed.update(['image','backup','upgrade'])
            else:
                needed.update(prefix+kind for prefix in ('cold ','warm ') for kind in ('capacity','data','modules'))
            fail_unless(needed <= checks.keys() and set(checks.values())=={'pass'},'SATA '+stage)
            groups['sata-'+stage]=checks
    audit = read('apk-audit')
    fail_unless(REQUIRED <= audit.keys() and not audit.keys() & REPLACE.keys(),
                'Missing or conflicting upstream suite')
    sizes = {p:audit[p]['size'] for p in sorted(EXTRAS)}
    fail_unless(set(read('pve-diff')['added']) == sizes.keys() and not read('pve-diff')['missing']
                and not read('pve-diff')['returned'],
                'Unexpected package changes')

    rows = []
    for size in (2,4,8,16):
        for stage in ['initial','dynamic','restored']:
            if stage=='dynamic' and size not in (4,8) or stage=='restored' and size==16:
                continue
            tag = ('grow' if stage=='dynamic' else f'fresh{size}')+f'-{size}-{stage}'
            checks = cases[tag]
            needed = {'initial':'large write','dynamic':'large read','restored':'warm records'}[stage]
            fail_unless(needed in checks and 'capacity' in checks, tag)
            if stage=='restored':
                pre = cases[f'fresh{size}-{size}-upgrade']
                fail_unless({'backup','check image','sysupgrade exit'} <= pre.keys(), 'Upgrade evidence')
            text = (folder/f'disk-{tag}.log').read_text(errors='replace')
            sectors = size*2097152
            pattern = rf'sectors={sectors} GPT_backup={sectors-1} .*?sectors={sectors-1051136} .*?write=0'
            fail_unless(re.search(pattern,text), 'No verified GPT geometry '+tag)
            usage = re.findall(r'^/dev/loop\d+\s+(\d+)\s+\d+\s+(\d+)\s+\d+%\s+/overlay',text,re.M)
            fail_unless(usage, 'No df evidence '+tag)
            total, free = map(int,usage[0])
            fail_unless(total>1048576 and free>0, 'Insufficient capacity '+tag)
            rows.append(dict(size_GiB=size,stage=stage,total_KiB=total,free_KiB=free,
                             backup_lba=sectors-1,root_sectors=sectors-1051136,
                             crc_offset_messages=text.count('invalid crc_offset: 0')))
    return dict(commit=info['commit'],img_sha256=raw,qcow2_sha256=qcow,added_bytes=sizes,
                check_counts={k:len(v) for k,v in groups.items()},measurements=rows)

if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
