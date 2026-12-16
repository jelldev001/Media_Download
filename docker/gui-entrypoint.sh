#!/usr/bin/env bash
set -euo pipefail

export DISPLAY="${DISPLAY:-:99}"
export QT_QPA_PLATFORM=xcb
export QT_X11_NO_MITSHM=1
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp/runtime-velo}"

mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

XVFB_PID=""
WINDOW_MANAGER_PID=""
VNC_PID=""
WEBSOCKIFY_PID=""
APP_PID=""

cleanup() {
  for process_id in "$APP_PID" "$WEBSOCKIFY_PID" "$VNC_PID" "$WINDOW_MANAGER_PID" "$XVFB_PID"; do
    if [ -n "$process_id" ]; then
      kill "$process_id" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

Xvfb "$DISPLAY" -screen 0 1440x900x24 -nolisten tcp -ac \
  > /tmp/velo-xvfb.log 2>&1 &
XVFB_PID=$!

for attempt in $(seq 1 50); do
  if xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then
    break
  fi
  sleep 0.1
done

if ! xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then
  echo "Xvfb did not start; see /tmp/velo-xvfb.log" >&2
  exit 1
fi

openbox --sm-disable > /tmp/velo-openbox.log 2>&1 &
WINDOW_MANAGER_PID=$!

# VNC is localhost-only inside the container. Compose exposes noVNC on host localhost.
x11vnc -display "$DISPLAY" -forever -shared -nopw -localhost -rfbport 5900 \
  > /tmp/velo-x11vnc.log 2>&1 &
VNC_PID=$!

websockify --web=/usr/share/novnc 6080 127.0.0.1:5900 \
  > /tmp/velo-websockify.log 2>&1 &
WEBSOCKIFY_PID=$!

echo "Velo GUI: http://localhost:6080/vnc.html?autoconnect=true&resize=scale"
python /workspace/main.py &
APP_PID=$!
wait "$APP_PID"
