"""Reduce the verified weekly results to supported channels only."""
from pathlib import Path
import json,re,sys,subprocess

def lucky(tags):
    releases=[]
    for tag in tags:
        match=re.fullmatch(r'v(\d+\.\d+\.\d+)(beta\d*)?',tag,re.I)
        if match:
            version,suffix=match.groups()
            releases.append((tuple(map(int,version.split('.'))),bool(suffix),
                             int(suffix[4:] or 0) if suffix else 0,tag))
    # Prefer beta on equal numeric version; never select an older version.
    def best(items):
        return max(items)[3] if items else None
    if not releases:
        raise ValueError('Lucky listing unavailable')
    return dict(beta=best([r for r in releases if r[1]]),stable=best([r for r in releases if not r[1]]),
                selected=best(releases))

def main(out):
    src=json.loads((out.parent/'plugins-update.json').read_text())
    if src['errors']:
        raise ValueError(src['errors'])
    report={}
    for name in ['OpenListTeam/OpenList','OpenListTeam/OpenList-OpenWRT','MinimaxFlora/luci-app-adguardhome']:
        if name in src:
            tag=src[name]['stable']['tag']
        else:
            item=json.loads(subprocess.check_output(['gh','api','repos/'+name+'/releases/latest']))
            if item['prerelease'] or item['draft']:
                raise ValueError(name)
            tag=item['tag_name']
        if not re.fullmatch(r'v?\d+\.\d+\.\d+',tag):
            raise ValueError(tag)
        report[name]=dict(stable=tag,url=f'https://github.com/{name}/releases/tag/{tag}')
    report['Lucky-site']=lucky(src['Lucky']['all'])
    report['OpenClash-dev']=src['openclash-dev']
    report['alpha']=src['openclash-developer']
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(out.read_text())
if __name__=='__main__':
    main(Path(sys.argv[1]))
