#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  install_service.sh  —  macOS LaunchAgent 설치/제거
#  설치: ./install_service.sh install
#  제거: ./install_service.sh uninstall
#  상태: ./install_service.sh status
# ─────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLIST_NAME="com.pricedivbot.plist"
PLIST_SRC="$SCRIPT_DIR/$PLIST_NAME"
PLIST_DST="$HOME/Library/LaunchAgents/$PLIST_NAME"
LABEL="com.pricedivbot"

# python3 위치 자동 탐색
PYTHON_PATH="$(command -v python3 2>/dev/null || echo /usr/bin/python3)"

_install() {
    # plist에서 python3 경로를 실제 경로로 치환 후 복사
    sed "s|/usr/bin/python3|$PYTHON_PATH|g" "$PLIST_SRC" > "$PLIST_DST"
    chmod 644 "$PLIST_DST"

    # 이미 로드되어 있으면 언로드 후 재로드
    launchctl unload "$PLIST_DST" 2>/dev/null || true
    launchctl load -w "$PLIST_DST"

    echo "✅ LaunchAgent 설치 완료"
    echo "   서비스가 로그인 시 자동으로 시작됩니다."
    echo "   로그: tail -f $SCRIPT_DIR/bot.log"
}

_uninstall() {
    if [ ! -f "$PLIST_DST" ]; then
        echo "서비스가 설치되어 있지 않습니다."
        exit 0
    fi
    launchctl unload "$PLIST_DST" 2>/dev/null || true
    rm -f "$PLIST_DST"
    echo "✅ LaunchAgent 제거 완료"
}

_status() {
    if launchctl list | grep -q "$LABEL"; then
        echo "🟢 서비스 실행 중"
        launchctl list "$LABEL" 2>/dev/null || true
    else
        echo "🔴 서비스가 실행되고 있지 않습니다."
    fi
}

case "${1:-install}" in
    install)   _install   ;;
    uninstall) _uninstall ;;
    status)    _status    ;;
    *)
        echo "사용법: $0 [install|uninstall|status]"
        exit 1
        ;;
esac
