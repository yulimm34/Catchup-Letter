"""온통청년 검색 도구 (수집 에이전트용, 담당: 이가영)

유림님 src/youth_api.py 의 fetch_policies 를 그대로 사용하며, 그 파일은 수정하지 않는다.

1) build_cache(): 온통청년 정책을 여러 페이지 받아 로컬 캐시 파일로 저장
   (처음 한 번, 또는 데이터를 새로 받고 싶을 때만 실행)
2) search(keyword, region): 캐시에서 키워드·지역으로 찾아 공통 형식으로 반환

캐시 만들기 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.youth_source
"""

import json
import os
import time
from datetime import date

from src.youth_api import fetch_policies

CACHE_PATH = os.path.join("data", "youth_cache_gayeong.json")
PAGE_SIZE = 100      # API 가 100을 거부하면 20 으로 낮추세요.
MAX_PAGES = 100
MAX_RESULTS = 10     # 에이전트에게 넘길 최대 건수
REQUEST_DELAY = 1.0  # 페이지 사이 쉬는 시간(초). 403 이 나면 늘리세요.

# 지역명 → 5자리 시군구 코드. data/official_region_codes.csv 로 확인 후 필요한 지역을 추가하세요.
REGION_CODES = {
    "서울특별시 은평구": "11380",
}


# ---------------------------------------------------------------
# 캐시
# ---------------------------------------------------------------

def build_cache(max_pages=MAX_PAGES):
    policies = {}
    for page in range(1, max_pages + 1):
        try:
            items = fetch_policies(page=page, page_size=PAGE_SIZE)
        except Exception as error:
            if not policies:
                raise            # 첫 페이지부터 실패하면 키·주소 문제이므로 그대로 오류 표시
            # 마지막 페이지를 넘으면 API 가 오류를 돌려줌 → 받은 것까지 저장
            print(f"{page}페이지에서 수집 종료 ({error.__class__.__name__})")
            break
        if not items:
            break
        for policy in items:
            policies[policy["policy_id"]] = policy   # policy_id 기준 중복 제거
        print(f"{page}페이지 수집: 누적 {len(policies)}건")
        if len(items) < PAGE_SIZE:
            break
        time.sleep(REQUEST_DELAY)   # API 에 너무 빨리 요청하지 않도록 잠시 쉼

    with open(CACHE_PATH, "w", encoding="utf-8") as file:
        json.dump(list(policies.values()), file, ensure_ascii=False)
    return len(policies)


def load_cache():
    if not os.path.exists(CACHE_PATH):
        raise RuntimeError(
            "온통청년 캐시가 없습니다. 먼저 "
            "'python -X utf8 -m src.agents_gayeong.youth_source' 를 실행하세요."
        )
    with open(CACHE_PATH, encoding="utf-8") as file:
        return json.load(file)


# ---------------------------------------------------------------
# 검색
# ---------------------------------------------------------------

def split_list(value):
    if not value:
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


def find_region_code(region):
    """'서울특별시 은평구', '은평구' 처럼 표기가 달라도 코드를 찾는다."""
    if not region:
        return None
    last_word = region.split()[-1]
    for name, code in REGION_CODES.items():
        if region in name or name.endswith(last_word):
            return code
    return None


def region_match(policy, region):
    code = find_region_code(region)
    codes = split_list(policy.get("region"))
    if code is None or not codes:
        return True          # 판단할 수 없으면 버리지 않고 남김 (에이전트·매칭이 판단)
    return code in codes


def keyword_match(policy, keyword):
    text = json.dumps(policy, ensure_ascii=False)   # 원본 API 필드(raw_data)까지 포함해 검색
    return keyword in text


def search(keyword, region):
    found = [
        policy for policy in load_cache()
        if keyword_match(policy, keyword) and region_match(policy, region)
    ]
    # 정책명에 키워드가 들어간 것을 앞으로
    found.sort(key=lambda policy: keyword not in (policy.get("policy_name") or ""))
    return [to_common(policy) for policy in found[:MAX_RESULTS]]


# ---------------------------------------------------------------
# 유림님 형식 → 공통 형식 변환
# ---------------------------------------------------------------

def to_common(policy):
    raw = policy.get("raw_data") or {}

    raw_text = "\n".join(
        str(part) for part in [
            policy.get("policy_name"),
            raw.get("plcyExplnCn"),
            policy.get("support_content"),
            policy.get("eligibility_text"),
            policy.get("application_period_text"),
        ] if part
    )

    common = {
        "policy_id": policy["policy_id"],
        "title": policy.get("policy_name"),
        "source": "온통청년",
        "source_url": policy.get("source_url"),
        "category": [policy["category"]] if policy.get("category") else [],
        "keywords": split_list(raw.get("plcyKywdNm")),
        "region": split_list(policy.get("region")),   # TODO: 코드 → 지역명 변환 (region_mapping.py)
        "age_min": policy.get("min_age"),
        "age_max": policy.get("max_age"),
        "marital": None,
        "employment": [],
        "income": {"text": None, "type": None, "value": None},
        "apply_type": None,
        "apply_start": policy.get("application_start"),
        "apply_end": policy.get("application_end"),
        "apply_period_text": policy.get("application_period_text"),
        "details": {
            "상세내용": policy.get("support_content") or "",
            "신청방법": "",
            "제출서류": "",
            "유의사항": policy.get("eligibility_text") or "",
            "문의처": "",
        },
        "raw_text": raw_text,
        "summary": None,
        "collected_at": date.today().isoformat(),
    }

    common["missing_fields"] = [
        field for field in ["age_min", "age_max", "marital", "apply_type", "apply_start", "apply_end"]
        if common.get(field) is None
    ] + ["income"]
    return common


if __name__ == "__main__":
    total = build_cache()
    print(f"\n캐시 저장 완료: {total}건 → {CACHE_PATH}")

    results = search("자격증", "서울특별시 은평구")
    print(f"\n[확인] '자격증' + 은평구 검색 결과: {len(results)}건")
    for policy in results:
        print(f" - {policy['policy_id']} | {policy['title']}")