# 온통청년 API를 요청하고, 응답을 SQLite 저장 형식으로 변환하는 역할
"""
Catch-Up Letter - 온통청년 공식 API 연동

역할:
1. API 인증키 확인
2. 공식 정책 목록 요청
3. JSON 응답 구조 검증
4. 수집 데이터 표준화

주의:
- 인증키는 .env에서 읽는다.
- 원본에 없는 정보는 추측하지 않는다.
- API 오류 시 빈 정책 목록을 성공으로 처리하지 않는다.
"""

import os
import requests

from dotenv import load_dotenv

load_dotenv()

API_URL = "https://www.youthcenter.go.kr/go/ythip/getPlcy"


def as_text(value):
    """None 또는 빈 문자열을 정리한다."""
    if value is None:
        return None

    value = str(value).strip()
    return value or None


def as_int(value):
    """숫자로 변환할 수 없는 값은 None으로 처리한다."""
    try:
        if value is None or str(value).strip() == "":
            return None

        number = int(value)

        # 연령 제한이 없는 정책의 0 등은
        # 실제 나이로 확정하지 않는다.
        return number if number > 0 else None

    except (ValueError, TypeError):
        return None


def normalize_policy(item):
    """
    온통청년 API 데이터를 내부 DB 구조로 변환한다.

    API 원본 필드는 raw_data에 그대로 보관한다.
    """

    policy_id = as_text(item.get("plcyNo"))
    name = as_text(item.get("plcyNm"))

    if not policy_id or not name:
        return None

    return {
        "policy_id": policy_id,
        "policy_name": name,
        "region": as_text(item.get("zipCd")),
        "min_age": as_int(item.get("sprtTrgtMinAge")),
        "max_age": as_int(item.get("sprtTrgtMaxAge")),
        "category": as_text(item.get("lclsfNm")),
        "support_content": as_text(item.get("plcySprtCn")),

        # API의 신청 기간은 별도 원문 컬럼에 보관한다.
        # 구조가 확인되기 전에는 날짜를 임의로 분리하지 않는다.
        "application_start": None,
        "application_end": None,
        "application_period_text": as_text(
            item.get("aplyYmd")
        ),

        "eligibility_text": as_text(
            item.get("addAplyQlfcCndCn")
        ),

        "source_url": (
            as_text(item.get("refUrlAddr1"))
            or as_text(item.get("refUrlAddr2"))
            or as_text(item.get("aplyUrlAddr"))
        ),

        "raw_data": item,
    }


def fetch_policies(page=1, page_size=20):
    """
    온통청년에서 정책 목록 한 페이지를 수집한다.

    반환값:
        정규화된 정책 목록

    API 오류:
        RuntimeError 발생
    """

    api_key = os.getenv("YOUTH_POLICY_API_KEY")

    if not api_key:
        raise RuntimeError(
            ".env에 YOUTH_POLICY_API_KEY가 없습니다. "
            "온통청년 공식 API 인증키를 발급받아 설정하세요."
        )

    params = {
        "apiKeyNm": api_key,
        "pageNum": page,
        "pageSize": page_size,
        "pageType": "1",
        "rtnType": "json",
    }

    # HTTP 요청 실행
    response = requests.get(
        API_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    # JSON이 아닌 오류 페이지가 반환될 수 있다.
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(
            "API에서 JSON 대신 다른 형식의 응답을 받았습니다. "
            "인증키와 API 주소를 확인하세요."
        ) from exc

    if not isinstance(payload, dict):
        raise RuntimeError("API 응답 구조가 올바르지 않습니다.")

    # 성공 메시지 또는 코드 확인
    result_code = str(payload.get("resultCode", "")).strip()
    result_message = str(payload.get("resultMessage", ""))

    # 코드 체계가 변경될 수 있으므로 미확인 코드는
    # 성공으로 간주하지 않는다.
    if result_code not in ("0", "00", "200", "SUCCESS"):
        raise RuntimeError(
            f"API 응답 확인 필요: "
            f"code={result_code}, message={result_message}"
        )

    result = payload.get("result")

    if not isinstance(result, dict):
        raise RuntimeError(
            "API result 필드를 확인할 수 없습니다."
        )

    raw_list = result.get("youthPolicyList")

    if raw_list is None:
        raise RuntimeError(
            "API youthPolicyList 필드가 없습니다."
        )

    if isinstance(raw_list, dict):
        raw_list = [raw_list]

    if not isinstance(raw_list, list):
        raise RuntimeError(
            "정책 목록이 예상한 리스트 형식이 아닙니다."
        )

    normalized = []

    for item in raw_list:
        if not isinstance(item, dict):
            continue

        policy = normalize_policy(item)

        if policy:
            normalized.append(policy)

    return normalized
