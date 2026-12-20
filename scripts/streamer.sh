#!/bin/bash
set -e
cd "$(dirname "$0")/.."

PID_FILE=streamer.pid
LOG_FILE=streamer.log

start() {
  if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "streamer already running"
    exit 0
  fi
  python3 -c "import kafka" 2>/dev/null || python3 -m pip install --quiet --user kafka-python
  nohup python3 -m streamer.main > "$LOG_FILE" 2>&1 &
  echo $! > "$PID_FILE"
  echo "streamer started, pid $(cat "$PID_FILE")"
}

stop() {
  if [ -f "$PID_FILE" ]; then
    kill "$(cat "$PID_FILE")" 2>/dev/null || true
    rm -f "$PID_FILE"
  fi
  echo "streamer stopped"
}

case "$1" in
  start) start ;;
  stop) stop ;;
  *) echo "usage: $0 start|stop"; exit 1 ;;
esac
