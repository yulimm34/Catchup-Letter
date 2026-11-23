
"""
CATCH UP - 사용자별 소식지 설정 관리

Supabase 테이블:
    public.newsletter_preferences

기능:
    - 로그인 사용자 확인
    - 소식지 설정 조회
    - 소식지 설정 저장 및 수정
    - 기본값 반환

주의:
    이 파일은 메일을 발송하지 않습니다.
    메일 발송 Agent가 사용할 설정만 관리합니다.
"""

from datetime import datetime, timezone

from src.supabase_client import get_supabase
from src.user_preferences import get_current_user_id

TABLE_NAME = "newsletter_preferences"

# 1. 기본 설정
DEFAULT_NEWSLETTER_SETTINGS = {
    "frequency": "monthly",
    "newsletter_type": "layout_3",
    #"newsletter_type": "detailed",
    "delivery_time": "08:00",
    "email_enabled": False,
}

FREQUENCY_OPTIONS = {
    "monthly": "1달에 1번",
    "biweekly": "격주로 1번",
}

NEWSLETTER_TYPE_OPTIONS = {
    "layout_3": "3개 레이아웃",
    "layout_4": "4개 레이아웃",
    "layout_5": "5개 레이아웃",
    #"detailed": "소식지 1안 (상세형)",
    #"simple": "소식지 2안 (간결형)",
}

DELIVERY_TIME_OPTIONS = {
    "08:00": "오전 8시",
    "17:00": "오후 5시",
}

# 2. 사용자 확인
def require_user_id():
    """
    현재 로그인한 사용자의 UUID 반환.

    로그인하지 않은 경우 오류 발생.
    """

    user_id = get_current_user_id()

    if not user_id:
        raise PermissionError(
            "소식지 설정은 로그인 후 이용할 수 있습니다."
        )

    return user_id

# 3. 소식지 설정 조회
def get_newsletter_preferences():
    """
    로그인 사용자의 소식지 설정을 조회한다.

    저장된 설정이 없으면 기본값 반환.

    DB 조회 오류는 예외로 전달하여
    설정이 없는 경우와 오류를 구분한다.
    """

    user_id = require_user_id()

    supabase = get_supabase()

    response = (
        supabase
        .table(TABLE_NAME)
        .select(
            "frequency, newsletter_type, "
            "delivery_time, email_enabled, updated_at"
        )
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )

    rows = response.data or []

    if not rows:
        return DEFAULT_NEWSLETTER_SETTINGS.copy()

    data = rows[0]

    settings = DEFAULT_NEWSLETTER_SETTINGS.copy()

    for key in settings:
        if data.get(key) is not None:
            settings[key] = data[key]

    return settings

# 4. 입력값 검사
def validate_newsletter_settings(settings):
    """
    저장할 설정의 형식을 검증한다.
    """

    frequency = settings.get(
        "frequency",
        "monthly",
    )

    newsletter_type = settings.get(
        "newsletter_type",
        "layout_3",
        #"detailed",
    )

    delivery_time = settings.get(
        "delivery_time",
        "08:00",
    )

    email_enabled = settings.get(
        "email_enabled",
        False,
    )

    if frequency not in FREQUENCY_OPTIONS:
        raise ValueError(
            "올바른 소식지 주기를 선택해 주세요."
        )

    if newsletter_type not in NEWSLETTER_TYPE_OPTIONS:
        raise ValueError(
            "올바른 소식지 유형을 선택해 주세요."
        )

    if delivery_time not in DELIVERY_TIME_OPTIONS:
        raise ValueError(
            "올바른 수신 시간을 선택해 주세요."
        )

    if not isinstance(email_enabled, bool):
        raise ValueError(
            "이메일 수신 여부는 참 또는 거짓이어야 합니다."
        )

    return {
        "frequency": frequency,
        "newsletter_type": newsletter_type,
        "delivery_time": delivery_time,
        "email_enabled": email_enabled,
    }

# 5. 소식지 설정 저장
def save_newsletter_preferences(settings):
    """
    로그인 사용자 소식지 설정 저장.

    기존 설정이 있으면 UPDATE,
    없으면 INSERT를 수행한다.
    """

    user_id = require_user_id()

    validated = validate_newsletter_settings(
        settings
    )

    payload = {
        "user_id": user_id,
        **validated,
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
    }

    supabase = get_supabase()

    response = (
        supabase
        .table(TABLE_NAME)
        .upsert(
            payload,
            on_conflict="user_id",
        )
        .execute()
    )

    rows = response.data or []

    if not rows:
        raise RuntimeError(
            "소식지 설정 저장 결과를 확인하지 못했습니다."
        )

    return rows[0]

# 6. 수신 여부 확인
def is_newsletter_enabled():
    """
    로그인 사용자가 이메일 수신에 동의했는지 확인.

    조회 실패는 예외를 발생시키며,
    메일 발송 동의로 간주하지 않는다.
    """

    settings = get_newsletter_preferences()

    return settings["email_enabled"] is True