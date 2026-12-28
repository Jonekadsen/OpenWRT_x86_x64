"""Prove ancestry without requesting a binary diff of all core archives."""
import json
import re

def check(api, old, new, fetch):
    if not all(re.fullmatch('[0-9a-f]{40}', s) for s in (old,new)):
        raise ValueError('Invalid core commit')
    parents = {}
    for page in range(1, 6):
        rows = json.loads(fetch(f'{api}/commits?sha={new}&per_page=100&page={page}'))
        if not rows or (page == 1 and rows[0]['sha'] != new):
            break
        for row in rows:
            parents[row['sha']] = [p['sha'] for p in row['parents']]
        pending, seen = [new], set()
        while pending:
            head = pending.pop()
            if head == old:
                return
            if head not in seen:
                seen.add(head)
                pending.extend(parents.get(head, []))
        if len(rows) < 100:
            break
    raise ValueError('Core history diverged or incomplete within 500 commits, review required')
