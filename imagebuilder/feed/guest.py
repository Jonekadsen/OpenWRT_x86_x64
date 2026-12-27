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
# A prior suite revision is a fixture only, never uploaded into the real feed.
fixture=work/'prior'
fixture.mkdir()
apk=work/'ib/staging_dir/host/bin/apk'
key=work/'prior.key'
b.run('openssl','ecparam','-name','prime256v1','-genkey','-noout','-out',key)
b.run('openssl','pkey','-in',key,'-pubout','-out',fixture/'prior.pem')
(work/'empty').mkdir()
b.run(apk,'mkpkg','--sign-key',key,'-I','name:pve-set-openlist','-I','arch:noarch',
      '-I','version:4.2.10-r0','-I','depends:pve-openlist pve-luci-app-openlist pve-luci-i18n-openlist-zh-cn',
      '-F',work/'empty','-o',fixture/'pve-set-openlist-4.2.10-r0.apk')
b.run(apk,'--keys-dir',fixture,'mkndx','--sign-key',key,'-o',fixture/'packages.adb',fixture/'pve-set-openlist-4.2.10-r0.apk')
key.unlink()
with tarfile.open(payload,'w') as t:
    # Restricted slirp has no internet. Include all seven signed distribution
    # indexes and the real dependency cache alongside the test repository.
    t.add(work/'mirror',arcname='mirror')
    t.add(fixture,arcname='prior')
    t.add(work/'feed',arcname='feed')

