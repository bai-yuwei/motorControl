#!/bin/sh
### BEGIN INIT INFO
# Provides:          dc-servo-readonly
# Required-Start:    $network
# Required-Stop:     $network
# Default-Start:     2 3 4 5
# Default-Stop:      0 1 6
# Short-Description: Start the dc-servo read-only host service
### END INIT INFO

PATH=/sbin:/bin:/usr/sbin:/usr/bin
DAEMON=/usr/bin/python3
SCRIPT=/opt/dc-servo-lab/read_only_service.py
PIDFILE=/var/run/dc-servo-readonly.pid
LOGFILE=/var/log/dc-servo-readonly.log
export DC_SERVO_EVENT_LOG=/var/log/dc-servo-readonly.events.log
BIND=${DC_SERVO_READONLY_BIND:-127.0.0.1}
PORT=${DC_SERVO_READONLY_PORT:-19090}

is_running() {
    [ -s "$PIDFILE" ] || return 1
    PID=$(cat "$PIDFILE" 2>/dev/null) || return 1
    [ -n "$PID" ] || return 1
    kill -0 "$PID" 2>/dev/null
}

case "$1" in
    start)
        if is_running; then
            echo "dc-servo-readonly 已在运行"
            exit 0
        fi
        [ -x "$DAEMON" ] || { echo "缺少 $DAEMON" >&2; exit 1; }
        [ -f "$SCRIPT" ] || { echo "缺少 $SCRIPT" >&2; exit 1; }
        rm -f "$PIDFILE"
        mkdir -p "$(dirname "$PIDFILE")" "$(dirname "$LOGFILE")"
        "$DAEMON" "$SCRIPT" --bind "$BIND" --port "$PORT" \
            >>"$LOGFILE" 2>&1 &
        echo $! > "$PIDFILE"
        sleep 1
        if ! is_running; then
            echo "dc-servo-readonly 启动失败" >&2
            rm -f "$PIDFILE"
            exit 1
        fi
        echo "dc-servo-readonly 已启动"
        ;;
    stop)
        if is_running; then
            kill "$PID" 2>/dev/null || true
            sleep 1
            if is_running; then
                kill -9 "$PID" 2>/dev/null || true
            fi
        fi
        rm -f "$PIDFILE"
        echo "dc-servo-readonly 已停止"
        ;;
    restart)
        "$0" stop
        "$0" start
        ;;
    status)
        if is_running; then
            echo "dc-servo-readonly running pid=$PID bind=$BIND port=$PORT"
            exit 0
        fi
        echo "dc-servo-readonly stopped"
        exit 3
        ;;
    *)
        echo "用法: $0 start|stop|restart|status" >&2
        exit 3
        ;;
esac
