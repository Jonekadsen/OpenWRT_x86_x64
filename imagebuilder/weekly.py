"""Carry verified update inputs in each published release, without writing to main."""
import base64
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
LOCKS = ('plugins-lock.json', 'release-lock.json', 'feed-inventory.json.gz')
SEED = '50614524940'
SEED_HASH = '12c7dc56a2576ae807b1ed6020d8c5c1bf253a6efe4d2c780e0f9889ea6463f6'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def gh(*args):
    return subprocess.check_output(['gh', *args])


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text())


def summary(line):
    print(line, flush=True)
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as stream:
        print(line, file=stream)


def validate_inventory(folder):
    with gzip.open(folder / LOCKS[2]) as stream:
        inventory = json.load(stream)
    for value in read(folder / LOCKS[1])['repositories'].values():
        require(inventory.get(value), 'Missing feed inventory for ' + value)


def restore(repo):
    release = json.loads(gh('api', f'repos/{repo}/releases/latest'))
    tag = release['tag_name']
    require(re.fullmatch(r'iwrt-25\.12\.\d+-\d+', tag), 'Unexpected latest release, check baseline')
    for name in LOCKS:
        blob = json.loads(gh('api', f'repos/{repo}/contents/imagebuilder/{name}?ref={tag}'))
        data = base64.b64decode(blob['content'])
        oid = subprocess.check_output(['git', 'hash-object', '--stdin'], input=data).decode().strip()
        require(blob['sha'] == oid and oid, 'Tag blob mismatch: ' + name)
        (ROOT / name).write_bytes(data)
    validate_inventory(ROOT)
    summary('已核验上次发布的锁定文件和索引清单 ' + tag)


def discover(repo):
    restore(repo)
    out = Path(os.environ['OUTPUT'])
    for mode in ('plugins', 'release'):
        subprocess.run([sys.executable, ROOT / 'discover.py', mode], check=True)
    changes = []
    for name in LOCKS:
        path = out / ('candidate-' + name if name.endswith('.json') else name)
        if path.exists() and digest(path) != digest(ROOT / name):
            changes.append(name)
        else:
            path = ROOT / name
        shutil.copyfile(path, out / name)
    validate_inventory(out)
    summary('更新项目 ' + ', '.join(changes) if changes else '未检测到更新，跳过构建和发布。')
    with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
        print('changed=' + ('yes' if changes else 'no'), file=stream)


def release_notes(info, completed):
    stamp = datetime.fromisoformat(completed.replace('Z', '+00:00')).astimezone(timezone.utc)
    revision = info['revision'].split('-', 1)[1]
    require(re.fullmatch('[a-f0-9]{7,40}', revision), 'Unexpected upstream revision')
    kernel = info['kernel_abi'].split('~')[0]
    source = 'https://github.com/immortalwrt/immortalwrt'
    return stamp.strftime('%Y年%m月%d日'), (
        '---\n\n📥 固件下载\n\n'
        '| 项目 | 值 |\n| :---: | :---: |\n'
        f'| 源码 | [{source}@openwrt-25.12]({source}/tree/openwrt-25.12) |\n'
        f'| 源码提交 | [`{revision[:7]}`]({source}/commit/{revision}) |\n'
        f'| 内核 | {kernel} |\n'
        f'| 构建时间 | {stamp:%Y-%m-%d %H:%M} UTC |\n')


def tag_inputs(folder, tag):
    # Keep the actual build inputs in the source archives without modifying main.
    paths = []
    for name in LOCKS:
        path = ROOT / name
        shutil.copyfile(folder / name, path)
        paths.append(str(path))
    subprocess.run(['git', 'add', '--', *paths], check=True)
    tree = subprocess.check_output(['git', 'write-tree'], text=True).strip()
    identity = ['git', '-c', 'user.name=github-actions[bot]', '-c',
                'user.email=41898282+github-actions[bot]@users.noreply.github.com']
    commit = subprocess.check_output(identity + ['commit-tree', tree, '-p', os.environ['GITHUB_SHA'],
                                    '-m', 'Verified build inputs for ' + tag], text=True).strip()
    subprocess.run(['git', '-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential',
                    'push', 'origin', f'{commit}:refs/tags/{tag}'], check=True)


