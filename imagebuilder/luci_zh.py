"""Render the two installed views on a disposable overlay, without adding APKs."""
from pathlib import Path
import sys, importlib, shutil, json, re
from playwright.sync_api import sync_playwright
from build import checksum, fail_unless

q=importlib.import_module('qemu-smoke')
folder=Path(sys.argv[1]).resolve()
image,=folder.glob('*.qcow2')

def exercise(c,r):
    q.boot(c)
    q.check(c,r,'ready','for n in $(seq 1 50); do pidof uhttpd && pidof dnsmasq && ip addr show br-lan | grep 10.10.10.2/24 && exit 0; sleep 1; done; exit 1')
    q.check(c,r,'locale',r"printf 'test-vm-only-43\ntest-vm-only-43\n' | passwd root && uci set luci.main.lang=zh_cn && uci commit luci && /etc/init.d/rpcd restart && sleep 3 && ubus call upstream status")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('google-chrome'),headless=True)
        page=browser.new_page(locale='zh-CN',viewport={'width':1540,'height':970})
        errors=[]
        page.on('pageerror',lambda exc: errors.append(str(exc)))
        base='http://127.0.0.1:18081/cgi-bin/luci/admin/'
        page.goto(base+'system/upstream')
        login=page.locator('input[name=luci_password]')
        login.fill('test-vm-only-43')
        login.press('Enter')
        page.get_by_text('检查上游',exact=True).wait_for()
        page.screenshot(path=str(folder/'luci-zh-upstream.png'),full_page=True)
        page.goto(base+'services/adguardhome')
        page.locator('#AdGuardHome_status strong').wait_for()
        page.locator('input[type=checkbox]').first.wait_for(state='attached')
        page.screenshot(path=str(folder/'luci-zh-adguardhome.png'),full_page=True)
        status=page.locator('#AdGuardHome_status strong').inner_text()
        print(status,errors)
        fail_unless(not errors and re.search('[一-龥]',status),'Chinese status missing or JS failed')
        r['Chinese views']='pass'
        browser.close()
    c.sendline('poweroff')
    c.expect(q.pexpect.EOF,timeout=120)

checks=q.run_guest(image,folder/'luci-zh.log',Path('/usr/share/OVMF'),exercise,accelerator='kvm',browser_port=18081)
(folder/'luci-zh.json').write_text(json.dumps(dict(qcow2=checksum(image),checks=checks),indent=2))
fail_unless(checks.get('Chinese views')=='pass' and set(checks.values())=={'pass'},str(checks))
