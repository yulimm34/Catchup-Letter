"""팀 공통 예외. 함수 안에서 에러를 삼키지 말고 둘 중 하나로 raise한다."""


class RetryableError(Exception):
    """다시 시도하면 될 수도 있는 에러 (API 타임아웃, 429, 메일 서버 일시 오류)."""


class FatalError(Exception):
    """다시 해도 소용없는 에러 (필수 필드 누락, 잘못된 입력)."""
