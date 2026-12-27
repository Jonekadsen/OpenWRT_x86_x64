#!/bin/bash
set -euo pipefail
branch=automation/apk-upstream
path=imagebuilder/feed/upstream.json
if git ls-remote --exit-code origin "refs/heads/$branch" >/dev/null; then
    git fetch --depth=1 origin "refs/heads/$branch"
    git switch -c "$branch" FETCH_HEAD
else
    test "$?" = 2
    git switch -c "$branch"
fi
if ! cmp -s "$1" "$path"; then
    cp "$1" "$path"
    git add "$path"
    git -c user.name=github-actions -c user.email=41898282+github-actions[bot]@users.noreply.github.com commit -m '记录 APK 上游变化，待审核源码及补丁'
    git push origin "HEAD:refs/heads/$branch"
fi
if [ -z "$(gh pr list --base main --head "$branch" --state open --json number --jq '.[0].number // empty')" ]; then
    gh pr create --draft --base main --head "$branch" --title 'APK 上游变化待复核' \
      --body '只含发现记录。请审核源码提交、摘要、兼容补丁及套件修订号，补齐构建锁并手动对本分支执行 APK feed candidate（publish 关闭）。确认完整验收后再合并。'
fi
