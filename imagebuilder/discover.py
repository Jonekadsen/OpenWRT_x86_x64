"""Read-only discovery. Stage candidates outside the checkout."""
import copy
import plugin_candidates, daily
import gzip
from release_metadata import signed_metadata
from feed_inventory import changes, inventory
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from build import RELEASE, PLUGINS, download, checksum, unpack, run, fail_unless, TARGET_URL

out = Path(os.environ['OUTPUT'])
out.mkdir(exist_ok=True)
report = {}
errors = []


def fetch(url):
    if url.startswith("https://api.github.com/") and os.getenv("GH_TOKEN"):
        return run("gh", "api", url, capture=True)
    return run('curl', '--proto', '=https', '--proto-redir', '=https', '-fsSL', '--retry', '3', url, capture=True)


def plugins():
    for repo in ['OpenListTeam/OpenList',
                 'OpenListTeam/OpenList-OpenWRT','MinimaxFlora/luci-app-adguardhome']:
        try:
            api = 'https://api.github.com/repos/' + repo
            releases = json.loads(fetch(api + '/releases?per_page=30'))
            head = json.loads(fetch(api + '/commits?per_page=1'))[0]['sha']
            report[repo] = {'head': head}
            for channel in ['stable','preview']:
                release = next((r for r in releases if not r['draft'] and r['prerelease'] == (channel=='preview')), None)
                if release:
                    report[repo][channel] = {'tag':release['tag_name'], 'assets':[
                        [a['name'],a.get('digest')] for a in release['assets']
                        if a['name'].endswith('.apk') or 'x86_64' in a['name'] or 'linux-amd64-compatible-' in a['name']]}
        except Exception as error:
            errors.append(str(error))
    report['gdy666/luci-app-lucky']={'head':json.loads(fetch('https://api.github.com/repos/gdy666/luci-app-lucky/commits?per_page=1'))[0]['sha']}
    site = fetch('https://release.66666.host/')
    versions = re.findall(r'href="[.]/(v[0-9]+[.][0-9]+[.][0-9]+[A-Za-z0-9.-]*)/"', site)
    fail_unless(versions, 'Lucky release listing changed')
    report['Lucky'] = {'stable':[v for v in versions if v[-1].isdigit() and v.count('.')==2 and v[1:].replace('.','').isdigit()],
                       'all':versions}
    sha = json.loads(fetch('https://api.github.com/repos/vernesong/OpenClash/commits/dev'))['sha']
    fail_unless(re.fullmatch('[a-f0-9]{40}',sha), 'Invalid dev commit')
    recipe = fetch(f'https://raw.githubusercontent.com/vernesong/OpenClash/{sha}/luci-app-openclash/Makefile')
    dev = re.search(r'^PKG_VERSION:=(\d+\.\d+\.\d+)$', recipe, re.M)[1]
    report['openclash-dev'] = {'sha':sha,'version':dev}
    report['locked'] = {k:v['minimum'] for k,v in PLUGINS.items()}


