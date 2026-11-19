"""온통청년 검색 도구 (수집 에이전트용, 담당: 이가영)

유림님 src/youth_api.py 의 fetch_policies 를 그대로 사용하며, 그 파일은 수정하지 않는다.

1) build_cache(): 온통청년 정책을 여러 페이지 받아 로컬 캐시 파일로 저장
   (처음 한 번, 또는 데이터를 새로 받고 싶을 때만 실행)
2) search(keyword, region): 캐시에서 키워드·지역으로 찾아 공통 형식으로 반환

캐시 만들기·확인 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.youth_source            # 캐시가 없을 때만 새로 받음
  python -X utf8 -m src.agents_gayeong.youth_source --rebuild  # 강제로 다시 받기
"""

import html
import json
import os
import re
import time

from src.agents_gayeong import region_names, schema, youth_codes
from src.youth_api import fetch_policies

CACHE_PATH = os.path.join("data", "youth_cache_gayeong.json")
PAGE_SIZE = 100      # API 가 100을 거부하면 20 으로 낮추세요.
MAX_PAGES = 100
MAX_RESULTS = 10     # 에이전트에게 넘길 최대 건수
REQUEST_DELAY = 2.0  # 페이지 사이 쉬는 시간(초). 403 이 나면 늘리세요.
PAGE_RETRIES = 3     # 페이지 요청이 실패하면 다시 시도할 횟수
RETRY_WAIT = 15      # 다시 시도하기 전 쉬는 시간(초)

# ---------------------------------------------------------------
# 캐시
# ---------------------------------------------------------------

TOTAL_URL = "https://www.youthcenter.go.kr/go/ythip/getPlcy"   # 온통청년 청년정책 API (전체 건수 확인용)
DETAIL_URL = "https://www.youthcenter.go.kr/youthPolicy/ythPlcyTotalSearch/ythPlcyDetail/{}"  # 온통청년 정책 상세 페이지

def fetch_total():
    """온통청년이 알려 주는 전체 정책 수 (끝까지 받았는지 판단용). 알 수 없으면 None."""
    try:
        import requests
        response = requests.get(TOTAL_URL, params={"apiKeyNm": os.getenv("YOUTH_POLICY_API_KEY"), "pageNum": 1,
                                                 "pageSize": 1, "rtnType": "json"}, timeout=30)
        return int(response.json()["result"]["pagging"]["totCount"])
    except Exception:
        return None


def fetch_all(max_pages=MAX_PAGES, delay=REQUEST_DELAY):
    """온통청년 전체 정책을 받는다.
    반환: (정책 리스트, 끝까지 받았는지, 중단 사유)
      - 마지막 페이지를 넘어 400 이 오거나 마지막 페이지가 덜 차면 '끝까지 받음'
      - 403 등으로 막히면 '중간에 중단' → 수집 트리거가 어제 데이터를 지우지 않고 유지한다
    """
    policies, complete, reason = {}, False, ""
    expected = fetch_total()                  # 전체 건수를 먼저 확인해 두고, 그만큼 받았을 때만 '끝까지 받음'
    if expected:
        print(f"온통청년 전체 {expected}건")
    for page in range(1, max_pages + 1):
        error = None
        for attempt in range(1, PAGE_RETRIES + 2):          # 실패하면 잠시 쉬었다가 같은 페이지를 다시 요청
            try:
                items = fetch_policies(page=page, page_size=PAGE_SIZE)
                error = None
                break
            except Exception as exc:
                error = exc
                finished = expected is not None and len(policies) >= expected
                if not policies or finished or attempt > PAGE_RETRIES:
                    break
                code = getattr(getattr(exc, "response", None), "status_code", None)
                wait = RETRY_WAIT if delay else 0               # delay=0(테스트)이면 기다리지 않음
                print(f"{page}페이지 요청 실패 ({code or exc.__class__.__name__}) · "
                      f"{wait}초 뒤 다시 시도 ({attempt}/{PAGE_RETRIES})")
                time.sleep(wait)
        if error is not None:
            if not policies:
                raise error      # 첫 페이지부터 실패하면 키·주소 문제이므로 그대로 오류 표시
            status = getattr(getattr(error, "response", None), "status_code", None)
            # 마지막 페이지를 넘으면 API 가 400 을 돌려준다. 단, 전체 건수에 못 미쳤으면 중간에 끊긴 것.
            complete = status == 400 and (expected is None or len(policies) >= expected)
            reason = f"{page}페이지에서 종료 ({status or error.__class__.__name__})"
            if not complete and expected:
                reason += f" · 전체 {expected}건 중 {len(policies)}건만 받음"
            print(reason)
            break
        if not items:
            complete = True
            break
        for policy in items:
            policies[policy["policy_id"]] = policy   # policy_id 기준 중복 제거
        print(f"{page}페이지 수집: 누적 {len(policies)}건")
        if len(items) < PAGE_SIZE:
            complete = True
            break
        time.sleep(delay)   # API 에 너무 빨리 요청하지 않도록 잠시 쉼
    return list(policies.values()), complete, reason


def save_cache(policies):
    with open(CACHE_PATH, "w", encoding="utf-8") as file:
        json.dump(policies, file, ensure_ascii=False)


def build_cache(max_pages=MAX_PAGES):
    policies, _, _ = fetch_all(max_pages)
    save_cache(policies)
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


def policy_regions(policy):
    """온통청년 지역 코드 → 정식 지역명 목록. 코드표를 못 읽으면 None."""
    codes = split_list(policy.get("region"))
    if not codes or not region_names.available():
        return None
    return region_names.codes_to_names(codes)


