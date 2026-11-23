"""수집 트리거 · 수집+정제 에이전트 (담당: 이가영)

전날 정책을 모두 지우고 오늘 정책을 처음부터 다시 수집·정제해 저장한다.
수집 범위는 서울·경기 청년이 대상에 들어가는 정책 (서울·경기 정책 + 전국 정책 + 서울·경기를 포함한 여러 시·도 정책).

예약 실행은 오케스트레이터(김서영)가 담당한다.
  - 오케스트레이터가 매일 00:00(한국 시간)에 refresh() 를 한 번 호출한다.
  - 재시도·타임아웃·실행 기록도 오케스트레이터가 응답(status)을 보고 처리한다.
  - 이 파일은 시간을 재거나 반복 실행하지 않는다.

방식: 전체 교체
  - 전날 정책과 비교하지 않는다. 내용이 같더라도 오늘 새로 가져온 정책으로 저장한다.
  - 요약(summary)도 비운 상태로 저장된다. 요약은 검색될 때 요약 에이전트가 다시 만든다.
  - 구청 페이지도 매일 LLM 으로 다시 정리한다.

안전장치 (교체 시점)
  - 오늘 수집을 모두 마친 뒤에 한 번에 교체한다. 수집 도중에는 전날 정책이 그대로 보인다.
  - 어떤 출처의 수집이 실패하거나 중간에 막히면(403 등), 그 출처만 전날 정책을 유지하고 기록에 남긴다.
    (지우고 나서 못 가져오면 사용자 화면에 정책이 0건이 되기 때문)

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.refresh              # 온통청년 새로 받기 + 구청 수집
  python -X utf8 -m src.agents_gayeong.refresh --use-cache  # 온통청년은 기존 캐시 사용 (빠른 확인용)
"""

import json
import os
import re
import sys
from datetime import datetime

from dotenv import load_dotenv

from src.agents_gayeong import eunpyeong_source, policy_store, region_names, schema, welfare_source, myhome_source, youth_source

load_dotenv()

YOUTH = "온통청년"
LOCAL = eunpyeong_source.SOURCE_NAME
WELFARE = welfare_source.SOURCE_NAME
MYHOME = myhome_source.SOURCE_NAME
# 수집 범위 (페르소나 기준: 이하영 서울 은평구, 최승빈 경기 고양시)
#   서울·경기 청년이 대상에 들어가는 정책만 저장한다.
#     - 서울특별시·경기도(와 그 안의 구·시·군) 정책
#     - 전국 정책 (서울·경기 포함)
#     - 서울·경기를 포함해 여러 시·도를 함께 대상으로 하는 정책 (지역 목록은 원래대로 유지)
#   서울·경기가 대상에 없는 정책, 지역 정보가 없는 정책은 저장하지 않는다.
#   화면에서 다른 시·도(예: 전북)를 누르면, 그 지역도 실제 대상인 전국·여러 시·도 정책만 나온다.
#   .env 로 바꿀 수 있다: TARGET_SIDOS=서울특별시,경기도 (비우면 전국 모든 정책 저장)
TARGET_SIDOS = [s.strip() for s in os.getenv("TARGET_SIDOS", "서울특별시,경기도").split(",") if s.strip()]
INCLUDE_NATIONWIDE = os.getenv("INCLUDE_NATIONWIDE", "true").lower() == "true"          # 전국 대상 정책 포함
INCLUDE_UNKNOWN_REGION = os.getenv("INCLUDE_UNKNOWN_REGION", "false").lower() == "true"  # 지역 정보 없는 정책 포함
TRIM_REGION_TO_SCOPE = os.getenv("TRIM_REGION_TO_SCOPE", "false").lower() == "true"     # true 면 여러 시·도 정책의 지역을 서울·경기만 남김


# 수집에서 뺄 온통청년 정책 (팀 확인 2026-11-24)
#   신청해서 받는 지원이 아닌 시스템 개선·정보 제공 사업
YOUTH_EXCLUDE_IDS = {
    "20250618005400111005",   # 주거포털 마이홈 개선
    "20260921005400113466",   # [마이홈포털] 온라인 기반 주거 정보 전달 및 상담서비스 제공
}


