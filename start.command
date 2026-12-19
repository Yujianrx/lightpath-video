#!/bin/sh
base=$(CDPATH= cd -P "$(dirname "$0")" && pwd) || exit 1
runtime=${LIGHTPATH_HOME:-${CODEX_HOME:-"$HOME/.codex"}/runtimes/lightpath-video}
for python in "$runtime/bin/python" python3.12 python3.11 python3 python; do
    if command -v "$python" >/dev/null 2>&1 && "$python" -c 'import sys;sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1; then
        exec "$python" -B -X utf8 "$base/start.py" "$@"
    fi
done
printf '%s\n' '未找到 Python 3.11 或更新版本。可以先看本地演示，编辑时推荐安装 Python 3.12。' "$base/START.html"
if [ "$#" -eq 0 ] && [ -f "$base/START.html" ]; then
    if [ "$(uname -s)" = Darwin ]; then
        open "$base/START.html"
    elif command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$base/START.html"
    fi
fi
exit 1