def region_match(policy, region):
    names = policy_regions(policy)
    if not names:
        return True          # 판단할 수 없으면 버리지 않고 남김 (매칭 에이전트가 판단)
    user = region_names.normalize_name(region) if region_names.available() else region
    return region_names.region_overlaps(user, names)


def keyword_match(policy, keyword):
    text = json.dumps(policy, ensure_ascii=False)   # 원본 API 필드(raw_data)까지 포함해 검색
    return keyword in text


def search(keyword, region):
    found = [policy for policy in load_cache() if keyword_match(policy, keyword)]
    found = [policy for policy in found if region_match(policy, region)]
    # 정책명에 키워드가 들어간 것을 앞으로
    found.sort(key=lambda policy: keyword not in (policy.get("policy_name") or ""))
    return [to_common(policy) for policy in found[:MAX_RESULTS]]


# ---------------------------------------------------------------
# 유림님 형식 → 공통 형식 변환 (최종 컬럼 정리는 schema.finalize 가 한다)
# ---------------------------------------------------------------

PERIOD_PATTERN = re.compile(r"^\s*(\d{8})\s*~\s*(\d{8})\s*$")


def parse_period(text):
    """'20261106 ~ 20261130' 형태일 때만 날짜로 나눈다. 그 외 형태는 추측하지 않는다."""
    match = PERIOD_PATTERN.match(text or "")
    if not match:
        return None, None
    as_date = lambda v: f"{v[:4]}-{v[4:6]}-{v[6:]}"
    return as_date(match.group(1)), as_date(match.group(2))


def first_text(raw, *keys):
    for key in keys:
        value = raw.get(key)
        if value and str(value).strip():
            return str(value).strip()
    return ""


def unescape_all(value):
    """온통청년 원문에 섞인 HTML 기호(&quot; &amp; &lt; 등)를 원래 글자로. 두 번 감싼 경우도 처리."""
    if isinstance(value, str):
        return html.unescape(html.unescape(value))
    if isinstance(value, dict):
        return {key: unescape_all(item) for key, item in value.items()}
    if isinstance(value, list):
        return [unescape_all(item) for item in value]
    return value


def to_common(policy):
    policy = unescape_all(policy)
    raw = policy.get("raw_data") or {}
    period_text = policy.get("application_period_text") or ""

    # 연령: Y(제한 없음)이면 숫자가 있어도 비움, N 이면 숫자 사용 (0 은 값 없음으로 봄)
    unlimited = youth_codes.age_unlimited(raw)
    age_min = None if unlimited else youth_codes.to_int(policy.get("min_age"))
    age_max = None if unlimited else youth_codes.to_int(policy.get("max_age"))
    apply_start, apply_end = parse_period(period_text)

    raw_text = "\n".join(
        str(part) for part in [
            policy.get("policy_name"),
            raw.get("plcyExplnCn"),
            policy.get("support_content"),
            policy.get("eligibility_text"),
            period_text,
        ] if part
    )

    apply_method = first_text(raw, "plcyAplyMthdCn", "aplyMthdCn")
    if period_text:
        apply_method = f"신청기간: {period_text}" + (f"\n{apply_method}" if apply_method else "")

    return {
        "policy_id": policy["policy_id"],
        "title": policy.get("policy_name"),
        "source": "온통청년",
        # 참고 사이트 주소가 없으면 온통청년 정책 상세 페이지를 원문으로
        "source_url": policy.get("source_url") or DETAIL_URL.format(policy["policy_id"]),
        "category": [policy["category"]] if policy.get("category") else [],
        "keywords": split_list(raw.get("plcyKywdNm")),
        "region": policy_regions(policy),
        "age_min": age_min,
        "age_max": age_max,
        # 조건 코드 → 온통청년 화면 이름 (youth_codes.py, 표에 없는 코드는 비움)
        "marital": youth_codes.decode_one(raw, "marital"),
        "employment": youth_codes.decode_list(raw, "employment"),
        "education": youth_codes.decode_list(raw, "education"),
        "major": youth_codes.decode_list(raw, "major"),
        "special_target": youth_codes.decode_list(raw, "special_target"),
        "income": youth_codes.decode_income(raw),
        "apply_type": youth_codes.decide_apply_type(raw, apply_start, apply_end, schema.base_date()),
        "apply_start": apply_start,
        "apply_end": apply_end,
        "details": {
            "상세내용": policy.get("support_content") or "",
            "신청방법": apply_method,
            "제출서류": first_text(raw, "sbmsnDcmntCn"),
            "유의사항": "\n".join(t for t in [policy.get("eligibility_text"), first_text(raw, "etcMttrCn")] if t),
            "문의처": first_text(raw, "sprvsnInstCdNm", "operInstCdNm"),
        },
        "raw_text": raw_text,
        # 연령 제한 없음(Y)이면 나이가 비어 있는 게 정상, 제한 있음(N)인데 숫자가 0~0 이면 공고 확인 필요
        "missing_fields": [] if unlimited or age_min or age_max else ["age_min", "age_max"],
        "summary": None,
        "collected_at": schema.today_kst(),
    }


if __name__ == "__main__":
    import sys
    # 캐시가 없거나 --rebuild 를 붙였을 때만 API 에서 다시 받는다 (요청 제한 방지)
    if "--rebuild" in sys.argv or not os.path.exists(CACHE_PATH):
        total = build_cache()
        print(f"\n캐시 저장 완료: {total}건 → {CACHE_PATH}")
    else:
        print(f"기존 캐시 사용: {len(load_cache())}건 ({CACHE_PATH}) · 새로 받으려면 --rebuild")

    results = search("자격증", "서울특별시 은평구")
    print(f"\n[확인] '자격증' + 서울특별시 은평구 검색 결과: {len(results)}건")
    for policy in results:
        print(f" - {policy['policy_id']} | {policy['title']} | 지역: {policy['region']}")
