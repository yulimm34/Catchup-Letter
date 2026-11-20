"""정책 저장소 (담당: 이가영 · DB 연결: 이유림)

수집 트리거가 정제한 정책을 저장하고, 검색 트리거·화면·메일이 꺼내 쓰는 곳.
저장 위치는 STORE_BACKEND 로 고른다. 기본은 파일(data/policy_store_gayeong.json),
클라우드 예약 실행에서는 supabase. 나머지 코드는 저장 위치와 관계없이 그대로 동작한다.

저장 형식 (매일 00:00 전체 교체)
  {
    "updated_at": "2026-11-12T00:00:05+09:00", # 마지막 갱신 시각 (한국 시간)
    "base_date": "2026-11-12",                # 마감 판정 기준일
    "mode": "전체 교체",
    "sources": {"온통청년": {"count", "replaced", "note"}, "은평구청": {...}},   # 출처별 결과
    "policies": [ 합의 23개 컬럼 정책, ... ]
  }
"""

import json
import os

from dotenv import load_dotenv

load_dotenv()      # 화면(Streamlit)에서 먼저 불려도 .env 의 비밀 키를 읽고 연결하도록

from src.agents_gayeong import region_names

STORE_PATH = os.path.join("data", "policy_store_gayeong.json")


# ---------------------------------------------------------------
# 읽기·쓰기 — 저장 위치 선택
#   STORE_BACKEND=file      (기본) data/policy_store_gayeong.json 파일
#   STORE_BACKEND=supabase  Supabase DB (클라우드 예약 실행용)
#                           필요: SUPABASE_URL, SUPABASE_KEY, 테이블은 docs/supabase_policy_tables.sql
# ---------------------------------------------------------------

def backend():
    return os.getenv("STORE_BACKEND", "supabase").strip().lower()      # 실행할 때마다 읽음 (.env 로딩 순서와 무관)


POLICY_TABLE = os.getenv("POLICY_TABLE", "policies")
RUN_TABLE = os.getenv("REFRESH_RUN_TABLE", "policy_refresh_runs")
PAGE = 1000          # Supabase 한 번에 읽는 최대 건수
BATCH = 500          # 한 번에 저장하는 건수


def empty_store():
    return {"updated_at": None, "base_date": None, "mode": None, "sources": {}, "policies": []}


def load_store():
    return _db_load() if backend() == "supabase" else _file_load()


def save_store(store):
    return _db_save(store) if backend() == "supabase" else _file_save(store)


# 파일 ---------------------------------------------------------------

def _file_load():
    if not os.path.exists(STORE_PATH):
        return empty_store()
    with open(STORE_PATH, encoding="utf-8") as file:
        return json.load(file)


def _file_save(store):
    folder = os.path.dirname(STORE_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    temp = STORE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False)
    os.replace(temp, STORE_PATH)        # 저장 중 끊겨도 기존 파일이 깨지지 않도록


# Supabase -----------------------------------------------------------

_client = None


_agent_client = None


def _env_file_value(name):
    """.env 파일에 적힌 값을 직접 읽는다 (화면 코드가 환경 변수를 바꿔도 영향 없음)."""
    from dotenv import dotenv_values, find_dotenv
    return (dotenv_values(find_dotenv(usecwd=True)) or {}).get(name)


def _db():
    """에이전트 전용 DB 연결. 저장 권한이 필요하므로 .env 파일의 비밀 키를 먼저 쓴다.
    (다른 코드가 policy_store._client 를 공개 키 연결로 바꿔도 영향 없음)"""
    global _agent_client
    if _agent_client is None:
        from supabase import create_client
        key = (_env_file_value("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SECRET_KEY")
               or os.getenv("SUPABASE_KEY"))
        url = _env_file_value("SUPABASE_URL") or os.environ["SUPABASE_URL"]
        if not key:
            raise RuntimeError(".env 에 SUPABASE_SECRET_KEY(또는 SUPABASE_KEY)가 없습니다.")
        _agent_client = create_client(url, key)
    return _agent_client


