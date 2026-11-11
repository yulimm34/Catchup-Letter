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

from src.agents_gayeong import region_names

STORE_PATH = os.path.join("data", "policy_store_gayeong.json")


# ---------------------------------------------------------------
# 읽기·쓰기 — 저장 위치 선택
#   STORE_BACKEND=file      (기본) data/policy_store_gayeong.json 파일
#   STORE_BACKEND=supabase  Supabase DB (클라우드 예약 실행용)
#                           필요: SUPABASE_URL, SUPABASE_KEY, 테이블은 docs/supabase_policy_tables.sql
# ---------------------------------------------------------------

def backend():
    return os.getenv("STORE_BACKEND", "file").strip().lower()      # 실행할 때마다 읽음 (.env 로딩 순서와 무관)


POLICY_TABLE = os.getenv("POLICY_TABLE", "policies_gayeong")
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


def _db():
    global _client
    if _client is None:
        from supabase import create_client
        _client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
    return _client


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
    db, policies, start = _db(), [], 0
    while True:
        chunk = db.table(POLICY_TABLE).select("*").order("policy_id").range(start, start + PAGE - 1).execute().data
        policies += [{k: v for k, v in row.items() if k != "refreshed_at"} for row in chunk]
        if len(chunk) < PAGE:
            break
        start += PAGE
    runs = db.table(RUN_TABLE).select("*").order("updated_at", desc=True).limit(1).execute().data
    last = runs[0] if runs else {}
    return {"updated_at": last.get("updated_at"), "base_date": last.get("base_date"),
            "mode": last.get("mode"), "sources": last.get("sources") or {}, "policies": policies}


# ---------------------------------------------------------------
# 꺼내 쓰기 (검색 트리거·화면·메일)
# ---------------------------------------------------------------

def load_policies():
    return load_store()["policies"]


def get_policy(policy_id):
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


def needs_summary(policies=None):
    """요약이 아직 없는 정책 목록 (요약 에이전트가 사용). 매일 교체되므로 그날 처음 검색된 정책은 요약이 없다."""
    return [p for p in (policies if policies is not None else load_policies()) if not p.get("summary")]
