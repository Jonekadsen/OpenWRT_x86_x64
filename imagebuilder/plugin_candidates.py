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
    if version(latest) <= version(lock['minimum']['openlist'].split('-')[0]):
        return
    bundle = report['OpenListTeam/OpenList-OpenWRT']['stable']
    fail_unless(bundle['tag']==latest, 'OpenList release bundle not synchronized')
    name = 'SNAPSHOT-x86_64.tar.gz'
    digest = dict(bundle['assets']).get(name)
    fail_unless(digest and re.fullmatch('sha256:[a-f0-9]{64}',digest),'No release asset digest')
    repo = 'OpenListTeam/luci-app-openlist'
    sha = report[repo]['head']
    recipe = fetch(f'https://raw.githubusercontent.com/{repo}/{sha}/openlist/Makefile')
    fail_unless(f'PKG_VERSION:={latest[1:]}' in recipe.splitlines() and
                re.search(r'^PKG_HASH:=[a-f0-9]{64}$',recipe,re.M) and
                re.search(r'^\s*HASH:=[a-f0-9]{64}$',recipe,re.M), 'Unmatched OpenList recipe')
    lock['source'] = source(repo,sha)
    lock['release_bundle'] = [f'https://github.com/OpenListTeam/OpenList-OpenWRT/releases/download/{latest}/{name}',digest[7:]]
    lock['minimum']['openlist'] = latest[1:]+'-r1'


def lucky(report, lock, fetch):
    tag = max(report['Lucky']['stable'], key=version)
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
