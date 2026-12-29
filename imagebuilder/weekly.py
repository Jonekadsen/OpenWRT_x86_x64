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
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
LOCKS = ('plugins-lock.json', 'release-lock.json', 'feed-inventory.json.gz')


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
    date = datetime.strptime(tag, '%Y年%m月%d日')
    require(tag == date.strftime('%Y年%m月%d日') == release['name'], 'Expected matching date title and tag')
    for name in LOCKS:
        blob = json.loads(gh('api', f'repos/{repo}/contents/imagebuilder/{name}?ref={quote(tag)}'))
        data = base64.b64decode(blob['content'])
        oid = subprocess.check_output(['git', 'hash-object', '--stdin'], input=data).decode().strip()
        require(blob['sha'] == oid and oid, 'Tag blob mismatch: ' + name)
        if name == 'plugins-lock.json':
            version = json.loads(data)['lucky']['minimum']['lucky'].split('-')[0]
            if tuple(map(int,version.split('.'))) < (3,10,0):
                summary('旧发布低于 PVE Lucky 下限，使用本分支已审核插件锁')
                continue
        (ROOT / name).write_bytes(data)
    validate_inventory(ROOT)
    summary('已核验上次发布的锁定文件和索引清单 ' + tag)
    return tag


def discover(repo, *, rehearsal=False):
    previous = restore(repo)
    out = Path(os.environ['OUTPUT'])
    os.environ.pop('REVIEW_NEXT_RELEASE',None)
    for mode in ('plugins', 'release'):
        subprocess.run([sys.executable, ROOT / 'discover.py', mode], check=True)
    changes = []
    for name in LOCKS:
        path = out / ('candidate-' + name if name.endswith('.json') else name)
        if path.exists() and digest(path) != digest(ROOT / name):
            changes.append(name)
        else:
            path = ROOT / name
        if path != out / name:
            shutil.copyfile(path, out / name)
    validate_inventory(out)
    if (out/'release-update.json').exists():
        report=read(out/'release-update.json')
        if not report.get('installed_updates') and 'plugins-lock.json' not in changes:
            changes=[]
        summary('已选系统包更新 '+json.dumps(report.get('installed_updates',{}),ensure_ascii=False))
        if report.get('review_release'):
            summary('新版发行版待独立审核 '+report['review_release'])
    # Firmware releases may carry older lock schemas. Refuse other channels.
    oc=read(out/'plugins-lock.json')['openclash']
    require(re.fullmatch(r'alpha-g[0-9a-f]+',oc['developer']['version'])
            and re.fullmatch(r'https://raw[.]githubusercontent[.]com/vernesong/OpenClash/[0-9a-f]{40}/dev/meta/clash-linux-amd64-v3[.]tar[.]gz',
                             oc['developer']['archive'][0]),'Expected amd64-v3 Alpha')
    require(re.fullmatch(r'https://codeload[.]github[.]com/vernesong/OpenClash/tar[.]gz/[0-9a-f]{40}',oc['source'][0]),
            'Unexpected OpenClash source')
    if (out/'plugins-update.json').exists():
        observed=read(out/'plugins-update.json')
        for k in ('OpenListTeam/OpenList','OpenListTeam/OpenList-OpenWRT','MinimaxFlora/luci-app-adguardhome'):
            summary(k+' '+observed[k]['stable']['tag']+' '+observed[k].get('pending',''))
        lucky=observed['Lucky']
        summary(f"Lucky Beta {lucky.get('beta')} / 正式 {lucky.get('stable')} "+lucky.get('beta_policy',''))
        summary('OpenClash Dev '+observed['openclash-dev']['version']+' '+observed['openclash-dev']['sha'][:10]+
                '，Mihomo '+observed['openclash-developer']['version'])
    summary('更新项目 ' + ', '.join(changes) if changes else '未检测到更新，跳过构建和发布。')
    if changes and not rehearsal and previous == datetime.now(timezone.utc).strftime('%Y年%m月%d日'):
        summary('今日 UTC 日期标签已发布，保留原镜像，更新留到下次检查。')
        changes = []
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
    if subprocess.run(['git','diff','--cached','--quiet'],check=False).returncode==0:
        # A manual production build must tag the exact tested main commit.
        return os.environ['GITHUB_SHA']
    tree = subprocess.check_output(['git', 'write-tree'], text=True).strip()
    identity = ['git', '-c', 'user.name=github-actions[bot]', '-c',
                'user.email=41898282+github-actions[bot]@users.noreply.github.com']
    commit = subprocess.check_output(identity + ['commit-tree', tree, '-p', os.environ['GITHUB_SHA'],
                                    '-m', 'Verified build inputs for ' + tag], text=True).strip()
    subprocess.run(['git', '-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential',
                    'push', 'origin', f'{commit}:refs/tags/{tag}'], check=True)
    return commit