def browser():
    with sync_playwright() as pw:
        chrome=pw.chromium.launch(executable_path=shutil.which('google-chrome'),headless=True)
        page=chrome.new_page()
        page.set_default_timeout(45000)
        errors=[]
        page.on('pageerror',lambda exc: errors.append(str(exc)))
        url='http://127.0.0.1:18081/cgi-bin/luci/admin/'
        try:
            page.goto(url+'system/package-manager')
            login=page.locator('input[name=luci_password]')
            login.fill('test-vm-only-43')
            login.press('Enter')
            page.locator('li[data-mode=installed]').click()
            page.locator('input[name=filter]').first.fill('pve-luci-app-openlist')
            page.locator('input[name=filter]').first.press('Enter')
            page.get_by_text('pve-luci-app-openlist',exact=True).first.wait_for()
            page.locator('li[data-mode=updates]').click()
            page.locator('input[name=filter]').fill('pve-set-openlist')
            page.get_by_text('pve-set-openlist',exact=True).first.wait_for()
            page.screenshot(path=str(out/'upgrade-visible.png'))
            page.locator('[data-action=upgrade][data-package=pve-set-openlist]').click()
            for item in ('overwrite','i18ninstall'):
                box=page.locator('input[name='+item+']')
                if box.count() and box.is_checked(): box.uncheck()
            page.locator('[data-command=upgrade][data-package=pve-set-openlist]').click()
            page.locator('#modal_overlay .button-row').first.wait_for()
            page.screenshot(path=str(out/'upgrade-completed.png'))
            if 'failed with code' in page.locator('#modal_overlay').inner_text():
                raise ValueError(page.locator('#modal_overlay').inner_text())
            page.goto(url+'services/adguardhome')
            page.get_by_text('NOT RUNNING',exact=False).first.wait_for()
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
    check('payload','tar xf /dev/vdb -C /tmp && cd /tmp/feed && sha256sum -c SHA256SUMS && cp test.pem /etc/apk/keys/feed-test.pem && echo /tmp/feed/packages.adb >/tmp/only')
    check('index','apk --repositories-file /tmp/only update && apk --repositories-file /tmp/only list pve-openlist | grep pve-openlist')
    check('fixture repo','cp /tmp/prior/prior.pem /etc/apk/keys/ && echo /tmp/prior/packages.adb >>/tmp/only && cp /tmp/only /etc/apk/repositories.d/customfeeds.list')
    check('Lucky initial include', 'for i in $(seq 1 60); do test "$(uci -q get firewall.LUCKY_go.enabled)" = 1 && test -s /var/etc/LUCKY.include && exit 0; sleep 1; done; exit 1')
    check('distribution indexes','find /tmp/mirror -name packages.adb | sort >/etc/apk/repositories.d/distfeeds.list && test "$(wc -l </etc/apk/repositories.d/distfeeds.list)" = 7 && apk update')
    check('before','! pidof AdGuardHome && sha256sum /etc/config/dhcp /etc/config/firewall /etc/config/adguardhome >/tmp/before && /etc/init.d/openlist stop && mkdir -p /etc/openlist')
    check('firewall baseline','cp -p /etc/config/firewall /tmp/fw.initial && uci show firewall >/tmp/fw.uci')
    data=database()
    for i in range(0,len(data),320):
        check('chunk'+str(i),'echo '+data[i:i+320]+' >>/tmp/sql')
    check('fixture','base64 -d /tmp/sql | gzip -dc >/etc/openlist/data.db && sha256sum /etc/openlist/data.db >/tmp/db.sha')
    check('preserve user core', 'mkdir /tmp/recovery && cp -a /etc/openclash /tmp/recovery/ && cp -a /etc/config/openclash /tmp/recovery/config.uci && sha256sum /etc/openclash/core/clash_meta >/tmp/core.sha')
    # Change only the disposable VM's world. A failed test discards the overlay.
    for names in [['luci-app-adguardhome'],['openlist','luci-app-openlist','luci-i18n-openlist-zh-cn'],
                  ['lucky','luci-app-lucky','luci-i18n-lucky-zh-cn'],['netdata'],['luci-app-openclash']]:
        cmd="sed -i -E '/^("+'|'.join(names)+")([=<>@~]|$)/d' /etc/apk/world"
        target={'openlist':'set-openlist=4.2.10-r0','lucky':'set-lucky','luci-app-adguardhome':'set-adguardhome'}.get(names[0],names[0])
        cmd+=" && apk --repositories-file /tmp/only add pve-"+target
        check(names[0],cmd)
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
    check('fixture unpin', r'''sed -i 's/^pve-set-openlist=4.2.10-r0$/pve-set-openlist/' /etc/apk/world && grep -qx pve-set-openlist /etc/apk/world && apk info -e pve-set-openlist=4.2.10-r0 && apk list --upgradable | grep pve-set-openlist''')
    check('ui login',r"printf 'test-vm-only-43\ntest-vm-only-43\n' | passwd root && uci set luci.main.lang=en && uci commit luci && /etc/init.d/rpcd restart")
    browser()
    r['LuCI']='pass'
    check('targeted suite update', 'grep -qx pve-set-openlist /etc/apk/world && apk info -e pve-set-openlist=4.2.10-r1 && pidof openlist && sqlite3 /etc/openlist/data.db "pragma integrity_check" | grep -x ok')
    check('after update','sha256sum -c /tmp/before && pidof dnsmasq && pidof lucky && pidof netdata && ! pidof AdGuardHome && nslookup localhost 10.10.10.2 | grep 127.0.0.1')
    # sysupgrade selects changed conffiles. Mark the synthetic configs so
    # that a factory-identical file is not mistaken for user data.
    check('backup inventory', 'for f in lucky openclash openlist adguardhome; do test -s /etc/config/$f && echo "# feed fixture" >>/etc/config/$f || exit 1; done; sysupgrade -l >/tmp/keep && grep -E "openlist|lucky|openclash|adguardhome" /tmp/keep; for p in /etc/openlist/data.db /etc/config/lucky /etc/config/openclash /etc/config/openlist /etc/config/adguardhome; do grep -Fxq "$p" /tmp/keep || exit 1; done')
    check('backup inventory','sysupgrade -l >/tmp/keep && grep -qx "etc/openlist/data.db" /tmp/keep && grep -q "etc/config/openclash$" /tmp/keep && grep -q "etc/config/lucky$" /tmp/keep')
    c.sendline('poweroff')
    c.expect(q.pexpect.EOF,timeout=120)
    r['shutdown']='pass'
log=out/'kvm.log'
results=q.run_guest(base,log,Path('/usr/share/OVMF'),exercise,accelerator='kvm',payload=payload,browser_port=18081)
(out/'guest.json').write_text(json.dumps({'base':sha,'feed':b.checksum(work/'feed/packages.adb'),'checks':results},indent=2))
if re.search('METASYNC.*segfault',log.read_text(errors='replace')) or results.get('shutdown')!='pass' or set(results.values())!={'pass'}:
    print(results)
    raise SystemExit('Guest regression failed')
