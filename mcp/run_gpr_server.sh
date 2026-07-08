#!/usr/bin/env bash
# Portable launcher for the GPR FPGA MCP server (use this path in config/mcp.json).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
exec python3 "$ROOT/mcp/gpr_server.py" "$@"
