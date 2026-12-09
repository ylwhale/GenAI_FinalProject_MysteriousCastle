#!/usr/bin/env bash
# Offline test for the exported app (macOS).
#
# Runs build/MysteriousCastle.app once per autoplay route - peaceful (the Dawn of
# Redemption), combat (Victory at a Cost) and vigil (the Eternal Guardian) - each
# launch inside a sandbox-exec profile that denies ALL network access except
# loopback (127.0.0.1/::1, needed for the game <-> local backend link). Each run
# plays the game through automatically (--autoplay --route=<route>) to the route's
# ending, and every socket opened by the game process and its backend child is
# sampled with lsof.
#
# Before the runs, a negative control proves the profile really blocks the
# internet (curl to an external host and a raw TCP connect must both fail).
#
# Screenshots of every route go to the screenshot directory, prefixed by the
# route (peaceful_01_castle_gate.png, ...), with each route's autoplay log
# (autoplay_log_<route>.txt). The report (docs/offline_test_report.txt) lists
# each route's exit code, duration, ending and sockets; the game's own output of
# the three runs is in docs/offline_run_stdout.txt.
#
# Usage: tools/offline_test.sh [screenshot_dir]
#        ROUTES="combat" tools/offline_test.sh   (a subset of the routes)
#        REPORT=<file> STDOUT_LOG=<file> tools/offline_test.sh <dir>   (keep docs/ as it is)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="$ROOT/build/MysteriousCastle.app"
BIN="$APP/Contents/MacOS/Mysterious Castle"
SHOTS="${1:-$ROOT/docs/screenshots}"
REPORT="${REPORT:-$ROOT/docs/offline_test_report.txt}"           # REPORT=... / STDOUT_LOG=... write elsewhere
STDOUT_LOG="${STDOUT_LOG:-$ROOT/docs/offline_run_stdout.txt}"     # (v4 kept the v3 run's files: docs/runs/v4_final/)
ROUTES="${ROUTES:-peaceful combat vigil}"
ROUTE_LIMIT_S="${ROUTE_LIMIT_S:-1800}"   # a run that has not ended by then is stopped and fails
# NOTE: "(allow network* (local ip \"localhost:*\"))" looks equivalent but lets
# outbound internet connections through on macOS 26 (found by the negative
# control below); outbound, inbound and bind must be restricted separately.
PROFILE='(version 1)
(allow default)
(deny network*)
(allow network-outbound (remote ip "localhost:*"))
(allow network-inbound (local ip "localhost:*"))
(allow network-bind (local ip "localhost:*"))'

expected_ending() {
  case "$1" in
    peaceful) echo peaceful_victory ;;
    combat) echo combat_victory ;;
    vigil) echo eternal_guardian ;;
    *) echo unknown ;;
  esac
}

