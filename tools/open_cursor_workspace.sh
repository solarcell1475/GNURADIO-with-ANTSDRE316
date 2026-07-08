#!/usr/bin/env bash
# Open the GPR multi-root workspace in Cursor (new window).
# Use from local terminal, SSH from phone, or ask a Cursor agent to run this.
set -euo pipefail

# Prefer ~/Documents/GPR so iOS CursorRemote lists it like ~/Documents/SDR.
GPR_LINK="${HOME}/Documents/GPR"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -L "$GPR_LINK" ]]; then
  OPEN_PATH="$GPR_LINK"
  WS="$GPR_LINK/GPR.code-workspace"
else
  OPEN_PATH="$ROOT"
  WS="$ROOT/GNURADIO-with-ANTSDRE316.code-workspace"
fi
CURSOR="${CURSOR_BIN:-$HOME/.local/bin/cursor}"

echo "=== Open GPR Cursor workspace ==="
echo "Project: $ROOT"
echo "Workspace: $WS"
echo ""

if [[ ! -f "$WS" ]]; then
  echo "[FAIL] Workspace file missing: $WS"
  exit 1
fi

if [[ ! -x "$CURSOR" ]] && ! command -v cursor >/dev/null 2>&1; then
  echo "[FAIL] cursor CLI not found. Install Cursor desktop or set CURSOR_BIN."
  exit 1
fi

CMD="${CURSOR:-cursor}"
export DISPLAY="${DISPLAY:-:0}"

# New window so SDR and GPR agents do not fight over the same window.
if [[ -f "$WS" ]]; then
  "$CMD" -n "$WS" >/dev/null 2>&1 &
else
  "$CMD" -n "$OPEN_PATH" >/dev/null 2>&1 &
fi
disown 2>/dev/null || true

echo "[OK] Launched Cursor with GPR workspace (new window)."
echo ""
echo "iOS Remote Control should list:"
echo "  ~/Documents/GPR @ $(hostname)"
echo ""
echo "Folders:"
echo "  GPR -> $OPEN_PATH"
echo "  SDR -> ${HOME}/Documents/SDR"
echo ""
echo "From iOS (local machine + E316 hardware):"
echo "  A) Cursor app -> Cloud Agent on GitHub: solarcell1475/GNURADIO-with-ANTSDRE316"
echo "  B) One-time: cursor tunnel user login && cursor tunnel"
echo "     then open the tunnel URL on phone / vscode.dev"
echo "  C) SSH: ssh user@<laptop-ip> '$ROOT/tools/open_cursor_workspace.sh'"