def publish(repo, seed):
    require(os.environ['GITHUB_REF'] == 'refs/heads/main', 'Only main may publish')
    folder = Path('firmware-output')
    run = SEED if seed else os.environ['GITHUB_RUN_ID']
    info = read(folder / 'build-info.json')
    trace = read(folder / 'provenance.json')
    version = info['release']
    require(re.fullmatch(r'25\.12\.\d+', version), 'Unapproved release series')
    image, = folder.glob('*-squashfs-combined-efi.img.gz')
    require(image.name == f'immortalwrt-{version}-x86-64-generic-squashfs-combined-efi.img.gz', 'Wrong target')
    sha = digest(image)
    require(trace['run'] == run and trace['images']['raw_image'] == sha, 'Image provenance mismatch')
    require(info['commit'] == trace['firmware_commit'], 'Build commit mismatch')
    if seed:
        require(sha == SEED_HASH and trace['test_commit'] == 'd27c3d32cf0058d5a4ab894f41a45c6adbf7f02e', 'Wrong seed')
        shutil.copyfile(ROOT / LOCKS[2], folder / LOCKS[2])
    else:
        require(info['commit'] == os.environ['GITHUB_SHA'], 'Incorrect workflow commit')
    for name in ('qemu-results.json', 'reference-upgrade.json'):
        report = read(folder / name)
        require(set(report['checks'].values()) == {'pass'}, name)
    require(report['target_sha256'] == sha, 'Upgrade tested a different image')
    delta = read(folder / 'migration-diff.json')
    for key in ('missing_required','unexpected_explicit_removals','downgraded'):
        require(not delta[key], 'Review required: ' + key)
    validate_inventory(folder)
    tag = f'iwrt-{version}-{run}'
    qcow = folder / (image.name.removesuffix('.img.gz') + '.qcow2')
    require(qcow.name == info['qemu_image'] and digest(qcow) == trace['images']['qemu_image'],
            'QCOW2 provenance mismatch')
    assets = [image, qcow]
    if seed:
        require(digest(qcow) == '4fc2dd79d50a26c3deaa0075a27dd7665dfd202c58d66abcc43ea6ae3fc47432',
                'Unexpected seed disk')
        completed = '2026-12-20T10:29:31Z'
    else:
        completed = (folder / 'build-completed-at.txt').read_text().strip()
    title, notes = release_notes(info, completed)
    if seed:
        existing = json.loads(gh('api', f'repos/{repo}/releases/tags/{tag}'))
        old = {a['name']: a for a in existing['assets']}
        require(old[image.name]['digest'] == 'sha256:' + sha, 'Published image differs')
        if qcow.name not in old:
            gh('release','upload',tag,qcow,'--repo',repo)
        gh('release','edit',tag,'--repo',repo,'--title',title,'--notes',notes)
    else:
        tag_inputs(folder, tag)
        gh('release','create',tag,'--repo',repo,'--verify-tag','--draft',
           '--title',title,'--notes',notes)
        for path in assets:
            gh('release','upload',tag,path,'--repo',repo)
        draft = json.loads(gh('release','view',tag,'--repo',repo,'--json','apiUrl'))
        uploaded = json.loads(gh('api', draft['apiUrl']))
        require({a['name']:a['digest'] for a in uploaded['assets']} ==
                {p.name:'sha256:' + digest(p) for p in assets}, 'Draft image verification failed')
        gh('release','edit',tag,'--repo',repo,'--draft=false','--latest')
    published = json.loads(gh('api', f'repos/{repo}/releases/tags/{tag}'))
    hashes = {a['name']: a['digest'] for a in published['assets']}
    for path in [*assets, sums]:
        require(hashes.get(path.name) == 'sha256:' + digest(path), 'Published digest mismatch: ' + path.name)
    if seed:
        restore(repo)
        require(all(digest(ROOT / name) == digest(folder / name) for name in LOCKS), 'Tag inputs differ')
        obsolete = {*LOCKS, 'build-info.json', 'provenance.json', 'core.json', 'SHA256SUMS',
                    image.name.replace('-squashfs-combined-efi.img.gz', '.manifest')}
        for name in sorted(obsolete & old.keys()):
            gh('api','-X','DELETE',f"repos/{repo}/releases/assets/{old[name]['id']}")
    final = json.loads(gh('api', f'repos/{repo}/releases/tags/{tag}'))
    require(sorted(a['name'] for a in final['assets']) == [p.name for p in assets], 'Unexpected assets')
    summary('已发布并核对附件摘要 ' + published['html_url'])


if __name__ == '__main__':
    repo = os.environ['GITHUB_REPOSITORY']
    if sys.argv[1] == 'weekly':
        discover(repo)
    else:
        require(sys.argv[1] in ('seed','publish'), 'Unknown action')
        publish(repo, sys.argv[1] == 'seed')
