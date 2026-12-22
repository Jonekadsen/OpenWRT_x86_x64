"""Drive the actual LuCI sysupgrade dialog on the disposable KVM guest only."""
import shutil
from playwright.sync_api import sync_playwright, Error


def upload(port, firmware, expected, log):
    with sync_playwright() as pw:
        chrome = shutil.which('google-chrome') or shutil.which('chromium')
        if not chrome:
            raise RuntimeError('Chromium required')
        browser = pw.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page()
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
