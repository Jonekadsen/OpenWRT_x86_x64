"""Daily firmware decisions use the last published inputs and the actual ROM set."""
import json,re
from pathlib import Path
from build import fail_unless
from plugin_candidates import version, source
from upstreams.watch import lucky

ROOT=Path(__file__).resolve().parent

def tag_commit(repo,tag,fetch):
    version(tag)
    sha=json.loads(fetch(f'https://api.github.com/repos/{repo}/commits/{tag}'))['sha']
    fail_unless(re.fullmatch('[0-9a-f]{40}',sha),'Invalid release commit')
    return sha

def adguard(report,candidate,fetch):
    repo='MinimaxFlora/luci-app-adguardhome'
    tag=report[repo]['stable']['tag']
    old=candidate.get('adguardhome',{'version':'1.1.3'})
    if version(tag)<=version(old['version']):
        return
    sha=tag_commit(repo,tag,fetch)
    recipe=fetch(f'https://raw.githubusercontent.com/{repo}/{sha}/Makefile')
    number=tag.removeprefix('v')
    fail_unless('PKG_VERSION:='+number in recipe.splitlines(),'AdGuard Home LuCI tag mismatch')
    candidate['adguardhome']=dict(version=number,source=source(repo,sha),minimum={})

def lucky_channels(report,lock):
    channels=lucky(report['all'])
    report.update(channels)
    if channels['beta'] and not lock['release_url'].endswith('/'+channels['beta']+'/'):
        report['beta_policy']='仅报告，新的 Beta 需要单独审核'
    return channels['stable']

def dev_changed(old,dev,minimum,fetch):
    if version(dev['version'])<version(minimum) or old==dev['sha']:
        return False
    api='https://api.github.com/repos/vernesong/OpenClash'
    import core_history
    core_history.check(api,old,dev['sha'],fetch)
    def tree(sha):
        data=json.loads(fetch(f'{api}/git/trees/{sha}'))
        item,=[x for x in data['tree'] if x['path']=='luci-app-openclash' and x['type']=='tree']
        return item['sha']
    return tree(old)!=tree(dev['sha'])

def relevant(delta):
    names={s.split(' - ')[0] for s in (ROOT/'pve/daily.manifest').read_text().splitlines()}
    # Locally packaged plugins are not candidates from same-named distro entries.
    names -= {'lucky','luci-app-upstream'}
    names={n for n in names if not n.startswith('upstream-')}
    changes={}
    for rows in delta.values():
        for name,(change,old,new) in rows.items():
            if name not in names or name=='netdata':
                continue
            fail_unless(change not in ('降级','移除'), 'Review official package '+name+': '+change)
            if change=='升级':
                changes[name]=[old,new]
    return changes
