
"""
CATCH UP - 정책 데이터베이스 관리

현재 구조
---------
1. Supabase public.policies에서 정책 조회
2. Supabase 정책 필드를 기존 Streamlit UI 형식으로 변환
3. 기존 SQLite 테이블과 저장 함수 유지

중요:
- UI 파일은 수정하지 않는다.
- get_policies()의 반환 형식은 기존과 동일하게
  list[dict]를 유지한다.
- Supabase 조회 실패 시 SQLite 데이터로
  조용히 대체하지 않는다.
"""

import json
import logging
import re
import sqlite3

from pathlib import Path
from datetime import datetime, timezone

from src.supabase_client import get_supabase

# 1. 기본 설정
BASE_DIR = Path(__file__).resolve().parents[1]

DB_PATH = BASE_DIR / "data" / "catchup_letter.db"

SUPABASE_POLICY_TABLE = "policies"

# Supabase 페이지별 조회 개수
PAGE_SIZE = 500

logger = logging.getLogger(__name__)

# 2. 데이터 변환 보조 함수
def clean_text(value, default=None):
    """None, 빈 문자열, 문자열 'null' 등을 정리한다."""

    if value is None:
        return default

    if isinstance(value, str):
        value = value.strip()

        if value.lower() in ("", "none", "null", "nan"):
            return default

        return value

    if isinstance(value, (int, float)):
        return str(value)

    return default


def clean_int(value):
    """정수로 변환 가능한 값만 정수로 반환한다."""

    if value is None or isinstance(value, bool):
        return None

    try:
        number = int(value)

        return number if number >= 0 else None

    except (TypeError, ValueError):
        return None


def clean_list(value):
    """
    JSONB 배열을 문자열 리스트로 변환한다.

    예:
        ["주거", "금융"] -> ["주거", "금융"]
        "주거" -> ["주거"]
        None -> []
    """

    if value is None:
        return []

    if isinstance(value, list):
        result = []

        for item in value:
            if isinstance(item, str):
                text = clean_text(item)

                if text:
                    result.append(text)

        return result

    if isinstance(value, str):
        text = value.strip()

        if not text:
            return []

        # JSON 배열이 문자열로 들어온 경우
        if text.startswith("["):
            try:
                parsed = json.loads(text)

                if isinstance(parsed, list):
                    return clean_list(parsed)
            except json.JSONDecodeError:
                pass

        return [text]

    return []


def list_to_text(value):
    """
    기존 UI의 문자열 필드와 호환되도록
    JSONB 배열을 문자열로 변환한다.

    예:
        ["주거"] -> "주거"
        ["일자리", "주거"] -> "일자리, 주거"
    """

    values = clean_list(value)

    return ", ".join(values) if values else None


def clean_date(value):
    """
    날짜가 정상적인 경우 YYYY-MM-DD 문자열을 반환한다.
    확인할 수 없는 날짜는 None을 유지한다.
    """

    if value is None:
        return None

    if isinstance(value, datetime):
        return value.date().isoformat()

    text = clean_text(value)

    if not text:
        return None

    # YYYY-MM-DD 또는 ISO 형식
    match = re.match(
        r"^(\d{4})-(\d{2})-(\d{2})",
        text,
    )

    if match:
        try:
            return datetime.strptime(
                match.group(0),
                "%Y-%m-%d",
            ).date().isoformat()
        except ValueError:
            return None

    # YYYYMMDD
    if re.fullmatch(r"\d{8}", text):
        try:
            return datetime.strptime(
                text,
                "%Y%m%d",
            ).date().isoformat()
        except ValueError:
            return None

    return None


def extract_detail_text(details):
    """
    details JSONB에서 표시할 설명을 추출한다.

    컬럼 구조가 확정되지 않은 항목은
    임의로 내용을 만들어 내지 않는다.
    """

    if details is None:
        return None

    if isinstance(details, str):
        return clean_text(details)

    if isinstance(details, dict):

        preferred_keys = [
            "상세내용",
            "지원내용",
            "정책내용",
            "사업내용",
            "내용",
            "description",
            "support_content",
        ]

        for key in preferred_keys:
            value = details.get(key)

            if isinstance(value, str):
                text = clean_text(value)

                if text:
                    return text

        # 위 항목이 없으면 사용 가능한 설명 필드 검색
        for key, value in details.items():

            if any(
                word in str(key)
                for word in [
                    "내용", "설명", "지원", "사업"
                ]
            ):
                if isinstance(value, str):
                    text = clean_text(value)

                    if text:
                        return text

    return None


def build_period_text(start, end, raw_text=None):
    """
    정책 신청기간 텍스트 구성.

    실제 신청일이 있는 경우에만 날짜를 표시한다.
    날짜가 없으면 기존 원문에서 신청기간을
    임의로 추측하지 않는다.
    """

    if start and end:
        return f"{start} ~ {end}"

    if start:
        return f"{start} ~ 종료일 확인 필요"

    if end:
        return f"시작일 확인 필요 ~ {end}"

    return "공식 공고 확인 필요"


