"""Browser fixture from the shipped status controls. Never loads a subscription or a remote site."""
import json
import re
import shutil
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

css, html, output = map(Path,sys.argv[1:])
patch=Path(__file__).with_name('openclash-center.css').read_text()
styles=css.with_name('oc-common.css').read_text()+css.read_text()
if not styles.endswith(patch): raise ValueError("Missing ROM CSS patch")
base=styles.removesuffix(patch)
content=html.read_text()
start=content.index('<div class="card-row full-width core-status-row">')
fragment=content[start:content.index('<div class="card-actions">',start)]
fragment=re.sub(r'<%:([^%]*)%>',r'\1',fragment).replace('Collecting data...','Meta Running')
if '<script' in fragment or 'id="edit_overwrite"' not in fragment:
    raise ValueError('unexpected controls')
result={}
with sync_playwright() as driver:
    browser=driver.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome'),headless=True)
    page=browser.new_page()
    page.route('**/*',lambda route:route.abort())
    for width in [375,768,769,1024,1440]:
        page.set_viewport_size({'width':width,'height':640})
        def metrics(style):
            page.set_content('<style>'+style+'</style><div class="oc">'+fragment+'</div></div></div>')
            return page.evaluate("""() => {
                let rect = s=>document.querySelector(s).getBoundingClientRect();
                let c=rect('.core-main-controls'), a=rect('.core-status-toggle'), b=rect('.core-control-buttons');
                return {offset:(a.left+b.right-c.left-c.right)/2, left:a.left,right:b.right,
                    visible:['#_clash','.plugin-toggle-container','#restart_core','#edit_overwrite'].every(s=>rect(s).width>0),
                    layout:getComputedStyle(document.querySelector('.core-main-controls')).justifyContent};
            }""")
        before,after=metrics(base),metrics(base+patch)
        result[width]=dict(before=before,after=after)
        print(width,after)
        if width<=768:
            if before!=after: raise ValueError('mobile changed')
        elif not after['visible'] or abs(after['offset'])>1 or after['layout']!='center':
            raise ValueError('desktop centering')
    browser.close()
output.write_text(json.dumps(result,indent=2))