def release(work):
    report['stable'] = sorted(set(re.findall(r'href="([0-9]+[.][0-9]+[.][0-9]+)/"',fetch(RELEASE['base_url'].rsplit('/',1)[0]+'/'))))
    name, digest = RELEASE['imagebuilder']
    archive = download(TARGET_URL+'/'+name, work/name, digest)
    ib = work/'ib'
    unpack(archive, ib)
    candidate = signed_metadata(ib,work,RELEASE['version'])
    latest = max(report['stable'],key=lambda v:tuple(map(int,v.split('.'))))
    if tuple(map(int,latest.split('.'))) > tuple(map(int,RELEASE['version'].split('.'))):
        report['review_release']=latest
    if os.getenv('REVIEW_NEXT_RELEASE')=='1' and 'review_release' in report:
        candidate = signed_metadata(ib,work/'next',latest)
        snapshot = inventory(work/'next/imagebuilder',work/'next',candidate)
        (out/'feed-inventory.json.gz').write_bytes(gzip.compress(json.dumps(snapshot,sort_keys=True).encode(),mtime=0))
        (out/'candidate-release-lock.json').write_text(json.dumps(candidate,indent=2)+'\n')
        report['upgrade'] = latest
        return
    report['changed'] = []
    delta = {}
    for path, old in RELEASE['repositories'].items():
        index = download(RELEASE['base_url']+'/'+path+'/packages.adb', work/path/'packages.adb')
        run(ib/'staging_dir/host/bin/apk','--keys-dir',ib/'keys','verify',index)
        new = checksum(index)
        if new != old:
            apk = ib/'staging_dir/host/bin/apk'
            dump = run(apk,'--keys-dir',ib/'keys','adbdump',index,capture=True)
            delta[path] = changes(apk,path,old,dump)
            report['changed'].append(path)
            candidate['repositories'][path] = new
    for name, digest in RELEASE['release_metadata'].items():
        download(TARGET_URL+'/'+name, work/name, digest)
    kernel = json.loads((work/'profiles.json').read_text())['linux_kernel']
    abi = f"{kernel['version']}~{kernel['vermagic']}-r{kernel['release']}"
    fail_unless(abi == RELEASE['kernel'], 'Kernel ABI mismatch')
    report['installed_updates']=daily.relevant(delta)
    import build
    native=RELEASE.get('netdata_native','1.38.1-r4')
    for entries in delta.values():
        if 'netdata' not in entries:
            continue
        target=entries['netdata'][2]
        if target and build.compare(ib/'staging_dir/host/bin/apk',target,native)=='>':
            fail_unless(re.fullmatch(r'1[.]\d+[.]\d+-r\d+',target),'Netdata major version needs review')
            candidate['netdata_native']=target
            report['installed_updates']['netdata']=[native,target]
        elif 'netdata_native' in RELEASE:
            fail_unless(target==native,'Netdata regression')
    if report['changed']:
        (out/'feed-diff.json').write_text(json.dumps(delta, ensure_ascii=False, indent=2))
        snapshot = inventory(ib,work,candidate)
        (out/'feed-inventory.json.gz').write_bytes(gzip.compress(json.dumps(snapshot,sort_keys=True).encode(),mtime=0))
        (out/'candidate-release-lock.json').write_text(json.dumps(candidate,indent=2)+'\n')


mode = sys.argv[1]
try:
    with tempfile.TemporaryDirectory() as tmp:
        if mode == 'plugins':
            plugins()
        elif mode == 'release':
            release(Path(tmp))
        else:
            raise ValueError(mode)
except Exception as error:
    errors.append(str(error))
report['errors'] = errors
report['commit'] = os.getenv('GITHUB_SHA')
report['run'] = os.getenv('GITHUB_RUN_ID')
body = json.dumps(report,ensure_ascii=False,indent=2)
print(body)
(out/(mode+'-update.json')).write_text(body+'\n')
fail_unless(not errors, '上游检查失败')

