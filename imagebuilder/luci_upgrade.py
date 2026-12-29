"""Drive the actual LuCI sysupgrade dialog on the disposable KVM guest only."""
import shutil
from playwright.sync_api import sync_playwright, Error


def upload(port, firmware, expected, log):
    with sync_playwright() as pw:
        chrome = shutil.which('google-chrome') or shutil.which('chromium')
        if not chrome:
            raise RuntimeError('Chromium required')
        browser = pw.chromium.launch(executable_path=chrome, headless=True)
        context = browser.new_context(locale='en-US')
        page = context.new_page()
        page.set_default_timeout(120000)
        try:
            # Retry only the idempotent login page GET while uhttpd settles.
            for attempt in range(6):
                try:
                    page.goto(f'http://127.0.0.1:{port}/cgi-bin/luci/admin/system/flash',timeout=12000)
                    page.locator('input[name=luci_password]').wait_for(timeout=4000)
                    break
                except Error:
                    if attempt==5:
                        raise
                    page.wait_for_timeout(2000)
            login = page.locator('input[name=luci_password]')
            if login.count():
                login.fill('test-vm-only-43')
                login.press('Enter')
            flash = page.get_by_text('Flash image...', exact=True).first
            if log.name in ('rolling-0-browser.txt','rolling-7-browser.txt'):
                flash.wait_for()
                proof = context.new_page()
                proof.set_default_timeout(45000)
                proof.set_extra_http_headers({'Accept-Language':'zh-CN,zh;q=0.9'})
                proof.set_viewport_size({'width':1540,'height':970})
                errors = []
                proof.on('pageerror',lambda exc: errors.append(str(exc)))
                base = f'http://127.0.0.1:{port}/cgi-bin/luci/admin/'
                proof.goto(base+'system/upstream')
                proof.get_by_text('检查上游',exact=True).wait_for()
                proof.screenshot(path=str(log.with_suffix('.upstream.png')),full_page=True)
                proof.goto(base+'services/adguardhome')
                proof.locator('#AdGuardHome_status strong').wait_for()
                proof.locator('input[type=checkbox]').first.wait_for(state='attached')
                proof.screenshot(path=str(log.with_suffix('.adguardhome.png')),full_page=True)
                proof.close()
                if errors:
                    raise ValueError(errors)
            flash.click()
            log.with_suffix('.stage').write_text('opened upload dialog')
            page.locator('#modal_overlay input[type=file]').set_input_files(str(firmware))
            log.with_suffix('.stage').write_text('selected image')
            modal = page.locator('#modal_overlay .modal')
            modal.locator('button.cbi-button-action:visible').first.click()
            log.with_suffix('.stage').write_text('upload requested')
            modal.get_by_text(expected, exact=False).first.wait_for(timeout=240000)
            keep = modal.locator('input[type=checkbox]').first
            if not keep.is_checked() or keep.is_disabled() or modal.locator('.danger').count():
                raise ValueError('Unsafe LuCI firmware confirmation')
            modal.locator('button.important').click()
            log.with_suffix('.stage').write_text('confirmed SHA256, keep and upgrade')
            modal.get_by_text('Flashing…',exact=True).first.wait_for(timeout=30000)
            page.wait_for_timeout(5000)
        finally:
            log.write_text(page.locator('body').inner_text()[-3500:])
            browser.close()
