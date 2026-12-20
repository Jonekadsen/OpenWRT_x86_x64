"""Recognize only the two LuCI findrev encodings verified against the SDK."""
import re
from datetime import datetime, timedelta


def format_change(name, old, new):
    if name not in {'luci-i18n-lucky-zh-cn', 'luci-i18n-openlist-zh-cn'}:
        return False
    git = re.fullmatch(r'(\d{2}\.\d{3})\.(\d{5})~[a-f0-9]{7,40}', old)
    archive = re.fullmatch(r'0\.(\d{6})\.(\d{5})', new)
    if not git or not archive:
        return False
    try:
        before = datetime.strptime(git[1], '%y.%j')
        after = datetime.strptime(archive[1], '%y%m%d')
    except ValueError:
        return False
    if before.strftime('%y.%j') != git[1] or max(int(git[2]), int(archive[2])) >= 86400:
        return False
    return after + timedelta(seconds=int(archive[2])) >= before + timedelta(seconds=int(git[2]))
