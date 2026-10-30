
"""
Catch-Up Letter - 정책 데이터 정규화

목적:
- 기존 SQLite 데이터 유지
- API 원본 JSON에서 대분류/중분류 추출
- 신청 기간 구분 코드 저장
- 복수 지역 코드 정리

주의:
코드 의미가 확인되지 않은 경우 임의로 해석하지 않는다.
"""

import json
from src.database import get_connection, init_database


def clean(value):
    """NULL과 빈 문자열을 None으로 통일한다."""
    if value is None:
        return None

    value = str(value).strip()
    return value or None


def split_region_codes(value):
    """쉼표로 연결된 지역 코드를 중복 없이 분리한다."""
    text = clean(value)

    if not text:
        return []

    return list(dict.fromkeys(
        code.strip()
        for code in text.split(",")
        if code.strip()
    ))


def normalize_database():
    """저장된 API 원본 정보를 정책 테이블에 반영한다."""

    init_database()

    with get_connection() as conn:

        # 기존 DB 컬럼 확인
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(policies)"
            )
        }

        # 기존 데이터는 유지하고 컬럼만 추가
        new_columns = {
            "category_detail": "TEXT",
            "application_period_code": "TEXT",
            "region_codes_json": "TEXT",
        }

        for column, data_type in new_columns.items():
            if column not in columns:
                conn.execute(
                    f"ALTER TABLE policies "
                    f"ADD COLUMN {column} {data_type}"
                )

        # 원본 API 데이터 읽기
        rows = conn.execute("""
            SELECT policy_id, raw_json
            FROM policy_raw_data
        """).fetchall()

        count = 0

        for policy_id, raw_json in rows:

            item = json.loads(raw_json)

            # 원본 API의 중분류
            category_detail = clean(
                item.get("mclsfNm")
            )

            # 신청 기간 구분 코드
            period_code = clean(
                item.get("aplyPrdSeCd")
            )

            # 지역 코드를 리스트로 정리
            region_codes = split_region_codes(
                item.get("zipCd")
            )

            conn.execute("""
                UPDATE policies
                SET
                    category_detail = ?,
                    application_period_code = ?,
                    region_codes_json = ?
                WHERE policy_id = ?
            """, (
                category_detail,
                period_code,
                json.dumps(
                    region_codes,
                    ensure_ascii=False
                ),
                policy_id,
            ))

            count += 1

    return count


if __name__ == "__main__":
    count = normalize_database()
    print(f"정책 정규화 완료: {count}건")
