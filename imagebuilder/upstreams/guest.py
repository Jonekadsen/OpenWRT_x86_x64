"""Run only on a disposable overlay of the public Phase 4.3 image."""
from pathlib import Path
import sys, importlib, json, shutil, tarfile, re
from candidate import b, NAMES
from fixture import database
from playwright.sync_api import sync_playwright

q=importlib.import_module('qemu-smoke')
work=Path(sys.argv[1]).resolve()
out=work/'reports'
sha='5e7b71659cad8acd7f0f0028a4465b594528c08d16c182bf1addf30b0789016e'
base=b.download('https://github.com/Jonekadsen/OpenWRT_x86_x64/releases/download/2026%E5%B9%B412%E6%9C%8823%E6%97%A5/immortalwrt-25.12.2-x86-64-generic-squashfs-combined-efi.qcow2',work/'base.qcow2',sha)
payload=work/'payload.tar'
from candidate import here
out.mkdir(exist_ok=True)
pkg=work/'packages'
b.run('sha256sum','-c','SHA256SUMS',cwd=pkg)
old='luci-app-adguardhome-26.298.29275~c84adb9.apk'
b.download(b.BASE+'/packages/x86_64/luci/'+old,work/old)
name,digest=b.RELEASE['imagebuilder']
b.unpack(b.download(b.TARGET_URL+'/'+name,work/name,digest),work/'ib')
apk=work/'ib/staging_dir/host/bin/apk'
index=b.download(b.BASE+'/packages/x86_64/luci/packages.adb',work/'packages.adb')
b.run(apk,'--keys-dir',work/'ib/keys','verify',index)
(work/'repo').write_text(str(index)+'\n')
(work/'verified').mkdir()
b.run(apk,'--arch','x86_64','--keys-dir',work/'ib/keys','--no-network','--repositories-file',work/'repo',
      'fetch','-o',work/'verified','luci-app-adguardhome')
assert b.checksum(work/'verified'/old)==b.checksum(work/old)
b.run('openssl','ecparam','-name','prime256v1','-genkey','-noout','-out',work/'ui.key')
b.run('openssl','pkey','-in',work/'ui.key','-pubout','-out',work/'ui.pem')
ui=work/'ui'
shutil.copytree(here/'ui',ui)
refs=ui/'usr/share/upstream'
refs.mkdir()
report=json.loads((work/'detection/status.json').read_text())
for row in report['rows']:
    key={'luci-app-openlist':'bundle','luci-app-adguardhome':'agh','mihomo':'alpha','luci-app-openclash':'openclash'}.get(row['name'],row['name'])
    if key in ('openlist','bundle','lucky','openclash','alpha','agh','adguardhome','netdata') and not (refs/key).exists():
        (refs/key).write_text(row['target'])
b.run(apk,'mkpkg','--sign-key',work/'ui.key','-I','name:luci-app-upstream','-I','arch:noarch',
      '-I','version:1.0.0-r1','-I','depends:luci-base rpcd curl jsonfilter','-F',ui,'-o',out/'luci-app-upstream-1.0.0-r1.apk')
shutil.copy(work/'ui.pem',out)
url,digest=b.PLUGINS['openclash']['developer']['archive']
alpha=b.download(url,work/'alpha.tgz',digest)
with tarfile.open(payload,'w') as t:
    t.add(alpha,arcname='alpha.tgz')
    t.add(pkg,arcname='packages')
    t.add(index,arcname='packages.adb')
    t.add(work/old,arcname=old)
    t.add(out/'ui.pem',arcname='ui.pem')
    t.add(out/'luci-app-upstream-1.0.0-r1.apk',arcname='ui.apk')

def browser(stage):
    with sync_playwright() as pw:
        chrome=pw.chromium.launch(executable_path=shutil.which('google-chrome'),headless=True)
        page=chrome.new_page(locale='zh-CN',viewport={'width':1510,'height':1020})
        page.set_default_timeout(45000)
        errors=[]
        page.on('pageerror',lambda exc: errors.append(str(exc)))
        url='http://127.0.0.1:18081/cgi-bin/luci/admin/'
        try:
            page.goto(url+'system/upstream')
            login=page.locator('input[name=luci_password]')
            login.fill('test-vm-only-43')
            login.press('Enter')
            page.get_by_text('检查上游',exact=True).wait_for()
            page.screenshot(path=str(out/(stage+'.png')),full_page=True)
            if stage in ('install','rollback'):
                page.get_by_text('安装增强版' if stage=='install' else '回滚界面',exact=True).click()
                page.get_by_text('确认执行',exact=True).click()
                page.get_by_text('已提交',exact=False).first.wait_for()
            if stage=='updated':
                page.goto(url+'services/adguardhome')
                page.get_by_text(re.compile('未在?运行')).first.wait_for()
                page.get_by_text('工作目录',exact=True).first.wait_for()
                assert '默认账号' not in page.locator('body').inner_text()
            if errors: raise ValueError(errors)
        finally:
            page.screenshot(path=str(out/'luci.png'))
            chrome.close()

