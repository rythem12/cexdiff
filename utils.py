"""
공유 유틸리티 함수.
여러 모듈에서 공통으로 사용하는 포맷 헬퍼.
keyboards.py / handlers.py 양쪽에서 동일하게 사용.
"""


def fmt_duration(seconds: int) -> str:
    """초를 사람이 읽기 좋은 한국어 시간 문자열로 변환."""
    if seconds < 3600:
        return f"{seconds // 60}분"
    h, rem = divmod(seconds, 3600)
    return f"{h}시간" if rem == 0 else f"{h}시간 {rem // 60}분"


def fmt_interval(seconds: int) -> str:
    """스캔 주기(초)를 한국어 문자열로 변환."""
    return f"{seconds}초" if seconds < 60 else f"{seconds // 60}분"