def verify_reboot(report, qcow_sha):
    require(report['qcow2_sha256'] == qcow_sha, 'Different reboot image')
    for index in range(3):
        expected = {'cold': 'pass'}
        if index == 0:
            expected.update({f'warm {n}':'pass' for n in range(1,4)})
        require(report['checks'].get(f'kvm-{index}') == expected, 'KVM boot matrix incomplete')
    require(all(set(row.values()) == {'pass'} for row in report['checks'].values()), 'Boot regression')


REQUIRED_REPORTS = ('pve-backup','SHA256SUMS','migration-diff.md','package-compatibility-audit.md',
          'TEST-REPORT.md','MIGRATION.md','RECOVERY.md','PVE.md','accept.sh','build-info.json','plugins.json','openclash-ui.json','reboot.json',
          'plugins-lock.json','release-lock.json','disk-report.json','rolling.json','history.json')


# Only the complete Lucky lock tested in 51191773310. This also pins the
# publisher key, binary hash, SDK recipe and both translation/UI packages.
APPROVED_LUCKY = "028a6320f782eeef91191764ac799406f4ec029880fc3a024f48e730a1019b01"


def lucky_policy(lock, records, static):
    url=lock['release_url']
    stable=re.fullmatch(r'https://release[.]66666[.]host/v(\d+)[.](\d+)[.](\d+)/',url)
    if stable:
        require(tuple(map(int,stable.groups())) >= (3,10,0), 'Lucky downgrade')
        require(not any('beta' in str(x).lower() for x in (lock,records)), 'Mixed Lucky release')
        return False
    encoded=json.dumps(lock,sort_keys=True,separators=(',',':')).encode()
    require(hashlib.sha256(encoded).hexdigest()==APPROVED_LUCKY,'Unapproved Lucky prerelease')
    require(static['lucky_binary']==lock['binary_sha256'],'Lucky executable mismatch')
    for name,(relative,sha) in lock['apks'].items():
        matches=[v for v in records if v['name']==name]
        require(len(matches)==1 and matches[0]['sha256']==sha and
                matches[0]['provenance']==url+relative and
                relative.endswith('/'+name+'-'+matches[0]['version']+'.apk') and
                matches[0]['arch']==('x86_64' if name=='lucky' else 'noarch'),
                'Expected verified publisher APK: '+name)
    return True


