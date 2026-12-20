"""Bootstrap release verification with the already trusted builder and 25.12 usign key."""
import copy
import json
import re
from build import HERE, RELEASE, download, run, fail_unless, unpack, checksum


def signed_metadata(ib, work, version):
    fail_unless(re.fullmatch(r'25\.12\.\d+', version), 'A new major series requires an approved release key')
    base = f'https://downloads.immortalwrt.org/releases/{version}'
    target = base + '/targets/x86/64'
    sums = download(target+'/sha256sums',work/'sha256sums')
    download(target+'/sha256sums.sig',work/'sha256sums.sig')
    run(ib/'staging_dir/host/bin/usign','-V','-p',HERE/'immortalwrt-25.12.pub','-m',sums)
    hashes = {line.split()[1].lstrip('*'):line.split()[0] for line in sums.read_text().splitlines() if line.strip()}
    candidate = copy.deepcopy(RELEASE)
    candidate.update(version=version,base_url=base)
    for tool in ['sdk','imagebuilder']:
        name, = [n for n in hashes if n.startswith(f'immortalwrt-{tool}-{version}-x86-64') and n.endswith('.tar.zst')]
        candidate[tool] = [name,hashes[name]]
    for name in RELEASE['release_metadata']:
        download(target+'/'+name,work/name,hashes[name])
        candidate['release_metadata'][name] = hashes[name]
    profile = json.loads((work/'profiles.json').read_text())
    fail_unless(profile['target']=='x86/64' and profile['arch_packages']=='x86_64' and
                profile['version_number']==version and 'generic' in profile['profiles'], 'Target mismatch')
    candidate['revision'] = (work/'version.buildinfo').read_text().strip()
    fail_unless(candidate['revision']==profile['version_code'], 'Revision mismatch')
    linux = profile['linux_kernel']
    candidate['kernel'] = f"{linux['version']}~{linux['vermagic']}-r{linux['release']}"
    candidate['kernel_feed'] = f"{linux['version']}-{linux['release']}-{linux['vermagic']}"
    if version == RELEASE['version']:
        fail_unless(candidate == RELEASE, 'Signed release inputs differ from approved lock')
        return candidate
    for tool in ['sdk','imagebuilder']:
        name,digest = candidate[tool]
        archive = download(target+'/'+name,work/name,digest)
        unpack(archive,work/tool)
    feeds = (work/'sdk/feeds.conf.default').read_text().splitlines()
    candidate['sdk_base_feed'] = re.fullmatch(
        r'src-git --root=package base https://github.com/immortalwrt/immortalwrt.git\^([a-f0-9]{40})',feeds[0])[1]
    fail_unless(feeds[1:]==(work/'feeds.buildinfo').read_text().splitlines(),'SDK feeds mismatch')
    paths = [p.replace(RELEASE['kernel_feed'],candidate['kernel_feed']) for p in RELEASE['repositories']]
    actual = (work/'imagebuilder/repositories').read_text().splitlines()
    fail_unless(actual == [f'{base}/{p}/packages.adb' for p in paths], 'Unexpected repository layout')
    candidate['repositories'] = {}
    for path in paths:
        index = download(f'{base}/{path}/packages.adb',work/path/'packages.adb')
        run(work/'imagebuilder/staging_dir/host/bin/apk','--keys-dir',work/'imagebuilder/keys','verify',index)
        candidate['repositories'][path] = checksum(index)
    return candidate