def in_scope(policy):
    if policy.get("policy_id") in YOUTH_EXCLUDE_IDS:
        return False
    if not TARGET_SIDOS:
        return True
    return region_names.in_scope(policy.get("region"), TARGET_SIDOS, INCLUDE_NATIONWIDE, INCLUDE_UNKNOWN_REGION)

# 기본값: 올해 1월 1일 (한국 시간). .env 에 POLICY_FROM_DATE=2026-01-01 처럼 넣으면 그 날짜로 고정.
POLICY_FROM_DATE = (os.getenv("POLICY_FROM_DATE") or f"{schema.base_date()[:4]}-01-01").strip()
_TITLE_YEAR = re.compile(r"(20[12]\d)(?=년|\s|\)|\]|\.|-|$)")


def is_current(policy, raw_item=None):
    """2026년 정책인지 (지난해에 끝난 정책이면 False).
    1. 신청 마감일이 있으면 → 2026-01-01 이후인지
    2. 없으면 운영 종료일 → 2026-01-01 이후인지
    3. 날짜가 없으면 정책 이름의 연도('2025년 OO') → 2026년보다 앞이면 제외
    4. 아무 근거가 없으면(상시 등) → 남김"""
    if not POLICY_FROM_DATE:
        return True
    end = policy.get("apply_end")
    if end:
        return end >= POLICY_FROM_DATE
    from src.agents_gayeong import youth_codes
    _, business_end = youth_codes.business_period((raw_item or {}).get("raw_data") or {})
    if business_end:
        return business_end >= POLICY_FROM_DATE
    years = [int(y) for y in _TITLE_YEAR.findall(policy.get("title") or "")]
    if years and max(years) < int(POLICY_FROM_DATE[:4]):
        return False
    return True

# 요약 유지: 요약에 쓰이는 내용이 어제와 같으면 어제 요약을 그대로 쓴다 (AI 를 다시 부르지 않음)
SUMMARY_FIELDS = ["title", "raw_text", "details", "age_min", "age_max", "marital",
                  "region", "income", "employment"]


def summary_key(policy):
    """요약에 영향을 주는 칸만 모아 비교용 문자열로 (신청기간·수집일처럼 매일 바뀌는 칸은 제외)."""
    return json.dumps({field: policy.get(field) for field in SUMMARY_FIELDS},
                      ensure_ascii=False, sort_keys=True, default=str)

def trim_region(policy):
    """서울·경기와 다른 시·도를 함께 대상으로 하는 정책은 지역 목록에서 서울·경기만 남긴다.
    (예: ['서울특별시', '부산광역시', '경기도'] → ['서울특별시', '경기도'])
    그래야 화면에서 '전북' 등을 눌렀을 때 이 정책이 나오지 않는다."""
    if TARGET_SIDOS and TRIM_REGION_TO_SCOPE and policy.get("region"):
        kept = [r for r in policy["region"] if r.split()[0] in TARGET_SIDOS
                or (r == region_names.NATIONWIDE and INCLUDE_NATIONWIDE)]
        policy["region"] = kept or policy["region"]
    return policy


