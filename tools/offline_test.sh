#!/usr/bin/env bash
# Offline test for the exported app (macOS).
#
# Runs build/MysteriousCastle.app inside a sandbox-exec profile that denies ALL
# network access except loopback (127.0.0.1/::1, needed for the game <-> local
# backend link), plays the game through automatically (--autoplay), and samples
# every socket opened by the game process and its backend child with lsof.
#
# Before the run, a negative control proves the profile really blocks the
# internet (curl to an external host and a raw TCP connect must both fail).
#
# Usage: tools/offline_test.sh [screenshot_dir]
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="$ROOT/build/MysteriousCastle.app"
BIN="$APP/Contents/MacOS/Mysterious Castle"
SHOTS="${1:-$ROOT/docs/screenshots}"
REPORT="$ROOT/docs/offline_test_report.txt"
# NOTE: "(allow network* (local ip \"localhost:*\"))" looks equivalent but lets
# outbound internet connections through on macOS 26 (found by the negative
# control below); outbound, inbound and bind must be restricted separately.
PROFILE='(version 1)
(allow default)
(deny network*)
(allow network-outbound (remote ip "localhost:*"))
(allow network-inbound (local ip "localhost:*"))
(allow network-bind (local ip "localhost:*"))'

[ -x "$BIN" ] || { echo "build the app first: tools/build_app.sh"; exit 1; }
mkdir -p "$SHOTS"
SHOTS="$(cd "$SHOTS" && pwd)"   # absolute: the app resolves relative paths against its own working directory
rm -f "$SHOTS"/*.png "$SHOTS"/autoplay_log_*.txt
SOCKLOG=$(mktemp)

{
echo "Mysterious Castle - offline test report"
echo "date: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo "macOS: $(sw_vers -productVersion) ($(uname -m))"
echo "app: $APP"
echo "sandbox profile:"
echo "$PROFILE" | sed 's/^/    /'
echo
echo "== Negative control (inside the same sandbox) =="
if sandbox-exec -p "$PROFILE" /usr/bin/curl -sS -m 8 -o /dev/null https://example.com 2>/tmp/mc_curl_err; then
  echo "FAIL: curl https://example.com succeeded - sandbox does not block the network"; exit 1
else
  echo "ok: curl https://example.com blocked ($(head -c 120 /tmp/mc_curl_err | tr '\n' ' '))"
fi
check_blocked() {  # description, python snippet that must FAIL inside the sandbox
  if sandbox-exec -p "$PROFILE" /usr/bin/python3 -I -c "$2" 2>/tmp/mc_py_err; then
    echo "FAIL: $1 succeeded - sandbox does not block it"; exit 1
  else
    echo "ok: $1 blocked ($(tail -n 1 /tmp/mc_py_err | head -c 100))"
  fi
}
check_blocked "curl-free TCP connect to 1.1.1.1:443" "import socket; socket.create_connection(('1.1.1.1', 443), timeout=5)"
check_blocked "UDP datagram to 1.1.1.1:53" "import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.sendto(b'x', ('1.1.1.1', 53))"
echo "limitation: this profile does NOT stop a process from listening on all interfaces and"
echo "            accepting inbound LAN connections (verified manually); the backend's own code binds"
echo "            127.0.0.1 only, and the socket check below asserts every listener is loopback."
check_blocked "DNS resolution of example.com" "import socket; socket.getaddrinfo('example.com', 443)"
if sandbox-exec -p "$PROFILE" /usr/bin/python3 -I -c "
import socket
s=socket.socket(); s.bind(('127.0.0.1',0)); s.listen(1)
c=socket.create_connection(s.getsockname(), timeout=3); a,_=s.accept(); c.sendall(b'ok'); assert a.recv(2)==b'ok'" 2>/tmp/mc_py_err; then
  echo "ok: loopback TCP (127.0.0.1) works inside the sandbox (needed for game <-> backend)"
else
  echo "FAIL: loopback blocked: $(tail -n 1 /tmp/mc_py_err)"; exit 1
fi
if /usr/bin/curl -sS -m 8 -o /dev/null https://example.com 2>/dev/null; then
  echo "note: outside the sandbox the internet IS reachable, so the block above is caused by the sandbox"
else
  echo "note: outside the sandbox the internet is not reachable either (machine offline)"
fi
echo
echo "== Automated playthrough inside the sandbox =="
START=$(date +%s)
sandbox-exec -p "$PROFILE" "$BIN" -- --autoplay --quit-after "--shots=$SHOTS" > "$SHOTS/../offline_run_stdout.txt" 2>&1 &
GAME=$!
while kill -0 "$GAME" 2>/dev/null; do
  PIDS="$GAME"
  for c in $(pgrep -P "$GAME" 2>/dev/null); do PIDS="$PIDS,$c"; done
  lsof -nP -a -i -p "$PIDS" 2>/dev/null | tail -n +2 >> "$SOCKLOG"
  sleep 2
done
wait "$GAME"; CODE=$?
echo "exit code: $CODE  (0 = expected ending reached with no autoplay failures)"
echo "duration: $(( $(date +%s) - START )) s"
grep -h "AUTOPLAY_RESULT\|model status" "$SHOTS"/autoplay_log_*.txt 2>/dev/null | sed 's/^/    /'
echo
echo "== Sockets observed (lsof every 2 s, game + backend processes) =="
echo "samples with sockets: $(wc -l < "$SOCKLOG" | tr -d ' ')"
awk '{print $1, $8, $9, $10}' "$SOCKLOG" | sort | uniq -c | sed 's/^/    /'
NONLOCAL=$(awk '{print $9}' "$SOCKLOG" | grep -v -E '^(127\.0\.0\.1|\[::1\]|localhost|\*):' | grep -v -E -- '->(127\.0\.0\.1|\[::1\]|localhost):' | grep -c . || true)
LISTEN_BAD=$(grep LISTEN "$SOCKLOG" | awk '{print $9}' | grep -v -E '^(127\.0\.0\.1|\[::1\]|localhost):' | grep -c . || true)
echo "non-loopback endpoints: $NONLOCAL"
echo "listeners not bound to loopback: $LISTEN_BAD"
if [ "$CODE" = 0 ] && [ "$NONLOCAL" = 0 ] && [ "$LISTEN_BAD" = 0 ]; then
  echo "RESULT: PASS - played to the ending with outbound network denied; only loopback sockets were used"
else
  echo "RESULT: FAIL"
fi
} 2>&1 | tee "$REPORT"
rm -f "$SOCKLOG" /tmp/mc_curl_err /tmp/mc_py_err
# Do not keep local account paths in evidence files.
for f in "$REPORT" "$SHOTS/../offline_run_stdout.txt" "$SHOTS"/autoplay_log_*.txt; do
  if [ -f "$f" ]; then sed -i '' "s#$HOME#~#g" "$f"; fi
done
