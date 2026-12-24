#!/usr/bin/env bash
# Start an installed browser headless, open a page over DevTools and wait until its script
# has run. Run as a normal user and without --no-sandbox, so the sandbox is tested too.
# (--dump-dom is not used: it never exits in Brave Origin.)
# Usage: smoke-test.sh <browser command>
set -euo pipefail
port=9333
dir=$(mktemp -d)
"$1" --headless --remote-debugging-port=$port --user-data-dir="$dir/profile" \
  --skip-origin-startup-dialog about:blank > "$dir/log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true; wait $pid 2>/dev/null || true; rm -rf "$dir"' EXIT

page='data:text/html,<script>document.title="smoke-"%2B(40%2B2)</script>'
opened=
for _ in $(seq 40); do
  kill -0 $pid 2>/dev/null || break
  if [ -z "$opened" ]; then
    curl -gsf -m 5 -o /dev/null --noproxy '*' -X PUT "http://127.0.0.1:$port/json/new?$page" && opened=1
  elif curl -sf -m 5 --noproxy '*' "http://127.0.0.1:$port/json/list" | grep -q '"title": "smoke-42"'; then
    echo "smoke test passed"
    exit 0
  fi
  sleep 1
done
echo "smoke test failed, browser log:"
tail -40 "$dir/log"
exit 1
