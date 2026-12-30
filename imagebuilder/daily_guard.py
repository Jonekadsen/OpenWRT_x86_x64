"""Both cron slots may arrive late or out of order. Serialize before querying."""
import json
import os
import subprocess
from datetime import datetime, timezone


def completed(runs, current, day):
    return any(str(r['id']) != current and r['conclusion'] == 'success'
               and r['created_at'][:10] == day and r['head_branch'] == 'main'
               and r['event'] in ('schedule', 'workflow_dispatch') for r in runs)


def should_run(repo, current, day, fetch):
    # Filtered search may lag behind the concurrency lock being released.
    # Read the recent list, then the exact previous run if its status is stale.
    base = f"repos/{repo}/actions"
    runs = fetch(f"{base}/workflows/daily-monitor.yml/runs?per_page=100")['workflow_runs']
    if completed(runs, current, day):
        return False
    for run in runs:
        if (str(run['id']) != current and run['created_at'][:10] == day
                and run['head_branch'] == 'main' and run['conclusion'] is None
                and run['status'] == 'in_progress'):
            if completed([fetch(f"{base}/runs/{run['id']}")], current, day):
                return False
    return True


if __name__ == '__main__':
    env = os.environ
    check = True
    if env['GITHUB_REF'] == 'refs/heads/main':
        day = datetime.now(timezone.utc).date().isoformat()
        check = should_run(env['GITHUB_REPOSITORY'], env['GITHUB_RUN_ID'], day,
                           lambda url: json.loads(subprocess.check_output(['gh', 'api', url])))
    message = '开始检测官方渠道' if check else '今天已有成功检测，跳过重复运行'
    print(message)
    with open(env['GITHUB_STEP_SUMMARY'], 'a') as summary:
        print(message, file=summary)
    with open(env['GITHUB_OUTPUT'], 'a') as output:
        print('run=' + ('yes' if check else 'no'), file=output)