def build_eligibility_text(row):
    """
    구조화된 자격 필드를 기존 UI의
    eligibility_text 문자열로 변환한다.

    '무관'은 제한이 없는 조건이라는 뜻으로
    가능한 한 원래 표현을 유지한다.
    """

    parts = []

    age_min = clean_int(row.get("age_min"))
    age_max = clean_int(row.get("age_max"))

    if age_min is not None and age_max is not None:
        parts.append(
            f"연령: 만 {age_min}~{age_max}세"
        )

    elif age_min is not None:
        parts.append(
            f"연령: 만 {age_min}세 이상"
        )

    elif age_max is not None:
        parts.append(
            f"연령: 만 {age_max}세 이하"
        )

    field_mapping = [
        ("region", "지역"),
        ("employment", "취업상태"),
        ("education", "학력"),
        ("major", "전공"),
        ("special_target", "특화대상"),
    ]

    for field, label in field_mapping:
        value = list_to_text(row.get(field))

        if value:
            parts.append(f"{label}: {value}")

    marital = clean_text(row.get("marital"))

    if marital:
        parts.append(f"혼인여부: {marital}")

    income = row.get("income")

    if isinstance(income, dict):
        income_text = clean_text(
            income.get("text")
        )

        if income_text:
            parts.append(
                f"소득: {income_text}"
            )

    return "\n".join(parts) or None

# 3. Supabase 데이터를 기존 UI 형식으로 변환
def normalize_supabase_policy(row):
    """
    Supabase public.policies의 한 행을
    기존 정책 검색 페이지가 사용하는 형식으로 변환한다.
    """

    if not isinstance(row, dict):
        return None

    policy_id = clean_text(row.get("policy_id"))

    policy_name = clean_text(row.get("title"))

    if not policy_id or not policy_name:
        return None

    start = clean_date(row.get("apply_start"))
    end = clean_date(row.get("apply_end"))

    details = row.get("details")

    description = extract_detail_text(details)

    raw_text = clean_text(row.get("raw_text"))

    support_content = (
        description
        or raw_text
        or "지원 내용은 공식 공고를 확인해 주세요."
    )

    category = list_to_text(
        row.get("category")
    )

    region = list_to_text(
        row.get("region")
    )

    eligibility = build_eligibility_text(row)

    # 기존 검색 페이지와 호환되는 구조
    return {
        "policy_id": policy_id,
        "policy_name": policy_name,

        "region": region,

        "min_age": clean_int(
            row.get("age_min")
        ),

        "max_age": clean_int(
            row.get("age_max")
        ),

        "category": category,

        "support_content": support_content,

        "application_start": start,
        "application_end": end,

        "application_period_text": build_period_text(
            start,
            end,
            raw_text,
        ),

        "eligibility_text": eligibility,

        "source_url": clean_text(
            row.get("source_url")
        ),

        # 검색/매칭 에이전트에서
        # 나중에 활용할 수 있는 추가 정보
        "keywords": clean_list(
            row.get("keywords")
        ),

        "employment": clean_list(
            row.get("employment")
        ),

        "education": clean_list(
            row.get("education")
        ),

        "major": clean_list(
            row.get("major")
        ),

        "special_target": clean_list(
            row.get("special_target")
        ),

        "marital": clean_text(
            row.get("marital")
        ),

        "income": row.get("income"),

        "apply_type": clean_text(
            row.get("apply_type")
        ),

        "details": details,

        "missing_fields": row.get(
            "missing_fields"
        ),

        "summary": row.get("summary"),

        "raw_text": raw_text,

        "collected_at": row.get(
            "collected_at"
        ),

        "updated_at": row.get(
            "refreshed_at"
        ),
    }

# 4. Supabase 정책 전체 조회
def fetch_supabase_policies():
    """
    Supabase public.policies에서 모든 정책을 조회한다.

    한 번에 최대 PAGE_SIZE건씩 조회한다.
    데이터가 증가해도 페이지를 순회한다.

    조회 실패 시 오류를 발생시킨다.
    """

    supabase = get_supabase()

    all_rows = []
    offset = 0

    while True:

        response = (
            supabase
            .table(SUPABASE_POLICY_TABLE)
            .select("*")
            .order("policy_id")
            .range(
                offset,
                offset + PAGE_SIZE - 1,
            )
            .execute()
        )

        rows = response.data

        if rows is None:
            raise RuntimeError(
                "Supabase 정책 조회 결과가 없습니다."
            )

        if not isinstance(rows, list):
            raise RuntimeError(
                "Supabase 정책 응답 형식이 올바르지 않습니다."
            )

        all_rows.extend(rows)

        if len(rows) < PAGE_SIZE:
            break

        offset += PAGE_SIZE

    return all_rows


