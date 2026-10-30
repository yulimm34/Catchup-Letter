# 신청 기간을 해석하는 모듈

"""
Catch-Up Letter - 청년정책 신청 기간 검토

주요 기능
1. API 신청 기간 원문에서 날짜 추출
2. 모집 예정 / 모집 중 / 모집 종료 / 확인 필요 구분
3. 판단 근거 및 추가 확인 메시지 반환

주의
- 신청 기간이 없으면 모집 중이라고 판단하지 않는다.
- API 기간 코드의 의미는 임의로 해석하지 않는다.
- 신청 기간과 실제 신청 자격은 별개의 조건이다.
"""

import re
from datetime import date, datetime


def parse_date(value):
    """YYYYMMDD 또는 YYYY-MM-DD 문자열을 날짜로 변환한다."""

    text = str(value).strip()

    for fmt in ("%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    return None


def review_application_status(policy, today=None):
    """
    정책 신청 기간을 분석한다.

    Parameters
    ----------
    policy : dict
        SQLite에 저장된 정책 데이터

    today : date, optional
        검토 기준일. 생략하면 실행 당일을 사용한다.

    Returns
    -------
    dict
        status: 모집 상태
        reason: 판단 이유
        start_date: 신청 시작일
        end_date: 신청 종료일
    """

    if today is None:
        today = date.today()

    raw_period = str(
        policy.get("application_period_text") or ""
    ).strip()

    period_code = str(
        policy.get("application_period_code") or ""
    ).strip()

    # YYYYMMDD 또는 YYYY-MM-DD 형식의 날짜 두 개 추출
    # 날짜 사이에는 ~ 또는 공백이 올 수 있다.
    matches = re.fullmatch(
        r"\s*(\d{8}|\d{4}-\d{2}-\d{2})"
        r"\s*~\s*"
        r"(\d{8}|\d{4}-\d{2}-\d{2})\s*",
        raw_period
    )

    if matches:
        start = parse_date(matches.group(1))
        end = parse_date(matches.group(2))

        if start is None or end is None or start > end:
            return {
                "status": "확인 필요",
                "reason": "신청 기간의 날짜가 올바르지 않습니다.",
                "start_date": None,
                "end_date": None,
            }

        if today < start:
            status = "모집 예정"
            reason = f"{start}부터 신청 기간이 시작됩니다."

        elif today > end:
            status = "모집 종료"
            reason = f"{end}에 표시된 신청 기간이 종료되었습니다."

        else:
            status = "모집 중"
            reason = (
                f"등록된 신청 기간({start} ~ {end})에 "
                "해당합니다. 실제 접수 상태는 공식 공고를 확인하세요."
            )

        return {
            "status": status,
            "reason": reason,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        }

    # 원문이 없거나 날짜 형식이 불명확한 경우
    if not raw_period:
        reason = (
            "신청 기간 원문이 등록되지 않았습니다. "
            "공식 안내 페이지에서 접수 상태를 확인해야 합니다."
        )

    else:
        reason = (
            f"신청 기간 원문({raw_period})을 자동 해석할 수 없습니다. "
            "공식 공고문 확인이 필요합니다."
        )

    if period_code:
        reason += f" (API 기간 구분 코드: {period_code})"

    return {
        "status": "확인 필요",
        "reason": reason,
        "start_date": None,
        "end_date": None,
    }
