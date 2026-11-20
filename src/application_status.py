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
    정책 신청 상태를 7단계 우선순위로 판단한다.

    status: 기존 코드와 호환되는 모집 상태
    badge: 화면에 표시할 5종류 배지
    reason: 판단 근거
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

    # 날짜 형식: YYYYMMDD, YYYY-MM-DD, YYYY.MM.DD
    date_pattern = (
        r"(?<!\d)(?:19|20)\d{2}[-./]\d{1,2}[-./]\d{1,2}(?!\d)"
        r"|(?<!\d)(?:19|20)\d{6}(?!\d)"
    )

    def extract_dates(text):
        found = []

        for value in re.findall(date_pattern, str(text or "")):
            normalized = re.sub(r"[./]", "-", value)

            parsed = parse_date(normalized)

            if parsed is not None:
                found.append(parsed)

        return found

    def result(status, badge, reason, start=None, end=None):
        return {
            "status": status,
            "badge": badge,
            "reason": reason,
            "start_date": start.isoformat() if start else None,
            "end_date": end.isoformat() if end else None,
        }

    # 1. 신청 날짜가 있으면 가장 먼저 판단

    # 실제 DB에서 전달된 신청 시작일·종료일 우선 사용
    start_value = policy.get("application_start")
    end_value = policy.get("application_end")

    start_date = (
        start_value
        if isinstance(start_value, date)
        else parse_date(start_value) if start_value
        else None
    )

    end_date = (
        end_value
        if isinstance(end_value, date)
        else parse_date(end_value) if end_value
        else None
    )

    if start_date is not None and end_date is not None:
        application_dates = [start_date, end_date]
    else:
        application_dates = extract_dates(raw_period)


    if len(application_dates) >= 2:
        start = application_dates[0]
        end = application_dates[1]

        if start <= end:
            if today < start:
                return result(
                    "모집 예정", "예정",
                    "신청 시작일 이전입니다.", start, end
                )

            if today > end:
                return result(
                    "모집 종료", "마감",
                    "신청 마감일이 지났습니다.", start, end
                )

            remaining = (end - today).days
            badge = "D-DAY" if remaining == 0 else f"D-{remaining}"

            return result(
                "모집 중", badge,
                "현재 신청기간에 해당합니다.", start, end
            )

    # 2. 상시 신청기간 코드
    if period_code == "0057002":
        return result(
            "모집 중", "상시",
            "신청기간 구분 코드가 상시입니다."
        )

    # 3. 종료 및 마감 문구
    if any(word in raw_period for word in (
        "소진으로", "종료되었", "마감되었"
    )):
        return result(
            "모집 종료", "마감",
            "신청 종료 문구가 확인되었습니다."
        )

    # 4. 모집 예정 문구
    if any(word in raw_period for word in (
        "모집 예정", "오픈 예정", "공고 예정"
    )):
        return result(
            "모집 예정", "예정",
            "모집 예정 문구가 확인되었습니다."
        )

    # 5. 상시 모집 문구
    if any(word in raw_period for word in (
        "상시", "연중", "소진 시까지"
    )):
        return result(
            "모집 중", "상시",
            "상시 신청 가능 문구가 확인되었습니다."
        )

    # 6. 신청 정보 없이 운영기간만 있는 경우
    operation_period = str(
        policy.get("operation_period_text")
        or policy.get("business_period_text")
        or ""
    ).strip()

    if not raw_period and period_code != "0057002":
        operation_dates = extract_dates(operation_period)

        if len(operation_dates) >= 2:
            start = operation_dates[0]
            end = operation_dates[1]

            if start <= end:
                if today > end:
                    return result(
                        "모집 종료", "마감",
                        "운영기간이 종료되었습니다."
                    )

                if today < start:
                    return result(
                        "모집 예정", "예정",
                        "운영기간 시작 전입니다."
                    )

                return result(
                    "확인 필요", "확인필요",
                    "운영 중이지만 신청 가능 여부는 불명확합니다."
                )

    # 7. 나머지는 확인 필요
    return result(
        "확인 필요", "확인필요",
        "신청 가능 여부를 판단할 정보가 부족합니다."
    )