def refresh(client=None, on_progress=None, fetch_youth=True):
    """수집 트리거 입구 함수 (오케스트레이터가 매일 00:00 에 호출). 다른 에이전트와 같은 응답 틀을 따른다.

    client      : OpenAI 클라이언트 (테스트용, 보통은 넘기지 않음)
    on_progress : 진행 문구를 받을 함수 (선택)
    fetch_youth : True 면 온통청년을 새로 받음, False 면 기존 캐시 사용 (개발 확인용)

    반환 status: success (저장 완료, 일부 출처는 전날 유지일 수 있음) / failed (저장할 정책이 없음)
    data: {"saved", "replaced_sources", "kept_sources", "needs_summary", "sources"}
    """
    def report(stage, message):
        print(f"  [갱신] {message}")
        if on_progress:
            try:
                on_progress({"stage": stage, "message": message})
            except Exception:
                pass

    now = datetime.now(schema.KST).isoformat(timespec="seconds")
    yesterday = policy_store.load_store()
    yesterday_by_source = {}
    for policy in yesterday.get("policies", []):
        yesterday_by_source.setdefault(policy.get("source"), []).append(policy)

    today, sources = [], {}

    # 1. 온통청년: 전체를 새로 받아 정제 ------------------------------------
    report("youth_start", "온통청년 정책을 받는 중입니다." if fetch_youth else "온통청년 캐시를 불러오는 중입니다.")
    try:
        if fetch_youth:
            raw, complete, reason = youth_source.fetch_all()
            if complete:
                youth_source.save_cache(raw)     # 끝까지 받았을 때만 캐시 교체
        else:
            raw, complete, reason = youth_source.load_cache(), True, "기존 캐시 사용"
        if complete:
            refined = [(schema.finalize(youth_source.to_common(item)), item) for item in raw]
            in_area = [(p, item) for p, item in refined if in_scope(p)]
            kept_in_scope = [trim_region(p) for p, item in in_area if is_current(p, item)]
            today += kept_in_scope
            dropped = len(refined) - len(in_area)
            past = len(in_area) - len(kept_in_scope)
            sources[YOUTH] = {"count": len(kept_in_scope), "replaced": True,
                              "note": (reason or "전체 수집") + f" · 받은 {len(raw)}건 중 범위 밖 {dropped}건 제외"
                                      + f" · 지난해 정책 {past}건 제외"}
            report("youth_done", f"온통청년 {len(raw)}건 정제 → 수집 범위({', '.join(TARGET_SIDOS) or '전국'}) "
                                 f"{len(kept_in_scope)}건 저장, 범위 밖 {dropped}건 제외, 지난해 정책 {past}건 제외")
        else:
            kept = yesterday_by_source.get(YOUTH, [])
            today += kept
            sources[YOUTH] = {"count": len(kept), "replaced": False,
                              "note": f"{reason} · 끝까지 받지 못해 전날 {len(kept)}건 유지"}
            report("youth_kept", f"온통청년 수집이 중간에 멈춰 전날 정책 {len(kept)}건을 유지합니다.")
    except Exception as error:
        kept = yesterday_by_source.get(YOUTH, [])
        today += kept
        sources[YOUTH] = {"count": len(kept), "replaced": False, "note": f"수집 실패: {error} · 전날 {len(kept)}건 유지"}
        report("youth_failed", f"온통청년 수집에 실패해 전날 정책 {len(kept)}건을 유지합니다.")

    # 2. 구청: 등록 목록 + 자동 탐색으로 찾은 페이지를 새로 읽어 LLM 으로 정리 --------
    #    본문이 전날과 같으면 LLM 을 다시 부르지 않고 전날 정리 결과를 쓴다.
    #    자동 탐색이 통째로 실패하면, 이번에 읽지 못한 전날 정책은 그대로 유지한다.
    pages, discovery_ok = eunpyeong_source.load_pages()
    report("local_start", f"{LOCAL} 페이지 {len(pages)}곳을 새로 정리하는 중입니다."
                          + ("" if discovery_ok else " (자동 탐색 실패, 등록 목록만)"))
    yesterday_local = {p["policy_id"]: p for p in yesterday_by_source.get(LOCAL, [])}
    fresh, reused, kept_ids, done_ids = 0, 0, [], set()
    for page in pages:
        pid = eunpyeong_source.page_id(page["url"])
        done_ids.add(pid)
        try:
            fetched = eunpyeong_source.fetch_page(page)
            old = yesterday_local.get(pid)
            if old and old.get("raw_text") == fetched["raw_text"]:
                title = eunpyeong_source.policy_title(fetched.get("menu_path"))
                category = eunpyeong_source.menu_category(fetched.get("menu_path"))
                if title and title != old.get("title"):
                    old = {**old, "title": title}               # 정책명 규칙이 바뀐 경우 이름만 고침
                if category and category != old.get("category"):
                    old = {**old, "category": category}         # 분야 규칙이 바뀐 경우 분야만 고침
                if is_current(old):
                    today.append(old)                       # 본문이 그대로면 전날 정리 결과 재사용
                reused += 1
                continue
            if client is None:
                from openai import OpenAI
                client = OpenAI()
            fields = eunpyeong_source.extract_fields(fetched["raw_text"], client)
            local_policy = schema.finalize(eunpyeong_source.to_common(page, fetched, fields))
            if is_current(local_policy):
                today.append(local_policy)
            fresh += 1
        except Exception as error:
            print(f"  [갱신] {LOCAL} 수집 실패: {page['url']} ({error})")
            if pid in yesterday_local:
                today.append(yesterday_local[pid])          # 이 페이지만 전날 정책 유지
                kept_ids.append(pid)
    if not discovery_ok:
        for pid, old in yesterday_local.items():
            if pid not in done_ids:
                today.append(old)
                kept_ids.append(pid)
    sources[LOCAL] = {"count": fresh + reused + len(kept_ids), "replaced": not kept_ids,
                      "note": f"새로 정리 {fresh}건, 본문 같아 재사용 {reused}건"
                              + (f", 전날 유지 {len(kept_ids)}건" if kept_ids else "")}
    report("local_done", f"{LOCAL} {fresh}건 새로 정리, {reused}건 재사용"
                         + (f" (전날 유지 {len(kept_ids)}건)" if kept_ids else ""))


    # 3. 지자체 복지서비스 API: 경기도 주거 정책 (2번 페르소나용) ------------------
    #    본문이 전날과 같으면 LLM 을 다시 부르지 않고 전날 정리 결과를 쓴다.
    #    목록을 끝까지 받지 못하면 이 출처는 전날 정책을 그대로 유지한다.
    yesterday_welfare = {p["policy_id"]: p for p in yesterday_by_source.get(WELFARE, [])}
    if welfare_source.enabled():
        report("welfare_start", f"{WELFARE}에서 경기도 주거 정책을 받는 중입니다.")
        w_fresh, w_reused, w_failed, w_kept = 0, 0, 0, []
        try:
            items, complete, reason = welfare_source.fetch_list()
        except Exception as error:
            items, complete, reason = [], False, f"목록 실패: {error}"
        if complete:
            for item in items[:welfare_source.MAX_DETAILS]:
                pid = welfare_source.ID_PREFIX + item["servId"]
                try:
                    raw_text = welfare_source.detail_text(item, welfare_source.fetch_detail(item["servId"]))
                    old = yesterday_welfare.get(pid)
                    if old and old.get("raw_text") == raw_text:
                        if is_current(old):
                            today.append(old)                   # 본문이 그대로면 전날 정리 결과 재사용
                        w_reused += 1
                        continue
                    if client is None:
                        from openai import OpenAI
                        client = OpenAI()
                    fields = eunpyeong_source.extract_fields(raw_text, client)
                    policy = schema.finalize(welfare_source.to_common(item, raw_text, fields))
                    if is_current(policy):
                        today.append(policy)
                    w_fresh += 1
                except Exception as error:
                    print(f"  [갱신] {WELFARE} 상세 실패: {pid} ({error})")
                    w_failed += 1
                    if pid in yesterday_welfare:
                        today.append(yesterday_welfare[pid])    # 이 정책만 전날 유지
                        w_kept.append(pid)
            sources[WELFARE] = {"count": w_fresh + w_reused + len(w_kept), "replaced": not w_kept,
                                "note": f"{reason} · 새로 정리 {w_fresh}건, 재사용 {w_reused}건"
                                        + (f", 실패 {w_failed}건" if w_failed else "")}
            report("welfare_done", f"{WELFARE} {w_fresh}건 새로 정리, {w_reused}건 재사용"
                                   + (f", 실패 {w_failed}건" if w_failed else ""))
        else:
            kept = list(yesterday_welfare.values())
            today += kept
            sources[WELFARE] = {"count": len(kept), "replaced": False,
                                "note": f"{reason} · 전날 {len(kept)}건 유지"}
            report("welfare_kept", f"{WELFARE} 목록을 받지 못해 전날 정책 {len(kept)}건을 유지합니다.")


    # 4. 마이홈포털 모집공고 API: 고양시 공공임대 공고 (2번 페르소나용, LLM 없이 코드로 정리) ----------
    #    목록을 끝까지 받지 못하면 이 출처는 전날 공고를 그대로 유지한다.
    if myhome_source.enabled():
        report("myhome_start", f"{MYHOME}에서 고양시 공공임대 모집공고를 받는 중입니다.")
        try:
            notices, complete, reason = myhome_source.fetch_policies()
        except Exception as error:
            notices, complete, reason = [], False, f"수집 실패: {error}"
        if complete:
            fresh = [schema.finalize(p) for p in notices]
            kept_now = [p for p in fresh if is_current(p)]
            today += kept_now
            sources[MYHOME] = {"count": len(kept_now), "replaced": True,
                               "note": reason + f" · 지난해 공고 {len(fresh) - len(kept_now)}건 제외"}
            report("myhome_done", f"{MYHOME} 공고 {len(kept_now)}건 저장 ({reason})")
        else:
            kept = yesterday_by_source.get(MYHOME, [])
            today += kept
            sources[MYHOME] = {"count": len(kept), "replaced": False, "note": f"{reason} · 전날 {len(kept)}건 유지"}
            report("myhome_kept", f"{MYHOME} 공고를 받지 못해 전날 {len(kept)}건을 유지합니다.")

    # 5. 전체 교체 저장 ---------------------------------------------------------
    unique, kept_summaries = {}, 0
    yesterday_by_id = {p["policy_id"]: p for p in yesterday.get("policies", [])}
    for policy in today:
        if sources.get(policy.get("source"), {}).get("replaced"):
            old = yesterday_by_id.get(policy["policy_id"])
            if old and old.get("summary") and summary_key(old) == summary_key(policy):
                policy["summary"] = old["summary"]            # 내용이 같으면 어제 요약 유지
                kept_summaries += 1
            else:
                policy["summary"] = None                      # 새 정책이거나 내용이 바뀌면 요약도 새로
        unique[policy["policy_id"]] = policy                  # policy_id 기준 중복 제거
    policies = sorted(unique.values(), key=lambda p: (p["source"], p["policy_id"]))
    store = {"updated_at": now, "base_date": schema.base_date(), "mode": "전체 교체",
             "scope": {"sidos": TARGET_SIDOS, "nationwide": INCLUDE_NATIONWIDE,
                       "unknown_region": INCLUDE_UNKNOWN_REGION, "trim_region": TRIM_REGION_TO_SCOPE},
             "sources": sources, "policies": policies}
    policy_store.save_store(store)                            # 전날 저장본을 한 번에 교체

    replaced = [name for name, info in sources.items() if info["replaced"]]
    kept = [name for name, info in sources.items() if not info["replaced"]]
    report("done", f"저장 완료: 전체 {len(policies)}건으로 교체 · 내용이 같아 요약 유지 {kept_summaries}건"
                   + (f" · 전날 유지 출처: {', '.join(kept)}" if kept else ""))

    failed_all = not policies
    return {
        "agent": "collector",
        "status": "failed" if failed_all else "success",
        "data": {"saved": len(policies), "replaced_sources": replaced, "kept_sources": kept,
                 "needs_summary": len(policy_store.needs_summary(policies)), "sources": sources},
        "message": "수집 갱신에 실패했습니다." if failed_all else f"정책 {len(policies)}건으로 교체했습니다.",
        "searched_sources": list(sources),
    }


if __name__ == "__main__":
    result = refresh(fetch_youth="--use-cache" not in sys.argv)
    print()
    print(f"상태: {result['status']} · {result['message']}")
    for name, info in result["data"]["sources"].items():
        print(f"  - {name}: {info['count']}건 · {'오늘 것으로 교체' if info['replaced'] else '전날 유지'} · {info['note']}")
    print(f"저장 위치: {policy_store.location()}")