def _db_save(store):
    """전체 교체: 오늘 정책을 '이번 갱신 표시(refreshed_at)'와 함께 저장한 뒤,
    표시가 다른(= 오늘 목록에 없는) 정책을 지운다. 지우기 전에 오늘 것이 먼저 들어가므로
    갱신 중에도 화면의 정책이 0건이 되지 않는다."""
    db, stamp = _db(), store["updated_at"]
    rows = [{**policy, "refreshed_at": stamp} for policy in store["policies"]]
    for start in range(0, len(rows), BATCH):
        db.table(POLICY_TABLE).upsert(rows[start:start + BATCH], on_conflict="policy_id").execute()
    db.table(POLICY_TABLE).delete().neq("refreshed_at", stamp).execute()
    db.table(RUN_TABLE).insert({
        "updated_at": stamp, "base_date": store.get("base_date"), "mode": store.get("mode"),
        "sources": store.get("sources"), "saved": len(rows),
    }).execute()


def _db_load():
    """
    CATCHUP_SAFE_DB_LOAD_V2

    Supabase 정책을 읽기 전용으로 조회한다.
    수집 기록 조회가 불가능해도 정책은 반환한다.
    """

    db = _db()

    policies = []
    start = 0
    last_refresh = None

    # 1. 정책 전체 조회
    while True:
        response = (
            db.table(POLICY_TABLE)
            .select("*")
            .order("policy_id")
            .range(start, start + PAGE - 1)
            .execute()
        )

        chunk = response.data or []

        for row in chunk:

            refreshed = row.get("refreshed_at")

            if refreshed is not None:
                refreshed = str(refreshed)

                if (
                    last_refresh is None
                    or refreshed > last_refresh
                ):
                    last_refresh = refreshed

            policy = {
                key: value
                for key, value in row.items()
                if key != "refreshed_at"
            }

            policies.append(policy)

        if len(chunk) < PAGE:
            break

        start += PAGE

    # 2. 정책 출처별 건수 계산
    source_counts = {}

    for policy in policies:
        source = policy.get("source")

        if source:
            source_counts[source] = (
                source_counts.get(source, 0) + 1
            )

    # 3. 수집 기록 조회
    last_run = {}

    try:
        response = (
            db.table(RUN_TABLE)
            .select(
                "updated_at, base_date, mode, sources"
            )
            .order("updated_at", desc=True)
            .limit(1)
            .execute()
        )

        if response.data:
            last_run = response.data[0]

    except Exception:
        # 수집 기록 조회에 실패해도
        # 정책 검색은 계속 진행한다.
        last_run = {}

    # 4. 수집 기록이 없는 경우 출처 정보 보완
    sources = last_run.get("sources")

    if not isinstance(sources, dict) or not sources:
        sources = {
            name: {"count": count}
            for name, count in source_counts.items()
        }

    return {
        "updated_at": (
            last_run.get("updated_at")
            or last_refresh
        ),
        "base_date": last_run.get("base_date"),
        "mode": last_run.get("mode"),
        "sources": sources,
        "policies": policies,
    }



# ---------------------------------------------------------------
# 꺼내 쓰기 (검색 트리거·화면·메일)
# ---------------------------------------------------------------

def load_policies():
    return load_store()["policies"]


def get_policy(policy_id):
    if backend() == "supabase":                     # DB 는 1건만 바로 조회 (전체를 읽지 않음)
        rows = _db().table(POLICY_TABLE).select("*").eq("policy_id", policy_id).limit(1).execute().data
        return {k: v for k, v in rows[0].items() if k != "refreshed_at"} if rows else None
    return next((p for p in load_policies() if p["policy_id"] == policy_id), None)


def _region_ok(policy, region):
    if not region:
        return True
    user = region_names.normalize_name(region) if region_names.available() else region
    return region_names.region_overlaps(user or region, policy.get("region"))


