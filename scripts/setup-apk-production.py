"""Run only on the repository owner's trusted workstation. Never in CI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp

REPO='Jonekadsen/OpenWRT_x86_x64'
ENV='apk-production'
BASE=f'repos/{REPO}'
PROD=f'{BASE}/environments/{ENV}'
KEY='APK_SIGNING_KEY'
FP='APK_PUBLIC_SHA256'

def api(path, **payload):
    args=['gh','api',path]
    if payload:
        args+=['--method','POST','--input','-']
    return json.loads(sp.check_output(args,input=json.dumps(payload).encode() if payload else None))

def require(condition,message):
    if not condition:
        raise SystemExit(message)

def setup(folder):
    os.umask(0o077)
    require(not os.getenv('CI') and not os.getenv('GITHUB_ACTIONS'),'禁止在 CI 生成生产密钥')
    repo=api(BASE)
    require(repo['default_branch']=='main' and repo['permissions']['admin'],'请使用仓库管理员身份')
    require(api(BASE+'/branches/main')['protected'],'请先保护 main')
    if not repo['has_pages']:
        api(BASE+'/pages',build_type='workflow')
    require(api(BASE+'/pages')['build_type']=='workflow','请将 Pages Source 设为 GitHub Actions')
    envs=api(BASE+'/environments?per_page=100')
    require(envs['total_count']==len(envs['environments']),'请检查环境分页')
    if ENV not in [e['name'] for e in envs['environments']]:
        sp.run(['gh','api','--method','PUT',PROD,'--input','-'],
            input=b'{"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}',
            stdout=sp.DEVNULL,check=True)
        api(PROD+'/deployment-branch-policies',name='main',type='branch')
    policy=api(PROD)['deployment_branch_policy']
    require(policy and policy['custom_branch_policies'],'只允许 main 分支访问 apk-production')
    rules=api(PROD+'/deployment-branch-policies')
    require(rules['total_count']==1 and [(r['name'],r['type']) for r in rules['branch_policies']]==[('main','branch')],
            '请设置 Selected branches and tags，仅 Branch main')
    def entries(kind):
        result=api(PROD+'/'+kind+'?per_page=100')
        require(result['total_count']==len(result[kind]),'请检查分页')
        return {r['name']:r for r in result[kind]}
    secrets=entries('secrets')
    variables=entries('variables')
    require(KEY not in secrets,'已存在签名密钥，拒绝覆盖。请保留原有备份')
    require(not folder.is_symlink() and not any((p/'.git').is_file() or (p/'.git'/'HEAD').exists() for p in [folder,*folder.parents]),'禁止在仓库中保存私钥')
    folder.mkdir(mode=0o700,exist_ok=True)
    require(folder.stat().st_uid==os.getuid() and not folder.stat().st_mode&0o077,'密钥目录需为本人所有且权限 0700')
    private=folder/'private.pem'
    if not private.exists():
        require(FP not in variables,'指纹已存在，先恢复对应私钥')
        with private.open('xb') as out:
            sp.run(['openssl','ecparam','-name','prime256v1','-genkey','-noout'],stdout=out,check=True)
    require(private.is_file() and not private.is_symlink() and private.stat().st_uid==os.getuid()
            and not private.stat().st_mode&0o077,'私钥权限错误')
    pub=sp.check_output(['openssl','pkey','-in',private,'-pubout'])
    fingerprint=hashlib.sha256(pub).hexdigest()
    public=folder/'pve-feed.pem'
    if not public.exists():
        with public.open('xb') as out:
            out.write(pub)
    require(public.read_bytes()==pub,'本地公钥不匹配')
    opts=['--repo',REPO,'--env',ENV]
    if FP not in variables:
        sp.run(['gh','variable','set',FP,*opts,'--body',fingerprint],check=True)
    require(entries('variables')[FP]['value']==fingerprint,'环境指纹不匹配')
    with private.open('rb') as stream:
        sp.run(['gh','secret','set',KEY,*opts],stdin=stream,check=True)
    require(KEY in entries('secrets'),'未确认密钥已存入环境')
    print('已登记公钥 SHA256',fingerprint)
    print('请立即加密离线备份目录',folder)

if __name__=='__main__':
    setup(Path.home().resolve()/'.immortalwrt-apk-production')