def publish(repo, *, validate_only=False):
    require(validate_only or os.environ['GITHUB_REF'] == 'refs/heads/main', 'Only main may publish')
    folder = Path('firmware-output')
    run = os.environ['GITHUB_RUN_ID']
    info = read(folder / 'build-info.json')
    trace = read(folder / 'provenance.json')
    version = info['release']
    require(re.fullmatch(r'25\.12\.\d+', version), 'Unapproved release series')
    image, = folder.glob('*-squashfs-combined-efi.img.gz')
    require(image.name == f'immortalwrt-{version}-x86-64-generic-squashfs-combined-efi.img.gz', 'Wrong target')
    sha = digest(image)
    require(trace['run'] == run and trace['images']['raw_image'] == sha, 'Image provenance mismatch')
    require(info['commit'] == trace['firmware_commit'], 'Build commit mismatch')
    require(info['commit'] == os.environ['GITHUB_SHA'], 'Incorrect workflow commit')
    for name in ('qemu-results.json', 'reference-upgrade.json'):
        report = read(folder / name)
        require(set(report['checks'].values()) == {'pass'}, name)
    require(report['target_sha256'] == sha, 'Upgrade tested a different image')
    rolling=read(folder/'rolling.json')
    require(rolling['target']==sha and set(rolling['cases'])=={'1','8','24','32','58','60','128','256','0'}, 'Rolling coverage')
    for size,checks in rolling['cases'].items():
        require(set(checks.values())=={'pass'} and ('upgrade' if size!='0' else 'SQLite') in checks,'Rolling upgrade '+size)
    history=read(folder/'history.json')
    require(history['target']==sha and history['cases']['release-new']['restored']=='pass','Missing release upgrade')
    current=json.loads(gh('api',f'repos/{repo}/releases/latest'))
    require(any(a['id']==history['sources']['release'][0] and a['digest']=='sha256:'+history['sources']['release'][1]
                for a in current['assets']), 'Release changed after test')
    ui=read(folder/'openclash-ui.json')
    require(ui['image']==sha and ui['files'] and ui['native'] is True,'OpenClash upstream UI')
    delta = read(folder / 'migration-diff.json')
    for key in ('missing_required','unexpected_explicit_removals','downgraded'):
        require(not delta[key], 'Review required: ' + key)
    static = read(folder / 'pve-static.json')
    zh=read(folder/'luci-zh.json')
    require(zh['qcow2']==trace['images']['qemu_image'] and zh['checks'].get('Chinese views')=='pass'
                and set(zh['checks'].values())=={'pass'},'Missing Chinese view evidence')
    require(static['img_sha256'] == sha and not static['uncovered'], 'PVE audit mismatch')
    review = read(folder / 'pve-diff.json')
    import firmware_plugins as fw
    require(set(review['added']) == fw.EXTRAS and not review['missing'] and not review['returned'], 'Review PVE package changes')
    lucky=read(folder/'plugins-lock.json')['lucky']
    inputs=read(folder/'lucky-inputs.json')
    beta=lucky_policy(lucky,inputs,static)
    if not beta and 'binary_sha256' in lucky:
        require(static['lucky_binary']==lucky['binary_sha256'],'Lucky executable mismatch')
        for name,(relative,sha) in lucky['apks'].items():
            matches=[v for v in inputs if v['name']==name]
            require(len(matches)==1 and matches[0]['sha256']==sha and
                    matches[0]['provenance']==lucky['release_url']+relative,'Lucky stable publisher mismatch')
    validate_inventory(folder)
    qcow = folder / (image.name.removesuffix('.img.gz') + '.qcow2')
    require(qcow.name == info['qemu_image'] and digest(qcow) == trace['images']['qemu_image'],
            'QCOW2 provenance mismatch')
    verify_reboot(read(folder/'reboot.json'), trace['images']['qemu_image'])
    require(sum('LuCI SHA256 and keep' in row for row in rolling['cases'].values())>=2,
            'Native browser upgrades incomplete')
    require(static.get('efi_bytes')==512<<20 and static.get('efi_free_bytes',0)>=480<<20,
            'Boot volume not verified')
    manifest, = folder.glob('*.manifest')
    assets = [image, qcow]
    # Validate the complete Actions archive, but publish only the two images.
    required = assets + [manifest] + [folder/name for name in REQUIRED_REPORTS]
    require(all(p.is_file() and p.stat().st_size for p in required),'Actions archive incomplete')
    completed = (folder / 'build-completed-at.txt').read_text().strip()
    title, notes = release_notes(info, completed)
    notes += (f'\n[构建记录、验收报告与 SHA256SUMS（Actions 保留 30 天）](https://github.com/{repo}/actions/runs/{run}) · `{info["commit"]}`\n\n'
              '1. 新装使用 QCOW2 或 IMG.GZ。保留 PVE EFI Disk。\n'
              '2. 旧布局按 MIGRATION.md 在克隆机使用一次性助手。\n'
              '3. Phase 4.2 保留 VirtIO0 迁移盘，确认恢复及事务完成、正常关机后才可分离。保留 SATA0 和 EFI Disk。\n'
              '4. 新布局下使用 LuCI 上传已核对 SHA256 的 IMG.GZ，保留配置。升级前做完整快照。\n')
    if beta:
        notes+='\n**Lucky 3.10.0 Beta**（3.10.0-r1）为单独审核的官方签名包。其他预发布版本不在授权范围内。\n'
    notes+=f'\nIMG.GZ SHA256 `{sha}`\n\nQCOW2 SHA256 `{digest(qcow)}`\n'
    tag = title
    # An existing date is never force-pushed or overwritten.
    if validate_only:
        summary('通过发布前检查，未写入标签或发布附件。')
        return
    commit = tag_inputs(folder, tag)
    if commit == os.environ['GITHUB_SHA']:
        subprocess.run(['git','-c','credential.helper=','-c','credential.helper=!gh auth git-credential',
                        'push','origin',f'{commit}:refs/tags/{tag}'],check=True)
    gh('release','create',tag,'--repo',repo,'--verify-tag','--draft',
       '--title',title,'--notes',notes)
    for path in assets:
        gh('release','upload',tag,path,'--repo',repo)
    draft = json.loads(gh('release','view',tag,'--repo',repo,'--json','apiUrl'))
    uploaded = json.loads(gh('api', draft['apiUrl']))
    require({a['name']:a['digest'] for a in uploaded['assets']} ==
            {p.name:'sha256:' + digest(p) for p in assets}, 'Draft image verification failed')
    gh('release','edit',tag,'--repo',repo,'--draft=false','--latest')
    published = json.loads(gh('api', f'repos/{repo}/releases/tags/{quote(tag)}'))
    hashes = {a['name']: a['digest'] for a in published['assets']}
    for path in assets:
        require(hashes.get(path.name) == 'sha256:' + digest(path), 'Published digest mismatch: ' + path.name)
    require(published['tag_name'] == published['name'] == tag, 'Unexpected release date')
    require(sorted(hashes) == sorted(p.name for p in assets), 'Unexpected assets')
    summary('已发布并核对附件摘要 ' + published['html_url'])
    if 'GITHUB_OUTPUT' in os.environ and commit != os.environ['GITHUB_SHA']:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
            print('verified_commit=' + str(commit), file=stream)


if __name__ == '__main__':
    repo = os.environ['GITHUB_REPOSITORY']
    if sys.argv[1] == 'weekly':
        discover(repo,rehearsal=os.getenv('MODE')=='verify')
    elif sys.argv[1]=='validate':
        publish(repo,validate_only=True)
    else:
        require(sys.argv[1] == 'publish', 'Unknown action')
        publish(repo)
