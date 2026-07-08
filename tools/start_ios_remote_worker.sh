#!/usr/bin/env bash
# Official Cursor "My Machines" worker for iOS Remote Control (not CursorRemote).
set -euo pipefail

GPR_DIR="${GPR_DIR:-$HOME/Documents/GPR}"
WORKER_NAME="${WORKER_NAME:-~/Documents/GPR @ $(hostname)}"
SESSION_NAME="${SESSION_NAME:-cursor-gpr-worker}"

if [[ ! -d "$GPR_DIR/.git" ]]; then
  echo "[FAIL] $GPR_DIR is not a git repo checkout"
  echo "Expected: $HOME/Documents/GPR -> GNURADIO-with-ANTSDRE316"
  exit 1
fi

if pgrep -f "worker start --worker-dir $GPR_DIR" >/dev/null 2>&1; then
  echo "[OK] GPR worker already running for $GPR_DIR"
  pgrep -af "worker start --worker-dir $GPR_DIR" | head -1
  exit 0
fi

TMUX_CONF="${TMUX_CONF:-/exec-daemon/tmux.portal.conf}"
if [[ -f "$TMUX_CONF" ]]; then
  tmux -f "$TMUX_CONF" has-session -t "=$SESSION_NAME" 2>/dev/null && \
    tmux -f "$TMUX_CONF" kill-session -t "$SESSION_NAME" 2>/dev/null || true
  tmux -f "$TMUX_CONF" new-session -d -s "$SESSION_NAME" -c "$GPR_DIR" -- \
    "${SHELL:-bash}" -l -c "agent worker start --worker-dir '$GPR_DIR' --name '$WORKER_NAME'"
else
  nohup agent worker start --worker-dir "$GPR_DIR" --name "$WORKER_NAME" \
    >"$HOME/.local/share/cursor-agent/gpr-worker.log" 2>&1 &
fi

sleep 2
echo "[OK] Started official Cursor private worker"
echo "  dir:  $GPR_DIR"
echo "  name: $WORKER_NAME"
echo ""
echo "On iOS Cursor -> Remote Control, pick:"
echo "  $WORKER_NAME"
agent worker debug --worker-dir "$GPR_DIR" 2>&1 | rg "Visibility probe" || true
