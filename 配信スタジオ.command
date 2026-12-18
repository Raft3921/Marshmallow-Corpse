#!/bin/zsh
set -eu
cd -- "${0:A:h}"
runtime="$(command -v node 2>/dev/null || true)"
if [[ -z "$runtime" ]]; then
    for node_candidate in /opt/homebrew/bin/node /usr/local/bin/node "$HOME"/.nvm/versions/node/*/bin/node(NOn); do
        if [[ -x "$node_candidate" ]]; then runtime="$node_candidate"; break; fi
    done
fi
if [[ -z "$runtime" ]]; then
    print 'Node.js が見つかりません。インストール済みの場合は PATH を確認してください。'
    exit 1
fi
url='http://127.0.0.1:17383'
if ! /usr/bin/curl --silent --fail "$url/" | /usr/bin/grep -q 'マシュマロ 死体 | 配信スタジオ'; then
    /usr/bin/nohup "$runtime" "$PWD/Studio/server.mjs" >"${TMPDIR:-/tmp}/marshmallow-studio.log" 2>&1 < /dev/null &
    for attempt in {1..40}; do
        if /usr/bin/curl --silent --fail "$url/" | /usr/bin/grep -q 'マシュマロ 死体 | 配信スタジオ'; then break; fi
        /bin/sleep .1
    done
fi
if ! /usr/bin/curl --silent --fail "$url/" | /usr/bin/grep -q 'マシュマロ 死体 | 配信スタジオ'; then
    print '配信スタジオを起動できませんでした。'
    /bin/cat "${TMPDIR:-/tmp}/marshmallow-studio.log"
    exit 1
fi
if [[ -d '/Applications/Google Chrome.app' ]]; then
    /usr/bin/open -a 'Google Chrome' "$url/"
else
    /usr/bin/open "$url/"
fi