if mode == 'plugins':
    def version(value):
        fail_unless(re.fullmatch(r'v\d+\.\d+\.\d+', value), 'Invalid release tag')
        return tuple(map(int, value[1:].split('.')))
    candidate = copy.deepcopy(PLUGINS)
    candidate['openclash'].pop('reviewed_release', None)
    dev = report['openclash-dev']
    minimum = candidate['openclash']['minimum']
    if daily.dev_changed(candidate['openclash']['source'][0].split('/')[-1],dev,minimum['luci-app-openclash'],fetch):
        source = 'https://codeload.github.com/vernesong/OpenClash/tar.gz/'+dev['sha']
        with tempfile.TemporaryDirectory() as tmp:
            archive = download(source,Path(tmp)/'source.tar.gz')
            candidate['openclash']['source'] = [source,checksum(archive)]
            minimum['luci-app-openclash'] = dev['version']
    # Only the amd64-v3 Alpha line from core/dev/meta is permitted.
    api = 'https://api.github.com/repos/vernesong/OpenClash'
    sha = json.loads(fetch(api+'/commits/core'))['sha']
    fail_unless(re.fullmatch('[0-9a-f]{40}', sha), 'Invalid core commit')
    root = 'https://raw.githubusercontent.com/vernesong/OpenClash/'
    asset = 'dev/meta/clash-linux-amd64-v3.tar.gz'
    current = candidate['openclash']['developer']
    old = current['archive'][0].removeprefix(root).split('/')[0]
    tag = fetch(root+sha+'/dev/core_version').splitlines()[0].strip()
    fail_unless(re.fullmatch('alpha-g[0-9a-f]+',tag), 'Unexpected Developer version')
    report['openclash-developer'] = {'version':tag, 'commit':sha}
    if sha != old:
        import core_history
        core_history.check(api,old,sha,fetch)
    url = root+sha+'/'+asset
    blob = json.loads(fetch(f'{api}/contents/{asset}?ref={sha}'))['sha']
    with tempfile.TemporaryDirectory() as tmp:
        archive = download(url,Path(tmp)/'developer.tar.gz')
        fail_unless(run('git','hash-object',archive,capture=True).strip()==blob, 'Developer blob mismatch')
        digest = checksum(archive)
        import tarfile,hashlib
        with tarfile.open(archive,'r:gz') as tar:
            member=tar.getmember('clash')
            fail_unless(member.isfile() and member.size < 160*1024*1024,'Unexpected core format')
            binary=tar.extractfile(member).read()
        fail_unless(binary[:6]==b'\x7fELF\x02\x01' and binary[18:20]==b'\x3e\x00'
                    ,'Alpha ELF architecture mismatch')
        packed=binary
        if b'UPX!' in binary[:1024]:
            # Inspect an unpacked copy, never execute the upstream program.
            tool=download('https://github.com/upx/upx/releases/download/v5.3.1/upx-5.3.1-amd64_linux.tar.xz',
                Path(tmp)/'upx.tar.xz','a559745c9de96101f77cab4a71c396556181b748fcade73e51cc5a6268dcecad')
            exe=Path(tmp)/'upx'
            with tarfile.open(tool) as t:
                exe.write_bytes(t.extractfile('upx-5.3.1-amd64_linux/upx').read())
            exe.chmod(0o700)
            path=Path(tmp)/'core'
            path.write_bytes(binary)
            run(exe,'-d',path)
            binary=path.read_bytes()
        commit=json.loads(fetch('https://api.github.com/repos/MetaCubeX/mihomo/commits/'+tag[7:]))['sha']
        fail_unless(tag.encode() in binary and re.fullmatch('[a-f0-9]{40}',commit)
                    and commit.startswith(tag[7:]), 'Alpha commit mismatch')
        report['openclash-developer']['upstream_commit']=commit
        report['openclash-developer'].update(archive_sha256=digest,elf_sha256=hashlib.sha256(packed).hexdigest(),
            arch='linux-amd64-v3',blob=blob)
    if tag == current['version']:
        fail_unless(digest == current['archive'][1], 'Same Developer version changed, review required')
    else:
        fail_unless(sha != old and digest != current['archive'][1], 'Inconsistent Developer update')
        current.update(version=tag, archive=[url,digest])
    daily.adguard(report,candidate,fetch)
    for name in ['openlist','lucky']:
        try:
            updated = copy.deepcopy(candidate[name])
            getattr(plugin_candidates,name)(report, updated, fetch)
            candidate[name] = updated
        except Exception as error:
            report['errors'].append(f'{name}: {error}')
    (out/'plugins-update.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    fail_unless(not report['errors'],str(report['errors']))
    if candidate != PLUGINS:
        (out/'candidate-plugins-lock.json').write_text(json.dumps(candidate,indent=2)+'\n')
