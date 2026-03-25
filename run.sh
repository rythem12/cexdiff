#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  run.sh  —  백그라운드 watchdog 실행
#  봇이 예기치 않게 종료되면 10초 후 자동 재시작.
#  종료: ./stop.sh
# ─────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$SCRIPT_DIR/bot.pid"
LOG_FILE="$SCRIPT_DIR/bot.log"
PYTHON="${PYTHON:-python3}"

cd "$SCRIPT_DIR"

# ── 이미 실행 중인지 확인 ──────────────────────────────────────
if [ -f "$PID_FILE" ]; then
    WPID=$(cat "$PID_FILE")
    if kill -0 "$WPID" 2>/dev/null; then
        echo "봇이 이미 실행 중입니다 (watchdog PID $WPID)."
        echo "종료하려면: ./stop.sh"
        exit 1
    fi
    echo "오래된 PID 파일 제거 중..."
    rm -f "$PID_FILE"
fi

# ── .env 파일 확인 ─────────────────────────────────────────────
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    echo "오류: .env 파일이 없습니다."
    echo ".env.example을 복사하고 값을 입력하세요."
    exit 1
fi

# ── 의존성 확인 ────────────────────────────────────────────────
if ! $PYTHON -c "import telegram, aiohttp, dotenv" 2>/dev/null; then
    echo "의존성 설치 중..."
    $PYTHON -m pip install -q -r "$SCRIPT_DIR/requirements.txt"
fi

# ── watchdog 루프를 백그라운드로 시작 ──────────────────────────
(
    RESTART_DELAY=10
    while true; do
        echo "$(date '+%Y-%m-%d %H:%M:%S') [watchdog] 봇 시작..." >> "$LOG_FILE"
        $PYTHON "$SCRIPT_DIR/main.py" >> "$LOG_FILE" 2>&1
        EXIT_CODE=$?
        # 정상 종료 코드(0, 130=Ctrl+C, 143=SIGTERM)이면 루프 종료
        if [ "$EXIT_CODE" -eq 0 ] || [ "$EXIT_CODE" -eq 130 ] || [ "$EXIT_CODE" -eq 143 ]; then
            echo "$(date '+%Y-%m-%d %H:%M:%S') [watchdog] 정상 종료 (코드 $EXIT_CODE)" >> "$LOG_FILE"
            break
        fi
        echo "$(date '+%Y-%m-%d %H:%M:%S') [watchdog] 비정상 종료 (코드 $EXIT_CODE), ${RESTART_DELAY}초 후 재시작..." >> "$LOG_FILE"
        sleep "$RESTART_DELAY"
    done
    rm -f "$PID_FILE"
) &

WATCHDOG_PID=$!
echo "$WATCHDOG_PID" > "$PID_FILE"

echo "✅ 봇 시작됨 (watchdog PID $WATCHDOG_PID)"
echo "   로그:  tail -f $LOG_FILE"
echo "   종료:  ./stop.sh"
