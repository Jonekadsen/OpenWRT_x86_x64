"""Re-use archived test packages only for diagnostic replays, never promotion."""
import sys, json, shutil, os
from pathlib import Path
from candidate import b
if os.environ.get('GITHUB_EVENT_NAME')!='push' or os.environ.get('GITHUB_REF')!='refs/heads/feature/apk-feed':
    raise SystemExit('Diagnostic branch only')
raw=Path(sys.argv[1]).resolve()
work=Path(sys.argv[2]).resolve()
work.mkdir()
(work/'reports').mkdir()
index,=raw.rglob('feed/packages.adb')
shutil.copytree(index.parent,work/'feed')
b.run('sha256sum','-c','SHA256SUMS',cwd=work/'feed')
name,digest=b.RELEASE['imagebuilder']
b.unpack(b.download(b.TARGET_URL+'/'+name,work/name,digest),work/'ib')
