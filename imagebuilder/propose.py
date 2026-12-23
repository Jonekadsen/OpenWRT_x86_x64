"""Propose exactly the verified lock tree. No build or release permission in this process."""
import hashlib
import json
import os
import re
import subprocess

from weekly import LOCKS, gh, require


def propose(repo, commit):
    require(re.fullmatch('[0-9a-f]{40}', commit), 'Invalid verified commit')
    require(os.environ['GITHUB_REF'] == 'refs/heads/main', 'Main only')
    changed = subprocess.check_output(['git', 'diff', '--name-only', 'HEAD', commit], text=True).splitlines()
    require(set(changed) <= {'imagebuilder/'+n for n in LOCKS}, 'Only lock changes allowed')
    if not changed:
        return '锁与 main 一致，跳过 PR'
    owner = repo.split('/')[0]
    fingerprint = hashlib.sha256()
    for name in LOCKS:
        fingerprint.update(subprocess.check_output(['git','show',commit+':imagebuilder/'+name]))
    branch = 'automation/pve-'+fingerprint.hexdigest()[:20]
    def query():
        return json.loads(gh('api', f'repos/{repo}/pulls?head={owner}:{branch}&base=main&state=open'))
    expected = subprocess.check_output(['git','rev-parse',commit+'^{tree}'], text=True).strip()
    existing = json.loads(gh('api', f'repos/{repo}/git/matching-refs/heads/{branch}'))
    ref = next((r for r in existing if r['ref'] == 'refs/heads/'+branch), None)
    if ref:
        sha = ref['object']['sha']
        actual = json.loads(gh('api',f'repos/{repo}/git/commits/{sha}'))['tree']['sha']
        require(actual == expected, 'Existing proposal changed, review required')
    else:
        gh('api','-X','POST',f'repos/{repo}/git/refs','-f','ref=refs/heads/'+branch,'-f','sha='+commit)
    opened = query()
    if opened:
        return opened[0]['html_url']
    run = os.environ['GITHUB_RUN_ID']
    body = (f'已通过[完整构建、QEMU 与升级检查](https://github.com/{repo}/actions/runs/{run})。'
            '本提案只同步已验证锁文件，需人工审核。\n\n'+
            '\n'.join('- `'+path+'`' for path in changed))
    return json.loads(gh('api','-X','POST',f'repos/{repo}/pulls','-f','base=main','-f','head='+branch,
                         '-f','title=同步 PVE 已验证依赖 '+branch[-10:],'-f','body='+body))['html_url']


if __name__ == '__main__':
    print(propose(os.environ['GITHUB_REPOSITORY'],os.environ['VERIFIED_COMMIT']))
