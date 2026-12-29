#!/usr/bin/env bash
# 把网站推送到 GitHub。首次运行会初始化仓库；以后修改完再次运行即可。
set -euo pipefail
cd "$(dirname "$0")"
REPO="${1:-https://github.com/hianyahuang/hianyahuang.github.io.git}"
[ -d .git ] || git init -q -b main
git remote get-url origin >/dev/null 2>&1 || git remote add origin "$REPO"
git config user.name  >/dev/null || git config user.name  "hianyahuang"
git config user.email >/dev/null || git config user.email "hianyahuang@users.noreply.github.com"
git add -A
git diff --cached --quiet || git commit -q -m "更新网站 $(date +%F)"
if git ls-remote --exit-code origin main >/dev/null 2>&1; then git pull --rebase origin main; fi
git push -u origin main
echo "已推送。几分钟后访问 https://hianyahuang.github.io"