def list_policies(region=None, categories=None, include_closed=True, source=None, policies=None):
    """키워드 없이 저장된 정책 목록. 지역·분야·마감·출처로 거를 수 있다.
    region: 사용자 거주지 (예: '서울특별시 은평구') — 그 지역이 대상인 정책만 (지역 정보가 없는 정책은 남김)
    categories: ['일자리', '주거'] 처럼 분야 목록
    """
    result = []
    for policy in policies if policies is not None else load_policies():
        if source and policy.get("source") != source:
            continue
        if not include_closed and policy.get("apply_type") == "마감":
            continue
        if categories and not set(categories) & set(policy.get("category") or []):
            continue
        if not _region_ok(policy, region):
            continue
        result.append(policy)
    return result


def search_policies(keyword, region=None, source=None, limit=10, policies=None):
    """저장된 정책에서 키워드가 들어간 정책을 찾는다 (정책명·키워드·상세·원문)."""
    found = []
    for policy in list_policies(region=region, source=source, policies=policies):
        text = " ".join([
            policy.get("title") or "",
            " ".join(policy.get("keywords") or []),
            " ".join((policy.get("details") or {}).values()),
            policy.get("raw_text") or "",
        ])
        if keyword in text:
            found.append(policy)
    found.sort(key=lambda p: keyword not in (p.get("title") or ""))   # 정책명에 있으면 앞으로
    return found[:limit] if limit else found


def update_summary(policy_id, summary):
    """요약 에이전트가 만든 요약을 그 정책의 summary 칸에 저장한다."""
    if backend() == "supabase":
        _db().table(POLICY_TABLE).update({"summary": summary}).eq("policy_id", policy_id).execute()
        return True
    store = _file_load()
    for policy in store["policies"]:
        if policy["policy_id"] == policy_id:
            policy["summary"] = summary
            _file_save(store)
            return True
    return False


def update_summaries(summaries):
    """여러 정책의 summary 를 한 번에 저장한다. summaries: {policy_id: summary}"""
    if not summaries:
        return 0
    if backend() == "supabase":
        for policy_id, summary in summaries.items():
            _db().table(POLICY_TABLE).update({"summary": summary}).eq("policy_id", policy_id).execute()
        return len(summaries)
    store = _file_load()
    count = 0
    for policy in store["policies"]:
        if policy["policy_id"] in summaries:
            policy["summary"] = summaries[policy["policy_id"]]
            count += 1
    _file_save(store)
    return count


def needs_summary(policies=None):
    """요약이 아직 없는 정책 목록 (요약 에이전트가 사용). 매일 교체되므로 그날 처음 검색된 정책은 요약이 없다."""
    return [p for p in (policies if policies is not None else load_policies()) if not p.get("summary")]


def status_badge(policy, today=None):
    """카드 상태 배지 (온통청년 표현): 마감 / 상시 / 오픈예정 / 신청마감 D-N / 운영중 / 모집중 / 확인 필요.
    D-N 은 매일 바뀌므로 저장하지 않고 보여 줄 때 기준일(한국 시간 오늘)로 계산한다."""
    from datetime import date
    from src.agents_gayeong import schema
    today = today or schema.base_date()
    kind, start, end = policy.get("apply_type"), policy.get("apply_start"), policy.get("apply_end")
    if kind == "마감" or (end and end < today):
        return "마감"
    if kind == "상시":
        return "상시"
    if kind == "운영중":
        return "운영중"
    if kind == "예정" or (start and start > today):
        return "오픈예정"
    if end:
        days = (date.fromisoformat(end) - date.fromisoformat(today)).days
        return "신청마감 D-Day" if days == 0 else f"신청마감 D-{days}"
    if kind == "기간":
        return "모집중"
    return "확인 필요"


def location():
    """지금 저장 위치 (실행 결과 표시용)."""
    return f"Supabase 테이블 {POLICY_TABLE}" if backend() == "supabase" else os.path.abspath(STORE_PATH)
