"""Both cron slots may arrive late or out of order. Serialize before querying."""
import json
import os
import subprocess
from datetime import datetime, timezone


def completed(runs, current, day):
    return any(str(r['id']) != current and r['conclusion'] == 'success'
               and r['created_at'][:10] == day and r['head_branch'] == 'main'
               and r['event'] in ('schedule', 'workflow_dispatch') for r in runs)


if __name__ == '__main__':
    env = os.environ
    check = True
    if env['GITHUB_REF'] == 'refs/heads/main':
        day = datetime.now(timezone.utc).date().isoformat()
        url = (f"repos/{env['GITHUB_REPOSITORY']}/actions/workflows/daily-monitor.yml/"
               f"runs?branch=main&created={day}&status=success&per_page=100")
        runs = json.loads(subprocess.check_output(['gh', 'api', url]))['workflow_runs']
        check = not completed(runs, env['GITHUB_RUN_ID'], day)
    message = '开始检测官方渠道' if check else '今天已有成功检测，跳过重复运行'
    print(message)
    with open(env['GITHUB_STEP_SUMMARY'], 'a') as summary:
        print(message, file=summary)
    with open(env['GITHUB_OUTPUT'], 'a') as output:
        print('run=' + ('yes' if check else 'no'), file=output)