def exercise(c,r):
    q.boot(c)
    def check(label,cmd):
        q.check(c,r,label,cmd)
        if r[label]!='pass': raise ValueError(label)
    check('ready','for n in $(seq 1 50); do pidof dnsmasq && pidof uhttpd && pidof lucky && exit 0; sleep 1; done; exit 1')
    check('payload','tar xf /dev/vdb -C /tmp && cd /tmp/packages && sha256sum -c SHA256SUMS && cp test.pem /etc/apk/keys/standalone.pem && cp lucky.pem /etc/apk/keys/official-lucky.pem && cp /tmp/ui.pem /etc/apk/keys/ && touch /tmp/only && apk --repositories-file /tmp/only add /tmp/ui.apk && apk --repositories-file /tmp/only add luci-app-upstream')
    check('Alpha probe','mkdir /tmp/probe && tar xzf /tmp/alpha.tgz -C /tmp/probe clash && /tmp/probe/clash -v | grep -F "' + b.PLUGINS['openclash']['developer']['version']+' linux amd64"')
    check('stage','mkdir -m 700 /etc/upstream-approved && cd /etc/upstream-approved && cp /tmp/packages/*adguardhome*.apk /tmp/luci-app-adguardhome*.apk /tmp/packages.adb . && echo adguardhome-ui-1.1.3-r2 >plan && sha256sum *.apk packages.adb >SHA256SUMS')
    check('Lucky initial include', 'for i in $(seq 1 60); do test "$(uci -q get firewall.LUCKY_go.enabled)" = 1 && test -s /var/etc/LUCKY.include && exit 0; sleep 1; done; exit 1')
    check('before','! pidof AdGuardHome && sha256sum /etc/config/dhcp /etc/config/firewall /etc/config/adguardhome >/tmp/before && /etc/init.d/openlist stop && mkdir -p /etc/openlist')
    check('firewall baseline','cp -p /etc/config/firewall /tmp/fw.initial && uci show firewall >/tmp/fw.uci')
    data=database()
    for i in range(0,len(data),320):
        check('chunk'+str(i),'echo '+data[i:i+320]+' >>/tmp/sql')
    check('fixture','base64 -d /tmp/sql | gzip -dc >/etc/openlist/data.db && sha256sum /etc/openlist/data.db >/tmp/db.sha')
    check('lucky fixture','mkdir -p /etc/config/lucky.daji && echo synthetic >/etc/config/lucky.daji/upstream-sentinel && sha256sum /etc/config/lucky.daji/upstream-sentinel /etc/config/lucky >/tmp/lucky.sha')
    check('preserve user core', 'mkdir /tmp/recovery && cp -a /etc/openclash /tmp/recovery/ && cp -a /etc/config/openclash /tmp/recovery/config.uci && sha256sum /etc/openclash/core/clash_meta >/tmp/core.sha')
    check('native','apk info -e netdata=1.38.1-r4 && sha256sum /usr/bin/lucky /usr/bin/AdGuardHome >/tmp/native')
    check('ui login',r"printf 'test-vm-only-43\ntest-vm-only-43\n' | passwd root && uci set luci.main.lang=zh_cn && uci commit luci && /etc/init.d/rpcd restart && sleep 3 && ubus call upstream status")
    def action(stage):
        browser(stage)
        check(stage,'for i in $(seq 1 25); do test ! -d /tmp/upstream-status/busy && break; sleep 1; done; cat /tmp/upstream-status/detail; tail -1 /tmp/upstream-status/log | grep "'+stage+' 成功"')
    check('reject invalid package','cd /etc/upstream-approved && cp upstream-set-adguardhome-1.1.3-r2.apk /tmp/good && echo x >>upstream-set-adguardhome-1.1.3-r2.apk && ! /usr/libexec/upstream-transaction install && apk info -e luci-app-adguardhome && mv /tmp/good upstream-set-adguardhome-1.1.3-r2.apk && sha256sum -c SHA256SUMS')
    action('install')
    check('enhanced','apk info -e upstream-set-adguardhome && sha256sum -c /tmp/before && ! pidof AdGuardHome')
    action('rollback')
    check('original','apk info -e luci-app-adguardhome && ! apk info -e upstream-set-adguardhome && sha256sum -c /tmp/before && ! pidof AdGuardHome')
    check('reinstall','/usr/libexec/upstream-transaction install')
    for names,target in [(['openlist','luci-app-openlist','luci-i18n-openlist-zh-cn'],'set-openlist'),
                         (['luci-app-lucky','luci-i18n-lucky-zh-cn'],'set-lucky'),
                         (['luci-app-openclash'],'luci-app-openclash')]:
        cmd="sed -i -E '/^("+'|'.join(names)+")([=<>@~]|$)/d' /etc/apk/world"
        args=' '.join('upstream-'+n+'-[0-9]*.apk' for n in names+([target] if target not in names else []))
        check(names[0],cmd+" && cd /tmp/packages && apk --repositories-file /tmp/only add "+args)
        deps=' '.join('upstream-'+n for n in names)
        cmd='apk --repositories-file /tmp/only add '+deps
        if target not in names:
            cmd+=' upstream-'+target+' && apk --repositories-file /tmp/only del '+deps
        check('normalize '+target,cmd+' && grep -qx upstream-'+target+' /etc/apk/world')
        if names[0]!='luci-app-openclash':
            check('firewall after '+names[0], 'test "$(sha256sum </tmp/fw.initial)" = "$(sha256sum </etc/config/firewall)" || { uci show firewall; cat /tmp/fw.uci; exit 1; }')
    # Legacy OpenClash postrm deletes its include and new uci-defaults
    # recreates it. Only restore the snapshot if all unrelated entries match.
    check('firewall guard', r'''uci show firewall >/tmp/fw.after; for f in /tmp/fw.uci /tmp/fw.after; do grep -v '^firewall[.]openclash[.=]' "$f" >"$f.other"; done; cat /tmp/fw.uci /tmp/fw.after; test "$(sha256sum </tmp/fw.uci.other)" = "$(sha256sum </tmp/fw.after.other)"''')
    check('firewall restore','if ! test "$(sha256sum </tmp/fw.initial)" = "$(sha256sum </etc/config/firewall)"; then cp -p /tmp/fw.initial /etc/config/firewall && fw4 check && /etc/init.d/firewall reload; fi')
    check('restore standalone core','mkdir -p /etc/openclash && cp -a /tmp/recovery/openclash/. /etc/openclash/ && cp -a /tmp/recovery/config.uci /etc/config/openclash && sha256sum -c /tmp/core.sha')
    check('data','sha256sum -c /tmp/db.sha && sha256sum -c /tmp/before && ! pidof AdGuardHome && pidof dnsmasq && nslookup localhost 10.10.10.2 | grep 127.0.0.1')
    check('core preserved','test -x /etc/openclash/core/clash_meta && sh -n /etc/init.d/openclash')
    check('services','/etc/init.d/netdata restart && /etc/init.d/lucky restart && uci set openlist.@openlist[0].enabled=1 && /etc/init.d/openlist restart')
    check('openlist','for i in $(seq 1 40); do pidof netdata && pidof lucky && wget -q -T 1 -O /dev/null http://127.0.0.1:5244/ && exit 0; sleep 1; done; exit 1')
    check('sqlite',"""test "$(sqlite3 /etc/openlist/data.db 'pragma integrity_check;select count(*) from x_users where id=81;select count(*) from x_storages where id in (81,82);')" = "$(printf 'ok\\n1\\n2')" """)
    check('native after','sha256sum -c /tmp/lucky.sha && sha256sum -c /tmp/native && apk --repositories-file /tmp/only add lucky && grep -qx lucky /etc/apk/world && ! grep -E "^upstream-.*[=<>]" /etc/apk/world')
    check('reload','rm -f /tmp/luci-indexcache*; /etc/init.d/rpcd restart && sleep 3')
    browser('updated')
    r['LuCI']='pass'
    check('after update','sha256sum -c /tmp/before && pidof dnsmasq && pidof lucky && pidof netdata && ! pidof AdGuardHome && nslookup localhost 10.10.10.2 | grep 127.0.0.1')
    # sysupgrade selects changed conffiles. Mark the synthetic configs so
    # that a factory-identical file is not mistaken for user data.
    check('backup inventory', 'for f in lucky openclash openlist adguardhome; do test -s /etc/config/$f && echo "# feed fixture" >>/etc/config/$f || exit 1; done; sysupgrade -l >/tmp/keep || exit 1; for p in /etc/openlist/data.db /etc/config/lucky /etc/config/openclash /etc/config/openlist /etc/config/adguardhome; do grep -Fxq "$p" /tmp/keep || exit 1; done')
    check('offline backup','/etc/init.d/openlist stop && /etc/init.d/lucky stop && sleep 2 && ! pidof openlist && ! pidof lucky && sysupgrade -b /tmp/upgrade.tgz && mkdir /tmp/restore && tar xzf /tmp/upgrade.tgz -C /tmp/restore')
    check('restored copies', '''cd /tmp/restore && cmp etc/config/lucky.daji/upstream-sentinel /etc/config/lucky.daji/upstream-sentinel && cmp etc/config/openclash /etc/config/openclash && cmp etc/config/adguardhome /etc/config/adguardhome && sqlite3 etc/openlist/data.db 'pragma integrity_check;' | grep -x ok''')
    c.sendline('poweroff')
    c.expect(q.pexpect.EOF,timeout=120)
    r['shutdown']='pass'
log=out/'kvm.log'
results=q.run_guest(base,log,Path('/usr/share/OVMF'),exercise,accelerator='kvm',payload=payload,browser_port=18081)
(out/'guest.json').write_text(json.dumps({'base':sha,'packages':b.checksum(pkg/'SHA256SUMS'),'checks':results},indent=2))
if re.search('METASYNC.*segfault',log.read_text(errors='replace')) or results.get('shutdown')!='pass' or set(results.values())!={'pass'}:
    print(results)
    raise SystemExit('Guest regression failed')
