
"""
Catch-Up Letter - SQLite 데이터베이스 관리

역할:
1. 정책 테이블 생성
2. 공식 청년정책 API 데이터 저장
3. 정책 ID 기준 중복 제거 및 업데이트
4. API 원본 JSON 보관
5. 저장된 정책 조회
"""

import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "catchup_letter.db"


def get_connection():
    """SQLite 데이터베이스에 연결한다."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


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

        # 신청 기간은 API에서 단일 텍스트로 제공될 수 있으므로
        # 시작일·종료일을 임의로 추측하지 않고 원문을 저장한다.
        existing_columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(policies)")
        }

        if "application_period_text" not in existing_columns:
            conn.execute("""
                ALTER TABLE policies
                ADD COLUMN application_period_text TEXT
            """)

        # 원본 API 응답은 별도 테이블에 저장한다.
        # 향후 데이터 정제 및 근거 검증에 활용할 수 있다.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS policy_raw_data (
                policy_id TEXT PRIMARY KEY,
                raw_json TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                FOREIGN KEY (policy_id)
                    REFERENCES policies(policy_id)
            )
        """)


def count_policies():
    """등록된 정책 개수를 반환한다."""
    init_database()

    with get_connection() as conn:
        result = conn.execute(
            "SELECT COUNT(*) FROM policies"
        ).fetchone()

        return result[0]


def get_policies():
    """등록된 정책을 리스트 형태로 반환한다."""
    init_database()

    with get_connection() as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT *
            FROM policies
            ORDER BY policy_name
        """).fetchall()

        return [dict(row) for row in rows]


def save_policies(policies):
    """
    공식 API에서 정규화한 정책 목록을 저장한다.

    policy_id를 기준으로 같은 정책이 있으면 갱신하고,
    처음 수집한 정책이면 새로 추가한다.

    전체 데이터는 하나의 트랜잭션으로 처리한다.
    """

    init_database()
    saved = 0

    fetched_at = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds")

    with get_connection() as conn:

        for policy in policies:

            # 기본 식별 정보가 없는 데이터는 저장하지 않는다.
            if not policy.get("policy_id") or not policy.get("policy_name"):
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
                    ensure_ascii=False
                ),
                fetched_at,
            ))

            saved += 1

    return saved


if __name__ == "__main__":
    init_database()
    print(f"데이터베이스 준비 완료: {DB_PATH}")
