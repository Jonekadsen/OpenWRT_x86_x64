"""Carry verified update inputs in each published release, without writing to main."""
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
    assets = {a['name']: a for a in release['assets']}
    for name in LOCKS:
        asset = assets[name]
        data = gh('api', f"repos/{repo}/releases/assets/{asset['id']}", '-H', 'Accept: application/octet-stream')
        require(asset['digest'] == 'sha256:' + hashlib.sha256(data).hexdigest(), name)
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
    manifest, = folder.glob('*.manifest')
    assets = [image, manifest] + [folder / name for name in (*LOCKS, 'build-info.json','provenance.json','core.json')]
    sums = Path('SHA256SUMS')
    sums.write_text(''.join(f'{digest(p)}  {p.name}\n' for p in assets))
    notes = (f"ImmortalWrt {version} · x86/64 · SquashFS UEFI · RootFS 1024 MiB\n\n"
             f"新装 LAN 10.10.10.2/24，保留配置升级沿用原 LAN。OpenClash Developer {read(folder/'core.json')['version']} "
             "需要 x86-64-v3，不支持 Smart 策略。请先备份，在克隆机验证。\n\n"
             f"IMG.GZ SHA256 `{sha}`\n\n构建提交 `{info['commit']}` · "
             f"[启动及升级验收](https://github.com/{repo}/actions/runs/{run})")
    gh('release','create',tag,'--repo',repo,'--target',os.environ['GITHUB_SHA'],
       '--title',f'ImmortalWrt {version} x86/64 UEFI · {run}', '--notes',notes,'--latest',
       *assets, sums)
    published = json.loads(gh('api', f'repos/{repo}/releases/tags/{tag}'))
    hashes = {a['name']: a['digest'] for a in published['assets']}
    for path in [*assets, sums]:
        require(hashes.get(path.name) == 'sha256:' + digest(path), 'Published digest mismatch: ' + path.name)
    summary('已发布并核对附件摘要 ' + published['html_url'])


if __name__ == '__main__':
    repo = os.environ['GITHUB_REPOSITORY']
    if sys.argv[1] == 'weekly':
        discover(repo)
    else:
        require(sys.argv[1] in ('seed','publish'), 'Unknown action')
        publish(repo, sys.argv[1] == 'seed')
