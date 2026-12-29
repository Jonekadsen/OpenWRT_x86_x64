"""Offline upgrade preflight, never contacts or modifies a router."""
from pathlib import Path
import gzip,json,sys

def check(folder, artifact):
    lock=json.loads((folder/'release-lock.json').read_text())
    with gzip.open(folder/'feed-inventory.json.gz') as f:
        inventory=json.load(f)
    official={}
    for digest in lock['repositories'].values():
        official.update(inventory[digest])
    selected=json.loads(artifact.read_text())
    mandatory={'upstream-set-'+s for s in ('openlist','lucky','adguardhome')}|{'upstream-luci-app-openclash'}
    if not mandatory <= selected.keys() or any(n in selected for n in ('netdata','upstream-netdata','upstream-adguardhome','adguardhome')):
        raise ValueError('Wrong suite selection or duplicated native service')
    missing=sorted((set(selected)|{'luci-app-upstream'})-official.keys())
    result={'target':lock['version'],'kernel':lock['kernel'],'missing_from_distribution':missing,
            'netdata':official.get('netdata'),'netdata_required':'1.38.1-r4',
            'adguardhome':official.get('adguardhome'),'required_world':sorted(mandatory|{'lucky','adguardhome','netdata','luci-app-upstream'}),
            'remove_from_imagebuilder_selection':sorted(n.removeprefix('upstream-') for n in selected if n.startswith('upstream-') and not n.startswith('upstream-set-')),
            'public_asu':'BLOCKED' if missing or official.get('netdata')!='1.38.1-r4' else 'REVIEW',
            'imagebuilder':'REQUIRES_VERIFIED_LOCAL_APKS'}
    return result
if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