[ -x "$BIN" ] || { echo "build the app first: tools/build_app.sh"; exit 1; }
mkdir -p "$SHOTS"
SHOTS="$(cd "$SHOTS" && pwd)"   # absolute: the app resolves relative paths against its own working directory
rm -f "$SHOTS"/*.png "$SHOTS"/autoplay_log_*.txt
WORK=$(mktemp -d)
ERR="$WORK/err.txt"
: > "$STDOUT_LOG"

{
echo "Mysterious Castle - offline test report"
echo "date: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo "macOS: $(sw_vers -productVersion) ($(uname -m))"
echo "app: $APP"
echo "routes: $ROUTES (one launch of the app per route)"
echo "sandbox profile:"
echo "$PROFILE" | sed 's/^/    /'
echo
echo "== Negative control (inside the same sandbox) =="
if sandbox-exec -p "$PROFILE" /usr/bin/curl -sS -m 8 -o /dev/null https://example.com 2>"$ERR"; then
  echo "FAIL: curl https://example.com succeeded - sandbox does not block the network"; exit 1
else
  echo "ok: curl https://example.com blocked ($(head -c 120 "$ERR" | tr '\n' ' '))"
fi
check_blocked() {  # description, python snippet that must FAIL inside the sandbox
  if sandbox-exec -p "$PROFILE" /usr/bin/python3 -I -c "$2" 2>"$ERR"; then
    echo "FAIL: $1 succeeded - sandbox does not block it"; exit 1
  else
    echo "ok: $1 blocked ($(tail -n 1 "$ERR" | head -c 100))"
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
c=socket.create_connection(s.getsockname(), timeout=3); a,_=s.accept(); c.sendall(b'ok'); assert a.recv(2)==b'ok'" 2>"$ERR"; then
  echo "ok: loopback TCP (127.0.0.1) works inside the sandbox (needed for game <-> backend)"
else
  echo "FAIL: loopback blocked: $(tail -n 1 "$ERR")"; exit 1
fi
if /usr/bin/curl -sS -m 8 -o /dev/null https://example.com 2>/dev/null; then
  echo "note: outside the sandbox the internet IS reachable, so the block above is caused by the sandbox"
else
  echo "note: outside the sandbox the internet is not reachable either (machine offline)"
fi

ALL_OK=1
SUMMARY=""
for ROUTE in $ROUTES; do
  EXPECTED=$(expected_ending "$ROUTE")
  RUN_DIR="$WORK/$ROUTE"
  SOCKLOG="$WORK/sockets_$ROUTE.txt"
  mkdir -p "$RUN_DIR"
  : > "$SOCKLOG"
  echo
  echo "== Automated playthrough inside the sandbox: route $ROUTE (expected ending $EXPECTED) =="
  START=$(date +%s)
  TIMED_OUT=0
  sandbox-exec -p "$PROFILE" "$BIN" -- --autoplay "--route=$ROUTE" --quit-after "--shots=$RUN_DIR" > "$RUN_DIR/stdout.txt" 2>&1 &
  GAME=$!
  while kill -0 "$GAME" 2>/dev/null; do
    PIDS="$GAME"
    for c in $(pgrep -P "$GAME" 2>/dev/null); do PIDS="$PIDS,$c"; done
    lsof -nP -a -i -p "$PIDS" 2>/dev/null | tail -n +2 >> "$SOCKLOG"
    if [ $(( $(date +%s) - START )) -gt "$ROUTE_LIMIT_S" ]; then
      TIMED_OUT=1
      pkill -P "$GAME" 2>/dev/null
      kill "$GAME" 2>/dev/null
      break
    fi
    sleep 2
  done
  wait "$GAME"; CODE=$?
  DURATION=$(( $(date +%s) - START ))
  [ "$TIMED_OUT" = 1 ] && echo "TIMEOUT: stopped after $ROUTE_LIMIT_S s"
  echo "exit code: $CODE  (0 = expected ending reached with no autoplay failures)"
  echo "duration: $DURATION s"
  LOG="$RUN_DIR/autoplay_log_$ROUTE.txt"
  grep -h "AUTOPLAY_RESULT\|model status\|conversation summary\|route $ROUTE:\|window was resized\|WARNING" "$LOG" 2>/dev/null | sed 's/^/    /'
  RESULT_LINE=$(grep -h "AUTOPLAY_RESULT" "$LOG" 2>/dev/null | tail -n 1)
  ENDING=$(echo "$RESULT_LINE" | sed -n 's/.*ending=\([^ ]*\).*/\1/p')
  N=0
  for f in "$RUN_DIR"/*.png; do
    [ -f "$f" ] || continue
    cp "$f" "$SHOTS/${ROUTE}_$(basename "$f")"
    N=$((N + 1))
  done
  [ -f "$LOG" ] && cp "$LOG" "$SHOTS/"
  echo "screenshots: $N (in $SHOTS as ${ROUTE}_*.png)"
  { echo "===== route $ROUTE (exit code $CODE, $DURATION s) ====="; cat "$RUN_DIR/stdout.txt"; echo; } >> "$STDOUT_LOG"
  echo "-- sockets observed (lsof every 2 s, game + backend processes) --"
  echo "samples with sockets: $(wc -l < "$SOCKLOG" | tr -d ' ')"
  awk '{print $1, $8, $9, $10}' "$SOCKLOG" | sort | uniq -c | sed 's/^/    /'
  NONLOCAL=$(awk '{print $9}' "$SOCKLOG" | grep -v -E '^(127\.0\.0\.1|\[::1\]|localhost|\*):' | grep -v -E -- '->(127\.0\.0\.1|\[::1\]|localhost):' | grep -c . || true)
  LISTEN_BAD=$(grep LISTEN "$SOCKLOG" | awk '{print $9}' | grep -v -E '^(127\.0\.0\.1|\[::1\]|localhost):' | grep -c . || true)
  echo "non-loopback endpoints: $NONLOCAL"
  echo "listeners not bound to loopback: $LISTEN_BAD"
  if [ "$CODE" = 0 ] && [ "$TIMED_OUT" = 0 ] && [ "$ENDING" = "$EXPECTED" ] && [ "$NONLOCAL" = 0 ] && [ "$LISTEN_BAD" = 0 ]; then
    VERDICT=PASS
  else
    VERDICT=FAIL
    ALL_OK=0
  fi
  echo "route $ROUTE: $VERDICT"
  SUMMARY="$SUMMARY    $ROUTE: $VERDICT - ending ${ENDING:-none} (expected $EXPECTED), exit code $CODE, $DURATION s, $N screenshots, $NONLOCAL non-loopback endpoints
"
done
echo
echo "== Summary =="
printf "%s" "$SUMMARY"
if [ "$ALL_OK" = 1 ]; then
  echo "RESULT: PASS - every route played to its ending with outbound network denied; only loopback sockets were used"
else
  echo "RESULT: FAIL"
fi
[ "$ALL_OK" = 1 ]
} 2>&1 | tee "$REPORT"
STATUS=$?
rm -rf "$WORK"
# Do not keep local account paths in evidence files.
for f in "$REPORT" "$STDOUT_LOG" "$SHOTS"/autoplay_log_*.txt; do
  if [ -f "$f" ]; then sed -i '' "s#$HOME#~#g" "$f"; fi
done
exit $STATUS
