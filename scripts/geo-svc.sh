#!/bin/bash
# GEO 项目工作区 API
#   bash geo-svc.sh start|stop|restart|status
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
RUN_DIR="${SCRIPT_DIR}/run"
PIDFILE="${RUN_DIR}/api.pid"
LOGFILE="${SCRIPT_DIR}/../logs/api.log"
ENV_FILE="${GEO_ENV_FILE:-$SCRIPT_DIR/.env}"

if [[ -f "$ENV_FILE" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    export GEO_ENV_FILE="$ENV_FILE"
    set +a
fi

PYTHON="${GEO_PYTHON:-/usr/bin/python3}"
PORT="${GEO_PORT:-8097}"

mkdir -p "$RUN_DIR" "$(dirname "$LOGFILE")" "${GEO_PROJECTS:-$HOME/.local/share/geo/projects}"

is_running() {
    [[ -f "$PIDFILE" ]] || return 1
    local pid
    pid="$(cat "$PIDFILE" 2>/dev/null)" || return 1
    [[ -n "$pid" ]] || return 1
    kill -0 "$pid" 2>/dev/null
}

start() {
    if is_running; then
        echo "[geo] 已在运行 (PID $(cat "$PIDFILE"))"
        return 0
    fi
    touch "$LOGFILE"
    (
        exec env GEO_PORT="$PORT" "$PYTHON" "$SCRIPT_DIR/geo-api.py"
    ) >>"$LOGFILE" 2>&1 &
    echo $! >"$PIDFILE"
    sleep 0.4
    if is_running; then
        echo "[geo] 已启动 (PID $(cat "$PIDFILE"))  port=$PORT"
    else
        echo "[geo] 启动失败，见 $LOGFILE" >&2
        rm -f "$PIDFILE"
        return 1
    fi
}

stop() {
    if ! is_running; then
        echo "[geo] 未运行"
        rm -f "$PIDFILE"
        return 0
    fi
    local pid
    pid="$(cat "$PIDFILE")"
    kill "$pid" 2>/dev/null || true
    for _ in 1 2 3 4 5; do
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.2
    done
    kill -9 "$pid" 2>/dev/null || true
    rm -f "$PIDFILE"
    echo "[geo] 已停止"
}

status() {
    if is_running; then
        echo "[geo] 运行中 PID=$(cat "$PIDFILE") port=$PORT"
    else
        echo "[geo] 未运行"
        return 1
    fi
}

case "${1:-}" in
    start) start ;;
    stop) stop ;;
    restart) stop; start ;;
    status) status ;;
    *) echo "用法: $0 start|stop|restart|status" >&2; exit 1 ;;
esac
