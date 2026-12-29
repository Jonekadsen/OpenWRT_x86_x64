#!/usr/bin/env python3
import argparse
import firmware_plugins as fw
import sys
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urljoin

HERE = Path(__file__).resolve().parent
RELEASE = json.loads((HERE / 'release-lock.json').read_text())
PLUGINS = json.loads((HERE / 'plugins-lock.json').read_text())
POLICY = json.loads((HERE / 'package-policy.json').read_text())
TARGET = RELEASE['target']
BASE = RELEASE['base_url']
TARGET_URL = f'{BASE}/targets/{TARGET}'
PACKAGE_NAME = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9+_.-]*')


def run(*command, cwd=None, capture=False):
    if 'RUNNER_TEMP' in os.environ and (command[:2] == ('make', 'image') or command[:2] == ('bash', HERE / 'sdk-build.sh')):
        phase = 'SDK' if command[0] == 'bash' else 'ImageBuilder'
        command = ('/usr/bin/time', '-a', '-o', Path(os.environ['RUNNER_TEMP']) / 'phase-times',
                   '-f', phase + ' %e 秒', *command)
    return subprocess.run(command, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def checksum(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download(url, path, sha256=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if sha256 and path.is_file() and checksum(path) == sha256:
        return path
    partial = path.with_suffix(path.suffix + '.part')
    run('curl', '--proto', '=https', '--proto-redir', '=https', '-fsSL',
        '--retry', '4', '--retry-all-errors', '--connect-timeout', '20',
        '--output', partial, url)
    if sha256 and checksum(partial) != sha256:
        raise ValueError(f'SHA256 mismatch for {url}')
    partial.replace(path)
    return path


def unpack(archive, directory, strip=1):
    directory.mkdir(parents=True, exist_ok=True)
    run('tar', '-xf', archive, '-C', directory, f'--strip-components={strip}')


def fail_unless(condition, message):
    if not condition:
        raise ValueError(message)


def compare(apk, left, right):
    return run(apk, 'version', '--test', left, right, capture=True).strip()


def apk_metadata(apk, keys, path):
    metadata = run(apk, '--keys-dir', keys, 'adbdump', path, capture=True)
    fail_unless('#%SCHEMA: 676B6370' in metadata, f'{path.name}: expected APK v3 package')
    info = metadata.split('info:\n', 1)[1].split('\npaths:', 1)[0]
    return dict(re.findall(r'^  (name|version|arch): (\S+)$', info, re.M)), info


def add_apk(apk, keys, source, name, minimum, directory, provenance):
    run(apk, '--keys-dir', keys, 'verify', source)
    metadata, info = apk_metadata(apk, keys, source)
    fail_unless(metadata['name'] == name, f'{source.name}: expected package {name}')
    fail_unless(metadata['arch'] in ('noarch', 'all', RELEASE['architecture']),
                f'{source.name}: incompatible architecture {metadata["arch"]}')
    fail_unless(not minimum or compare(apk, metadata['version'], minimum) in ('=', '>'),
                f'{source.name}: version below {minimum}')
    shutil.copyfile(source, directory / source.name)
    return {**metadata, 'sha256': checksum(source), 'provenance': provenance,
            'metadata': info.rstrip()}


def install_plugins(work, ib, apk, output, force_sdk, *, standalone=False):
    keys = ib / 'keys'
    incoming = work / 'downloads'
    signed = []
    sdk_groups = {'openclash', 'openlist'}
    lucky = PLUGINS['lucky']
    if 'lucky' in force_sdk:
        sdk_groups.add('lucky')
    else:
        url, digest = lucky['key']
        lucky_keys = work / 'lucky-keys'
        download(url, lucky_keys / 'lucky-apk-public.pem', digest)
        with tempfile.TemporaryDirectory(dir=work) as staging:
            staging = Path(staging)
            try:
                for name, (relative, digest) in lucky['apks'].items():
                    url = urljoin(lucky['release_url'], relative)
                    package = download(url, incoming / Path(relative).name, digest)
                    signed.append(add_apk(apk, lucky_keys, package, name,
                                          lucky['minimum'].get(name), staging, url))
            except subprocess.CalledProcessError as error:
                # A missing publisher asset can be replaced by a verified SDK build.
                # Integrity and metadata failures stop the build.
                if error.cmd[0] != 'curl' or error.returncode != 22:
                    raise
                sdk_groups.add('lucky')
                signed.clear()
            if signed:
                for package in staging.glob('*.apk'):
                    shutil.copyfile(package, ib / 'packages' / package.name)
                shutil.copyfile(lucky_keys / 'lucky-apk-public.pem', keys / 'lucky-apk-public.pem')

    openlist = PLUGINS['openlist']
    if not standalone:
        fw.prepare(sys.modules[__name__],work)
        os.environ['NATIVE_NETDATA']='1' if RELEASE.get('netdata_native') else '0'
        os.environ['PUBLISHER_LUCKY']='1' if signed else '0'
        sdk_groups.add('lucky')
    if standalone and 'openlist' not in force_sdk and 'release_bundle' in openlist:
        url, digest = openlist['release_bundle']
        bundle = download(url, incoming / 'openlist-release.tar.gz', digest)
        with tempfile.TemporaryDirectory(dir=work) as staging:
            staging = Path(staging)
            unpack(bundle, staging)
            upstream = {apk_metadata(apk, keys, package)[0]['name']: package
                        for package in staging.glob('*.apk')}
            if openlist['minimum'].keys() <= upstream.keys():
                verified = subprocess.run([apk, '--keys-dir', keys, 'verify',
                                           *upstream.values()], check=False).returncode == 0
                if verified:
                    for name, package in sorted(upstream.items()):
                        signed.append(add_apk(apk, keys, package, name,
                                              openlist['minimum'].get(name), ib / 'packages', url))
                    sdk_groups.remove('openlist')
                else:
                    print('OpenList release APK has no trusted publisher key. Building with the official SDK.',
                          flush=True)

    if sdk_groups:
        sdk_name, sdk_sha = RELEASE['sdk']
        archive = download(f'{TARGET_URL}/{sdk_name}', work / sdk_name, sdk_sha)
        sdk = work / 'sdk'
        if not (sdk / 'Makefile').exists():
            unpack(archive, sdk)
        feeds = (output / 'feeds.buildinfo').read_text()
        sdk_feeds = (sdk / 'feeds.conf.default').read_text().splitlines()
        root_feed = ('src-git --root=package base https://github.com/immortalwrt/'
                     f'immortalwrt.git^{RELEASE["sdk_base_feed"]}')
        fail_unless(sdk_feeds == [root_feed, *feeds.splitlines()], 'Unexpected SDK feed revisions')
        for group in sdk_groups:
            url, digest = PLUGINS[group]['source']
            download(url, incoming / f'{group}-source.tar.gz', digest)
        if 'openclash' in sdk_groups:
            developer = PLUGINS['openclash']['developer']
            url, digest = developer['archive']
            download(url, incoming/'developer.tar.gz', digest)
            (output/'core.json').write_text(json.dumps({
                'mode':'Developer', 'url':url, 'sha256':digest, 'version':developer['version']
            },indent=2))
        if 'openlist' in sdk_groups:
            url, digest = openlist['go_host']
            download(url, incoming / 'go-openlist.tar.gz', digest)
        if 'lucky' in sdk_groups:
            url, digest = lucky['binary']
            download(url, incoming / Path(url).name, digest)
        run('bash', HERE / 'sdk-build.sh', sdk, incoming, work / 'sdk-apks',
            keys / 'local-private-key.pem', lucky['binary'][0], *sorted(sdk_groups))
        if not standalone and not RELEASE.get('netdata_native'):
            fail_unless(len(list((work/'sdk-apks').glob('netdata-1.38.1-r4.apk')))==1,'Netdata SDK output')
        sdk_keys = work / 'sdk-keys'
        sdk_keys.mkdir(exist_ok=True)
        sdk_public = sdk_keys / 'migration-sdk.pem'
        shutil.copyfile(keys / 'local-public-key.pem', sdk_public)
        allowed = {name: (group, minimum) for group in sdk_groups
                   for name, minimum in PLUGINS[group]['minimum'].items()}
        if 'lucky' in sdk_groups:
            allowed['luci-i18n-lucky-zh-cn'] = ('lucky', None)
        if 'openlist' in sdk_groups:
            allowed['luci-i18n-openlist-zh-cn'] = ('openlist', None)
        for package in sorted((work / 'sdk-apks').glob('*.apk')):
            name = apk_metadata(apk, keys, package)[0]['name']
            if not standalone and os.environ['PUBLISHER_LUCKY']=='1' and name in lucky['apks']:
                continue
            if name == 'netdata':
                signed.append(add_apk(apk, sdk_keys, package, name, '1.38.1-r4', ib/'packages',
                                      'Signed SDK, release feed admin/netdata + netdata-loop.patch '+checksum(HERE/'netdata-loop.patch')))
                continue
            group, minimum = allowed[name]
            signed.append(add_apk(apk, sdk_keys, package, name, minimum, ib / 'packages',
                                  f'SDK {RELEASE["version"]}, {PLUGINS[group]["source"][0]}'))
    installed = {package['name']: package['version'] for package in signed}
    needed = {name for plugin in PLUGINS.values() for name in plugin['minimum']}
    if standalone:
        needed.discard('lucky')  # checked independently against publisher signature and ELF digest
    fail_unless(needed <= installed.keys(), f'Missing plugin packages: {sorted(needed - installed.keys())}')
    if not standalone:
        fw.assemble(sys.modules[__name__],work,ib,apk,output,signed)
        installed={p['name']:p['version'] for p in signed}
    (output / 'plugins.json').write_text(json.dumps(signed, indent=2) + '\n')
    if not standalone and RELEASE.get('netdata_native'):
        installed['netdata']=RELEASE['netdata_native']
    return installed


def resolve_packages(ib, output, profile, installed):
    world = set((HERE / 'pve/world').read_text().split())
    world={fw.REPLACE.get(n,n) for n in world} | {'adguardhome'}
    removed = set((HERE / 'pve/removed').read_text().split())
    fail_unless(all(PACKAGE_NAME.fullmatch(x) for x in world | removed), 'Invalid PVE package')
    make_info = run('make', '-s', 'info', cwd=ib, capture=True)
    (output / 'imagebuilder-info.txt').write_text(make_info)
    fail_unless(f'Current Revision: "{RELEASE["revision"]}"' in make_info, 'ImageBuilder revision mismatch')
    defaults = set(re.search(r'^Default Packages: (.+)$', make_info, re.M)[1].split())
    defaults.update(profile['device_packages'])
    defaults -= {name[1:] for name in defaults if name.startswith('-')}
    defaults = {name for name in defaults if not name.startswith('-')}
    additions = world | {'f2fsck', 'losetup', 'netdata'}
    explicit = defaults & removed
    required = set(POLICY['required']) | installed.keys()
    selected = additions | defaults | required | {'kernel'}
    replacements = {old for old, new in POLICY['replacements'].items() if new in selected}
    excluded = set(POLICY['excluded'])
    fail_unless(not excluded & required, 'Required and excluded packages overlap')
    negatives = explicit | replacements | (excluded & selected)
    fail_unless(not (negatives & required), f'Request removes required packages: {sorted(negatives & required)}')
    fail_unless(not (explicit & additions), f'Conflicting PVE world entries: {sorted(explicit & additions)}')
    positive = selected - negatives
    constraints = {f'{name}={installed[name]}' if name in installed else name for name in positive}
    (output / 'packages.txt').write_text(' '.join(sorted(constraints) + [f'-{name}' for name in sorted(negatives)]) + '\n')
    (output / 'package-selection.json').write_text(json.dumps({
        'pve_world': sorted(world), 'explicit_removals': sorted(explicit),
        'policy_exclusions': sorted(excluded), 'applied_removals': sorted(negatives),
        'retained_defaults': sorted(defaults - negatives),
        'selected_packages': sorted(positive), 'plugin_versions': installed,
    }, indent=2) + '\n')
    return constraints


def pin_repositories(work, ib, apk, selected, output):
    mirror = work / 'mirror'
    repos = RELEASE['repositories']
    keys = ib / 'keys'
    original = ib / 'repositories'
    expected = [f'{BASE}/{path}/packages.adb' for path in repos]
    fail_unless(original.read_text().splitlines() == expected, 'Unexpected ImageBuilder repositories')
    for path, digest in repos.items():
        index = download(f'{BASE}/{path}/packages.adb', mirror / path / 'packages.adb', digest)
        run(apk, '--keys-dir', keys, 'verify', index)
    original.write_text(''.join(f'{mirror / path / "packages.adb"}\n' for path in repos))
    run('make', '-s', 'package_index', cwd=ib)
    root = work / 'solver-root'
    root.mkdir(exist_ok=True)
    urls = run(apk, '--root', root, '--keys-dir', keys, '--arch', RELEASE['architecture'],
               '--repositories-file', original, '--repository', ib / 'packages/packages.adb',
               'fetch', '--recursive', '--simulate', '--url', *sorted(selected - {'kernel'}),
               f'kernel={RELEASE["kernel"]}', capture=True).splitlines()

    def fetch_package(location):
        path = Path(location)
        if path.is_relative_to(ib / 'packages'):
            return
        relative = path.relative_to(mirror)
        fail_unless(str(relative.parent) in repos and path.suffix == '.apk', f'Unexpected APK {path}')
        if path.is_file():
            return  # APK verifies the cached package against the signed index during installation.
        download(f'{BASE}/{relative.as_posix()}', path)

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(fetch_package, urls))
    (output / 'resolved-apks.txt').write_text(''.join(
        f'{checksum(Path(location))}  {Path(location).relative_to(work)}\n' for location in sorted(urls)))


def replace_once(contents, original, replacement):
    fail_unless(contents.count(original) == 1, f'Unexpected upstream content for {original!r}')
    return contents.replace(original, replacement)


def configure_image(work, ib):
    config = ib / '.config'
    text = config.read_text()
    for setting in ('TARGET_ROOTFS_TARGZ', 'TARGET_ROOTFS_EXT4FS', 'QCOW2_IMAGES',
                    'VDI_IMAGES', 'VMDK_IMAGES', 'VHDX_IMAGES'):
        text = replace_once(text, f'CONFIG_{setting}=y\n', f'# CONFIG_{setting} is not set\n')
    for setting in ('SIGNATURE_CHECK', 'USE_APK', 'KERNEL_IPV6', 'GRUB_EFI_IMAGES', 'ISO_IMAGES'):
        fail_unless(f'CONFIG_{setting}=y\n' in text, f'Missing required ImageBuilder option {setting}')
    text = replace_once(text, "CONFIG_TARGET_KERNEL_PARTSIZE=32\n", "CONFIG_TARGET_KERNEL_PARTSIZE=512\n")
    config.write_text(text)
    # Clear the upstream formatter's scratch version between package names.
    # This keeps an explicit plugin pin from leaking to following default packages.
    builder_makefile = ib / 'Makefile'
    version_rule = '$(if $(findstring =,$(pkg)),$(eval pkg_ver:==$(lastword $(subst =, ,$(pkg)))))'
    builder_makefile.write_text(replace_once(builder_makefile.read_text(), version_rule,
                                            version_rule[:-1] + ',$(eval pkg_ver:=))'))
    marker = '$(call prepare_rootfs,$(TARGET_DIR),$(USER_FILES),$(DISABLED_SERVICES))'
    builder_makefile.write_text(replace_once(builder_makefile.read_text(), marker,
        marker + f'\n\tpython3 "{HERE}/patch-root.py" "$(TARGET_DIR)"'))
    makefile = ib / 'target/linux/x86/image/Makefile'
    grub = makefile.with_name('grub-efi.cfg')
    grub.write_text(grub.read_text() + '\n# PVE42-TRANSFER-V1-FAT10\n# PVE43-TRANSFER-V1-FAT480\n')
    old = '\t-$(CP) $(STAGING_DIR_ROOT)/boot/. $@.boot/boot/\n'
    new = '\tif [ -d $(STAGING_DIR_ROOT)/boot ]; then $(CP) $(STAGING_DIR_ROOT)/boot/. $@.boot/boot/; fi\n'
    content = makefile.read_text()
    fail_unless(content.count(old) == 2, 'Unexpected x86 boot file copy rules')
    makefile.write_text(content.replace(old, new))
    source = download('https://raw.githubusercontent.com/immortalwrt/immortalwrt/0c4cd0f9920a/'
                      'package/base-files/files/bin/config_generate', work / 'config_generate',
                      '4bc95db1b0e2eeefc817d6357a61706f1843967e58184b4ec85c3475d713d535')
    overlay = work / 'files'
    (overlay / 'bin').mkdir(parents=True, exist_ok=True)
    generation = replace_once(source.read_text(), '192.168.1.1', '10.10.10.2')
    generation = replace_once(generation, "hostname='ImmortalWrt'", "hostname='OpenWrt'")
    generation = replace_once(generation, 'if [ ! -s /etc/config/network ]; then\n',
                              'if [ ! -s /etc/config/network ]; then\n'
                              '\tif [ ! -e /overlay/upper/etc/config/luci ] && [ ! -e /sysupgrade.tgz ] &&\n'
                              '\t   [ ! -e /tmp/sysupgrade.tar ]; then\n'
                              '\t\ttouch /tmp/immortalwrt-fresh-network\n\tfi\n')
    startup = overlay / 'bin/config_generate'
    startup.write_text(generation)
    startup.chmod(0o755)
    shutil.copytree(HERE / 'files', overlay, dirs_exist_ok=True)
    return overlay


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--force-sdk', choices=tuple(PLUGINS), action='append', default=[])
    args = parser.parse_args()
    os.umask(0o022)
    work, output = args.work.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for name in ('mkisofs', 'qemu-img', 'zstd'):
        fail_unless(shutil.which(name), f'Missing host build tool: {name}')
    name, digest = RELEASE['imagebuilder']
    builder = download(f'{TARGET_URL}/{name}', work / name, digest)
    ib = work / 'imagebuilder'
    unpack(builder, ib)
    for name, digest in RELEASE['release_metadata'].items():
        download(f'{TARGET_URL}/{name}', output / name, digest)
    fail_unless((output / 'version.buildinfo').read_text().strip() == RELEASE['revision'], 'Release mismatch')
    profile = json.loads((output / 'profiles.json').read_text())['profiles'][RELEASE['profile']]
    apk = ib / 'staging_dir/host/bin/apk'
    run('make', '-s', '_check_keys', cwd=ib)
    plugins = install_plugins(work, ib, apk, output, args.force_sdk)
    selected = resolve_packages(ib, output, profile, plugins)
    pin_repositories(work, ib, apk, selected, output)
    run('python3', HERE / 'gates.py', ib, output)
    overlay = configure_image(work, ib)
    cc, = work.glob('sdk/staging_dir/toolchain-*/bin/*-linux-musl-gcc')
    run(cc, '-Os', '-Wall', '-Werror', '-s', HERE / 'pve-gpt.c', '-o', overlay / 'usr/sbin/pve-gpt')
    run('make', 'image', f'PROFILE={RELEASE["profile"]}', f'FILES={overlay}',
        f'PACKAGES={(output / "packages.txt").read_text().strip()}',
        f'ROOTFS_PARTSIZE={RELEASE["rootfs_mib"]}', cwd=ib)
    run('python3', HERE / 'verify-image.py', ib, output, profile['image_prefix'])


if __name__ == '__main__':
    main()
