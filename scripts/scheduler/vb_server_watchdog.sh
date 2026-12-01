#!/usr/bin/env bash
# vb_server_watchdog.sh: keep the warm vector_brain search server up. Run from cron every few minutes.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
#
# Health = the socket accepts a connection. If it does not, the stale tmux session is killed and a new
# one is started. vector_brain.py falls back to a local search while the server is down, so a dead
# server costs speed, not answers.
#
# Env: AGENT_ROOT (default: two levels up), AGENT_DATA_DIR (default $AGENT_ROOT/.data),
#      AGENT_LOG_DIR (default $AGENT_ROOT/logs), AGENT_PYTHON (default python3: point it at the
#      interpreter that has requirements-memory.txt installed), VB_TMUX_SESSION (default vb-server).
set -u
ROOT="${AGENT_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}"
DATA="${AGENT_DATA_DIR:-$ROOT/.data}"
LOGD="${AGENT_LOG_DIR:-$ROOT/logs}"
PY="${AGENT_PYTHON:-python3}"
SESSION="${VB_TMUX_SESSION:-vb-server}"
SOCK="$DATA/run/vector_brain.sock"
SRV="$ROOT/scripts/memory/vector_brain_server.py"
mkdir -p "$LOGD"
if [ -S "$SOCK" ] && "$PY" -c "import socket,sys;s=socket.socket(socket.AF_UNIX);s.settimeout(3);s.connect(sys.argv[1])" "$SOCK" 2>/dev/null; then
  exit 0
fi
command -v tmux >/dev/null 2>&1 || { echo "vb_server_watchdog: tmux not found" >&2; exit 1; }
echo "[$(date -Iseconds)] vb-server not answering, restarting" >> "$LOGD/vb-server.log"
tmux kill-session -t "=$SESSION" 2>/dev/null || true
tmux new-session -d -s "$SESSION" "AGENT_ROOT='$ROOT' AGENT_DATA_DIR='$DATA' '$PY' '$SRV' >> '$LOGD/vb-server.log' 2>&1"
