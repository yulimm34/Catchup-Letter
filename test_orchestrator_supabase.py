
"""
CATCH UP - Orchestrator Supabase 조회 테스트

목적:
    기존 Streamlit의 Supabase 설정을 활용해
    정책 테이블과 수집 기록을 읽을 수 있는지 확인

주의:
    DB 데이터를 수정하거나 삭제하지 않음
    OpenAI API 호출 없음
    이메일 발송 없음
"""

from pathlib import Path
import tomllib

from supabase import create_client

# 1. Streamlit Supabase 설정 읽기
secrets_path = Path(".streamlit/secrets.toml")

if not secrets_path.exists():
    raise FileNotFoundError(
        "Streamlit secrets.toml 파일이 없습니다."
    )

with secrets_path.open("rb") as file:
    secrets = tomllib.load(file)

supabase_settings = secrets["supabase"]

url = supabase_settings["url"]
key = supabase_settings["key"]

# 2. Supabase 클라이언트 생성
client = create_client(url, key)

# 3. policies 조회
print()
print("=== 정책 데이터 조회 ===")

policy_response = (
    client
    .table("policies")
    .select(
        "policy_id, title, source",
        count="exact",
    )
    .limit(3)
    .execute()
)

print(
    "정책 조회 가능:",
    bool(policy_response.data)
)

print(
    "조회 가능한 정책 수:",
    policy_response.count
)

for policy in policy_response.data or []:
    print(
        "정책:",
        policy.get("title"),
    )

# 4. policy_refresh_runs 조회
print()
print("=== 수집 기록 조회 ===")

run_response = (
    client
    .table("policy_refresh_runs")
    .select(
        "updated_at, saved"
    )
    .order(
        "updated_at",
        desc=True,
    )
    .limit(1)
    .execute()
)

if run_response.data:
    latest = run_response.data[0]

    print(
        "최근 수집 시각:",
        latest.get("updated_at")
    )

    print(
        "최근 저장 정책 수:",
        latest.get("saved")
    )

else:
    print(
        "수집 기록을 조회할 수 없거나 "
        "접근 권한이 없습니다."
    )


print()
print("읽기 전용 테스트 종료")