def get_policies():
    """
    기존 정책 검색 페이지에서 사용하는 함수.

    반환:
        list[dict]

    정책 조회 대상:
        Supabase public.policies

    기존 페이지의 호출 코드는 변경할 필요가 없다.
    """

    try:
        raw_rows = fetch_supabase_policies()

    except Exception as exc:
        logger.exception(
            "Supabase 정책 조회 실패"
        )

        raise RuntimeError(
            "Supabase 정책 데이터를 조회하지 못했습니다. "
            "연결 설정과 정책 테이블의 읽기 권한을 확인해 주세요."
        ) from exc

    policies = []

    for row in raw_rows:

        policy = normalize_supabase_policy(row)

        if policy is not None:
            policies.append(policy)

    logger.info(
        "Supabase 정책 조회 완료: 원본 %s건, 유효 %s건",
        len(raw_rows),
        len(policies),
    )

    return policies


def count_supabase_policies():
    """Supabase에 조회 가능한 정책 개수를 반환한다."""

    return len(fetch_supabase_policies())

# 5. 기존 SQLite 연결
def get_connection():
    """기존 SQLite 데이터베이스에 연결한다."""

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    conn = sqlite3.connect(DB_PATH)

    conn.execute(
        "PRAGMA foreign_keys = ON"
    )

    return conn

# 6. 기존 SQLite 테이블 생성
def init_database():
    """기존 데이터를 삭제하지 않고 테이블을 생성한다."""

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS policies (
                policy_id TEXT PRIMARY KEY,
                policy_name TEXT NOT NULL,
                region TEXT,
                min_age INTEGER,
                max_age INTEGER,
                category TEXT,
                support_content TEXT,
                application_start TEXT,
                application_end TEXT,
                eligibility_text TEXT,
                source_url TEXT,
                collected_at TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        existing_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(policies)"
            )
        }

        if "application_period_text" not in existing_columns:

            conn.execute("""
                ALTER TABLE policies
                ADD COLUMN application_period_text TEXT
            """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS policy_raw_data (
                policy_id TEXT PRIMARY KEY,
                raw_json TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                FOREIGN KEY (policy_id)
                    REFERENCES policies(policy_id)
            )
        """)

# 7. 기존 SQLite 정책 개수
def count_policies():
    """기존 SQLite에 저장된 정책 수를 반환한다."""

    init_database()

    with get_connection() as conn:

        result = conn.execute(
            "SELECT COUNT(*) FROM policies"
        ).fetchone()

        return result[0]

# 8. 기존 SQLite 정책 조회
def get_sqlite_policies():
    """
    기존 SQLite 정책을 조회한다.

    현재 웹사이트는 이 함수를 사용하지 않는다.
    백업 및 비교 테스트용으로 유지한다.
    """

    init_database()

    with get_connection() as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT *
            FROM policies
            ORDER BY policy_name
        """).fetchall()

        return [
            dict(row)
            for row in rows
        ]

# 9. 기존 SQLite 저장 함수
def save_policies(policies):
    """
    기존 SQLite 저장 기능.

    policy_id 기준 UPSERT를 수행하고
    원본 API JSON을 보관한다.

    기존 수집 스크립트와의 호환성을 위해 유지한다.
    """

    init_database()

    saved = 0

    fetched_at = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds")

    with get_connection() as conn:

        for policy in policies:

            if (
                not policy.get("policy_id")
                or not policy.get("policy_name")
            ):
                continue

            conn.execute("""
                INSERT INTO policies (
                    policy_id,
                    policy_name,
                    region,
                    min_age,
                    max_age,
                    category,
                    support_content,
                    application_start,
                    application_end,
                    eligibility_text,
                    source_url,
                    collected_at,
                    application_period_text
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(policy_id) DO UPDATE SET
                    policy_name = excluded.policy_name,
                    region = excluded.region,
                    min_age = excluded.min_age,
                    max_age = excluded.max_age,
                    category = excluded.category,
                    support_content = excluded.support_content,
                    application_start = excluded.application_start,
                    application_end = excluded.application_end,
                    eligibility_text = excluded.eligibility_text,
                    source_url = excluded.source_url,
                    collected_at = excluded.collected_at,
                    application_period_text =
                        excluded.application_period_text,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                policy["policy_id"],
                policy["policy_name"],
                policy.get("region"),
                policy.get("min_age"),
                policy.get("max_age"),
                policy.get("category"),
                policy.get("support_content"),
                policy.get("application_start"),
                policy.get("application_end"),
                policy.get("eligibility_text"),
                policy.get("source_url"),
                fetched_at,
                policy.get("application_period_text"),
            ))

            conn.execute("""
                INSERT INTO policy_raw_data (
                    policy_id,
                    raw_json,
                    fetched_at
                )
                VALUES (?, ?, ?)

                ON CONFLICT(policy_id) DO UPDATE SET
                    raw_json = excluded.raw_json,
                    fetched_at = excluded.fetched_at
            """, (
                policy["policy_id"],
                json.dumps(
                    policy.get("raw_data", {}),
                    ensure_ascii=False,
                ),
                fetched_at,
            ))

            saved += 1

    return saved

# 10. 파일 직접 실행 시
if __name__ == "__main__":

    init_database()

    print(
        f"SQLite 데이터베이스 준비 완료: {DB_PATH}"
    )

    print(
        "웹사이트 정책 조회 소스: "
        f"Supabase public.{SUPABASE_POLICY_TABLE}"
    )
