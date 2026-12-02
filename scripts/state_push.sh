#!/usr/bin/env bash
# .state 워크트리를 state 브랜치로 저장한다. 실패하면 0이 아닌 값으로 끝난다.
set -eu
cd .state
git config user.name "haru-bot"
git config user.email "haru-bot@users.noreply.github.com"
git add history.json
git diff --cached --quiet && exit 0
git commit -q -m "state: $1"
for i in 1 2 3; do git push -q origin HEAD:state && exit 0; sleep $((i*3)); git pull -q --rebase origin state || { git rebase --abort; exit 1; }; done
exit 1
