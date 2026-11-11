"""정책 데이터 최종 형식 정리 (담당: 이가영)

수집 도구가 만든 정책을 팀이 합의한 20개 컬럼 형식으로 정리한다.
  - 컬럼 이름·구성을 합의안 그대로 맞추고, 그 외 컬럼은 내보내지 않는다.
  - category / employment / marital / income.type / apply_type 을 허용 값으로 맞춘다.
  - apply_end 가 기준일보다 지났으면 apply_type 을 "마감"으로 정한다.
  - 비어 있는 항목을 missing_fields 에 기록한다.

기준일: .env 의 TEST_BASE_DATE (YYYY-MM-DD). 없으면 한국 시간 오늘 날짜.
"""

import os
import re
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))     # 한국 시간 (서머타임 없음)

CATEGORIES = ["일자리", "주거", "교육·직업·훈련", "금융·복지·문화", "참여·기타"]
EMPLOYMENTS = ["미취업", "재직", "자영업", "프리랜서", "창업", "기타", "무관"]
MARITALS = ["무관", "미혼", "기혼"]
INCOME_TYPES = ["무관", "연소득", "중위소득", "기타"]
APPLY_TYPES = ["기간", "상시", "마감"]
DETAIL_KEYS = ["상세내용", "신청방법", "제출서류", "유의사항", "문의처"]

SCHEMA_KEYS = [
    "policy_id", "title", "source", "source_url", "category", "keywords", "region",
    "age_min", "age_max", "marital", "employment", "income", "apply_type",
    "apply_start", "apply_end", "details", "raw_text", "missing_fields",
    "summary", "collected_at",
]

# 메뉴 이름·API 분류명에 들어 있는 단어 → 합의한 5개 분야 (앞에 있는 규칙이 우선)
CATEGORY_RULES = [
    ("일자리", "일자리"), ("취업", "일자리"), ("창업", "일자리"),
    ("주거", "주거"),
    ("교육", "교육·직업·훈련"), ("훈련", "교육·직업·훈련"), ("직업", "교육·직업·훈련"),
    ("금융", "금융·복지·문화"), ("복지", "금융·복지·문화"), ("문화", "금융·복지·문화"),
    ("자립", "금융·복지·문화"), ("여가", "금융·복지·문화"), ("생활", "금융·복지·문화"),
    ("참여", "참여·기타"), ("권리", "참여·기타"), ("기타", "참여·기타"),
]

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def today_kst():
    return datetime.now(KST).date().isoformat()


def base_date():
    """마감 판정 기준일. TEST_BASE_DATE 가 있으면 그 날짜, 없으면 한국 시간 오늘."""
    value = (os.getenv("TEST_BASE_DATE") or "").strip()
    return value if DATE_PATTERN.match(value) else today_kst()


def to_categories(names):
    """['청년 일자리 지원'] / ['일자리'] / ['복지문화'] → 합의한 분야 값 리스트."""
    result = []
    for name in names or []:
        if name in CATEGORIES:
            found = name
        else:
            found = next((cat for word, cat in CATEGORY_RULES if word in str(name)), None)
        if found and found not in result:
            result.append(found)
    return result


def _date_or_none(value):
    return value if isinstance(value, str) and DATE_PATTERN.match(value) else None


def _int_or_none(value):
    try:
        return int(value) if value is not None and str(value).strip() != "" else None
    except (TypeError, ValueError):
        return None


def _allowed_list(values, allowed):
    picked = [v for v in (values or []) if v in allowed]
    return list(dict.fromkeys(picked)) or None


def finalize(policy):
    """수집 도구가 만든 정책 1건 → 합의 형식 20개 컬럼."""
    missing = set(policy.get("missing_fields") or [])

    details = {key: str((policy.get("details") or {}).get(key) or "") for key in DETAIL_KEYS}
    income_in = policy.get("income") or {}
    income = {
        "text": income_in.get("text") or "",
        "type": income_in.get("type") if income_in.get("type") in INCOME_TYPES else None,
        "value": _int_or_none(income_in.get("value")),
    }

    apply_start = _date_or_none(policy.get("apply_start"))
    apply_end = _date_or_none(policy.get("apply_end"))
    apply_type = policy.get("apply_type") if policy.get("apply_type") in APPLY_TYPES else None
    if apply_end and apply_end < base_date():
        apply_type = "마감"                       # 신청 마감일이 기준일보다 지남

    region = policy.get("region") or None
    marital = policy.get("marital") if policy.get("marital") in MARITALS else None
    employment = _allowed_list(policy.get("employment"), EMPLOYMENTS)

    result = {
        "policy_id": policy["policy_id"],
        "title": policy.get("title") or "",
        "source": policy.get("source") or "",
        "source_url": policy.get("source_url") or "",
        "category": to_categories(policy.get("category")),
        "keywords": list(policy.get("keywords") or [])[:5],
        "region": region,
        "age_min": _int_or_none(policy.get("age_min")),
        "age_max": _int_or_none(policy.get("age_max")),
        "marital": marital,
        "employment": employment,
        "income": income,
        "apply_type": apply_type,
        "apply_start": apply_start,
        "apply_end": apply_end,
        "details": details,
        "raw_text": policy.get("raw_text") or "",
        "missing_fields": [],
        "summary": policy.get("summary"),
        "collected_at": _date_or_none(policy.get("collected_at")) or today_kst(),
    }

    # 누락 기록 (공통 규칙: 원문에 언급이 없으면 null + missing_fields)
    for field in ("region", "marital", "employment", "apply_type"):
        if result[field] is None:
            missing.add(field)
    if apply_type == "기간":
        if apply_start is None:
            missing.add("apply_start")
        if apply_end is None:
            missing.add("apply_end")
    elif apply_type == "상시":
        missing.discard("apply_start")            # 상시 모집은 날짜가 없는 것이 정상
        missing.discard("apply_end")
    for key in DETAIL_KEYS:
        if not details[key]:
            missing.add(f"details.{key}")
    if not income["text"] and income["type"] is None:
        missing.add("income")
    for field in ("title", "source_url", "raw_text"):
        if not result[field]:
            missing.add(field)

    allowed = set(SCHEMA_KEYS) | {"income"} | {f"details.{k}" for k in DETAIL_KEYS}
    result["missing_fields"] = sorted(m for m in missing if m in allowed)
    return {key: result[key] for key in SCHEMA_KEYS}
