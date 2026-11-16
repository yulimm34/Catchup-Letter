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


def _db():
    global _client
    if _client is None:
        from supabase import create_client
        key = os.getenv("SUPABASE_KEY") or os.getenv("SUPABASE_SECRET_KEY")    # 새 키 이름도 인식
        if not key:
            raise RuntimeError(".env 에 SUPABASE_SECRET_KEY(또는 SUPABASE_KEY)가 없습니다.")
        _client = create_client(os.environ["SUPABASE_URL"], key)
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


BADGES = ["마감", "상시", "D-N", "예정", "확인필요"]   # 화면 배지 5가지 (D-N 은 D-48, 당일은 D-DAY)


def status_badge(policy, today=None):
    """카드 상태 배지 5가지: 마감 / 상시 / D-48(당일 D-DAY) / 예정 / 확인필요.
    - 신청 날짜가 있으면 운영기간보다 먼저 본다 (모집 끝남 → 마감, 시작 전 → 예정)
    - 시작일만 있고 마감일이 없는 접수 중 정책 → 상시
    - 신청 정보 없이 운영기간만 진행 중(apply_type=운영중) → 확인필요 (접수 여부를 알 수 없음)
    D-N 은 매일 바뀌므로 저장하지 않고 보여 줄 때 기준일(한국 시간 오늘)로 계산한다."""
    from datetime import date
    from src.agents_gayeong import schema
    today = today or schema.base_date()
    kind, start, end = policy.get("apply_type"), policy.get("apply_start"), policy.get("apply_end")
    if kind == "마감" or (end and end < today):
        return "마감"
    if kind == "상시":
        return "상시"
    if kind == "예정" or (start and start > today):
        return "예정"
    if end:
        days = (date.fromisoformat(end) - date.fromisoformat(today)).days
        return "D-DAY" if days == 0 else f"D-{days}"
    if kind == "기간":
        return "상시"            # 시작일만 있고 마감일 없음 → 계속 접수 중
    return "확인필요"            # 운영중(운영기간만 있음) 포함


# ── 배지 색 (2가지) — 색상칩이 확정되면 BADGE_COLORS 의 값만 바꾸면 됨 ──
BADGE_COLORS = {"red": "#E5484D", "gray": "#8B8D98"}      # 임시 색
BADGE_TONE = {"마감": "gray", "상시": "red", "예정": "gray", "확인필요": "gray"}   # D-N, D-DAY 는 red


def badge_tone(badge):
    """배지 색 계열: red(상시·D-N·D-DAY) / gray(마감·예정·확인필요)."""
    if str(badge).startswith("D-"):
        return "red"
    return BADGE_TONE.get(badge, "gray")


def badge_color(badge):
    return BADGE_COLORS[badge_tone(badge)]


def location():
    """지금 저장 위치 (실행 결과 표시용)."""
    return f"Supabase 테이블 {POLICY_TABLE}" if backend() == "supabase" else os.path.abspath(STORE_PATH)
