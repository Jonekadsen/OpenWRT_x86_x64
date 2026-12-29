"""Allow only upstream release assets matched to a reviewed recipe and trust root."""
import re
import tarfile
import hashlib
import tempfile
from pathlib import Path
from build import download, checksum, fail_unless


def version(value):
    fail_unless(re.fullmatch(r'v?\d+\.\d+\.\d+', value), 'Invalid release version')
    return tuple(map(int,value.lstrip('v').split('.')))


def source(repo, sha):
    fail_unless(re.fullmatch('[a-f0-9]{40}',sha), 'Invalid commit')
    url = f'https://codeload.github.com/{repo}/tar.gz/{sha}'
    with tempfile.TemporaryDirectory() as tmp:
        return [url, checksum(download(url,Path(tmp)/'recipe.tar.gz'))]


def openlist(report, lock, fetch):
    latest = report['OpenListTeam/OpenList']['stable']['tag']
    from daily import tag_commit
    repo='OpenListTeam/OpenList-OpenWRT'
    bundle=report[repo]['stable']
    previous=lock['minimum']['openlist'].split('-')[0]
    if version(latest)<version(previous):
        return
    prior_tag=lock.get('bundle_tag') or lock['release_bundle'][0].split('/')[-2]
    if version(bundle['tag'])<version(prior_tag):
        return
    if bundle['tag']==prior_tag:
        if version(latest)>version(previous):
            report[repo]['pending']='等待官方配方匹配新版核心'
        return
    sha=tag_commit(repo,bundle['tag'],fetch)
    base=f'https://raw.githubusercontent.com/{repo}/{sha}/'
    recipe=fetch(base+'openlist/Makefile')
    number=latest.removeprefix('v')
    if 'PKG_VERSION:='+number not in recipe.splitlines():
        report[repo]['pending']='等待核心和 Web 配方同步'
        return
    fail_unless('PKG_WEB_VERSION:='+number in recipe.splitlines() and
                re.search(r'^PKG_HASH:=[a-f0-9]{64}$',recipe,re.M) and
                re.search(r'^\s*HASH:=[a-f0-9]{64}$',recipe,re.M),'Unmatched OpenList recipe')
    ui=fetch(base+'luci-app-openlist/Makefile')
    def apk_version(text):
        return re.search(r'^PKG_VERSION:=(\d+\.\d+\.\d+)$',text,re.M)[1]+'-r'+re.search(r'^PKG_RELEASE:=(\d+)$',text,re.M)[1]
    for name,text in [('openlist',recipe),('luci-app-openlist',ui)]:
        new=apk_version(text)
        def order(v):
            tag,rev=v.split('-r')
            return version(tag),int(rev)
        fail_unless(order(new)>=order(lock['minimum'][name]),'OpenList downgrade '+name)
        lock['minimum'][name]=new
    lock['source']=source(repo,sha)
    # SDK required for database, TLS and libgcc fixes. Never install unverified bundles.
    lock.pop('release_bundle',None)
    lock['bundle_tag']=bundle['tag']


def lucky(report, lock, fetch):
    from daily import lucky_channels
    tag=lucky_channels(report['Lucky'],lock)
    if not tag:
        return
    installed = version(lock['minimum']['lucky'].split('-')[0])
    if version(tag) < installed or (version(tag) == installed and 'beta/' not in lock['release_url']):
        return
    root = f'https://release.66666.host/{tag}/'
    repo = 'gdy666/luci-app-lucky'
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        key = root+'apk/lucky-apk-public.pem'
        download(key,work/'publisher.pem',lock['key'][1])
        lock['key'][0] = key
        lock['release_url'] = root
        lock['source'] = source(repo,report[repo]['head'])
        binary = root+f'{tag[1:]}_lucky/lucky_{tag[1:]}_Linux_x86_64.tar.gz'
        lock['binary'] = [binary,checksum(download(binary,work/'binary.tar.gz'))]
        with tarfile.open(work/'binary.tar.gz') as archive:
            member = archive.getmember('lucky')
            fail_unless(member.isfile(), 'Expected regular Lucky binary')
            lock['binary_sha256'] = hashlib.file_digest(archive.extractfile(member), 'sha256').hexdigest()
        for name in lock['apks']:
            directory = 'apk/lucky/x86_64/' if name=='lucky' else 'apk/'
            pattern = r'href="[.]/('+re.escape(name)+r'-[0-9][A-Za-z0-9._~-]*\.apk)"'
            files = set(re.findall(pattern,fetch(root+directory)))
            if len(files)!=1:
                raise ValueError(f'Unresolved Lucky publisher assets for {name}')
            filename, = files
            path = directory+filename
            lock['apks'][name] = [path,checksum(download(root+path,work/filename))]
        lock['minimum']['lucky'] = tag[1:]+'-r1'
