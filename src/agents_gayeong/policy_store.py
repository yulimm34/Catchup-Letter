"""정책 저장소 (담당: 이가영 · DB 연결: 이유림)

수집 트리거가 정제한 정책을 저장하고, 검색 트리거·화면·메일이 꺼내 쓰는 곳.
지금은 파일(data/policy_store_gayeong.json)에 저장하고, 통합 시 이 파일의
load_store / save_store 두 함수만 DB 읽기·쓰기로 바꾸면 나머지는 그대로 동작한다.

저장 형식
  {
    "updated_at": "2026-11-12T00:00:05+09:00", # 마지막 갱신 시각 (한국 시간)
    "base_date": "2026-11-12",                # 마감 판정 기준일
    "sources": {"온통청년": {...}, "은평구청": {...}},   # 출처별 수집 결과
    "policies": [ 합의 20개 컬럼 정책, ... ],
    "meta": {policy_id: {"hash": ..., "source_key": ..., "first_seen": ..., "last_seen": ...}}
  }
"""

import hashlib
import json
import os

from src.agents_gayeong import region_names

STORE_PATH = os.path.join("data", "policy_store_gayeong.json")


# ---------------------------------------------------------------
# 읽기·쓰기 (DB 로 바꿀 지점)
# ---------------------------------------------------------------

def empty_store():
    return {"updated_at": None, "base_date": None, "sources": {}, "policies": [], "meta": {}}


def load_store():
    if not os.path.exists(STORE_PATH):
        return empty_store()
    with open(STORE_PATH, encoding="utf-8") as file:
        return json.load(file)


def save_store(store):
    folder = os.path.dirname(STORE_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    temp = STORE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False)
    os.replace(temp, STORE_PATH)        # 저장 중 끊겨도 기존 파일이 깨지지 않도록


def content_hash(text):
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()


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
    """요약이 없거나 내용이 바뀌어 다시 요약해야 하는 정책 목록 (요약 에이전트가 사용)."""
    return [p for p in (policies if policies is not None else load_policies()) if not p.get("summary")]
