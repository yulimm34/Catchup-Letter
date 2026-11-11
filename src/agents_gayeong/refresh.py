"""수집 트리거 · 수집+정제 에이전트 (담당: 이가영)

매일 밤 12시(한국 시간)에 실행되어, 키워드와 관계없이 모든 정책을 모아 정제하고 저장소에 저장한다.
(예약 실행: scheduler.py 또는 Windows 작업 스케줄러 + run_refresh.bat)

하는 일
  1. 온통청년 전체 정책 수집 → 합의 20개 컬럼으로 정제
  2. 등록된 구청 페이지 전체 수집 → 원문이 어제와 같으면 그대로 사용, 바뀐 페이지만 LLM 으로 정리
  3. 어제 저장본과 비교 → 새 정책 / 바뀐 정책 / 그대로인 정책 / 사라진 정책 구분
     - 그대로인 정책은 기존 요약 유지, 새·바뀐 정책은 summary 를 비워 '요약 필요'로 표시
  4. 마감 여부를 오늘 기준일로 다시 판정하고 저장

안전장치
  - 온통청년 수집이 중간에 막히면(403 등) 어제 온통청년 정책을 지우지 않고 유지
  - 구청 페이지 수집에 실패하면 그 페이지의 어제 정책을 유지
  - 저장은 한 번에 교체해서, 중간에 끊겨도 기존 저장본이 깨지지 않음

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.refresh              # 온통청년 새로 받기 + 구청 수집
  python -X utf8 -m src.agents_gayeong.refresh --use-cache  # 온통청년은 기존 캐시 사용 (빠른 확인용)
"""

import os
import sys
from datetime import datetime

from dotenv import load_dotenv

from src.agents_gayeong import eunpyeong_source, policy_store, schema, youth_source

load_dotenv()

YOUTH = "온통청년"
LOCAL = eunpyeong_source.SOURCE_NAME


def refresh(client=None, on_progress=None, fetch_youth=True):
    """수집 트리거 입구 함수. 반환 형식은 다른 에이전트와 같은 응답 틀을 따른다.
    data: {"saved", "new", "changed", "unchanged", "removed", "needs_summary", "sources"}
    """
    def report(stage, message):
        print(f"  [갱신] {message}")
        if on_progress:
            try:
                on_progress({"stage": stage, "message": message})
            except Exception:
                pass

    now = datetime.now(schema.KST).isoformat(timespec="seconds")   # 한국 시간으로 기록
    old = policy_store.load_store()
    old_by_id = {p["policy_id"]: p for p in old.get("policies", [])}
    old_meta = old.get("meta", {})
    collected, source_keys, sources = {}, {}, {}

    # 1. 온통청년 ------------------------------------------------------
    report("youth_start", "온통청년 정책을 받는 중입니다." if fetch_youth else "온통청년 캐시를 불러오는 중입니다.")
    youth_complete = False
    try:
        if fetch_youth:
            raw, youth_complete, reason = youth_source.fetch_all()
            youth_source.save_cache(raw)
        else:
            raw, youth_complete, reason = youth_source.load_cache(), True, "기존 캐시 사용"
        for item in raw:
            policy = schema.finalize(youth_source.to_common(item))
            collected[policy["policy_id"]] = policy
        sources[YOUTH] = {"count": len(raw), "complete": youth_complete, "note": reason}
        report("youth_done", f"온통청년 {len(raw)}건 정제 완료" + ("" if youth_complete else " (중간에 중단되어 기존 정책 유지)"))
    except Exception as error:
        sources[YOUTH] = {"count": 0, "complete": False, "note": f"수집 실패: {error}"}
        report("youth_failed", "온통청년 수집에 실패해 기존 정책을 유지합니다.")

    if not youth_complete:      # 끝까지 못 받았으면 어제 정책 중 이번에 못 본 것을 유지
        for pid, policy in old_by_id.items():
            if policy.get("source") == YOUTH and pid not in collected:
                collected[pid] = policy

    # 2. 구청 ----------------------------------------------------------
    pages = eunpyeong_source.EUNPYEONG_PAGES
    report("local_start", f"{LOCAL} 등록 페이지 {len(pages)}곳을 확인하는 중입니다.")
    local_ok, local_reused, local_failed = 0, 0, []
    for page in pages:
        pid = eunpyeong_source.page_id(page["url"])
        try:
            fetched = eunpyeong_source.fetch_page(page)
            key = policy_store.content_hash(fetched["raw_text"] + "|" + " > ".join(fetched["menu_path"])
                                            + "|v" + eunpyeong_source.EXTRACT_VERSION)
            if pid in old_by_id and old_meta.get(pid, {}).get("source_key") == key:
                policy = dict(old_by_id[pid])            # 원문·메뉴가 같으면 LLM 정리 생략
                local_reused += 1
            else:
                if client is None:
                    from openai import OpenAI
                    client = OpenAI()
                fields = eunpyeong_source.extract_fields(fetched["raw_text"], client)
                policy = eunpyeong_source.to_common(page, fetched, fields)
            collected[pid] = schema.finalize(policy)
            source_keys[pid] = key
            local_ok += 1
        except Exception as error:
            local_failed.append(page["url"])
            if pid in old_by_id:
                collected[pid] = old_by_id[pid]          # 실패하면 어제 정책 유지
            print(f"  [갱신] {LOCAL} 수집 실패: {page['url']} ({error})")
    sources[LOCAL] = {"count": local_ok, "complete": not local_failed,
                      "note": f"원문 그대로 {local_reused}건 재사용" + (f", 실패 {len(local_failed)}건" if local_failed else "")}
    report("local_done", f"{LOCAL} {local_ok}건 확인 (변경 없음 {local_reused}건)")

    # 3. 어제와 비교 · 요약 유지 여부 ---------------------------------------
    report("compare", "어제 저장본과 비교하는 중입니다.")
    meta, counts = {}, {"new": 0, "changed": 0, "unchanged": 0}
    for pid, policy in collected.items():
        digest = policy_store.content_hash(policy.get("raw_text"))
        before = old_meta.get(pid, {})
        if pid not in old_by_id:
            policy["summary"] = None
            counts["new"] += 1
        elif before.get("hash") != digest:
            policy["summary"] = None                    # 내용이 바뀌면 요약 다시 필요
            counts["changed"] += 1
        else:
            policy["summary"] = old_by_id[pid].get("summary")
            counts["unchanged"] += 1
        meta[pid] = {
            "hash": digest,
            "source_key": source_keys.get(pid, before.get("source_key")),
            "first_seen": before.get("first_seen", now),
            # 이번에 실제로 다시 확인한 정책만 last_seen 갱신 (수집이 막혀 어제 것을 유지한 정책은 그대로)
            "last_seen": now if (pid not in old_by_id or policy is not old_by_id[pid]) else before.get("last_seen", now),
        }
    removed = sorted(pid for pid in old_by_id if pid not in collected)

    # 4. 저장 ----------------------------------------------------------
    policies = sorted(collected.values(), key=lambda p: (p["source"], p["policy_id"]))
    store = {"updated_at": now, "base_date": schema.base_date(), "sources": sources,
             "policies": policies, "meta": meta}
    policy_store.save_store(store)
    waiting = len(policy_store.needs_summary(policies))
    report("done", f"저장 완료: 전체 {len(policies)}건 (새 정책 {counts['new']} · 변경 {counts['changed']} · "
                   f"그대로 {counts['unchanged']} · 사라짐 {len(removed)}) · 요약 필요 {waiting}건")

    failed_all = all(info["count"] == 0 for info in sources.values()) and not policies
    return {
        "agent": "collector",
        "status": "failed" if failed_all else "success",
        "data": {"saved": len(policies), **counts, "removed": len(removed),
                 "needs_summary": waiting, "sources": sources},
        "message": "수집 갱신에 실패했습니다." if failed_all else f"정책 {len(policies)}건을 저장했습니다.",
        "searched_sources": list(sources),
    }


if __name__ == "__main__":
    result = refresh(fetch_youth="--use-cache" not in sys.argv)
    print()
    print(f"상태: {result['status']} · {result['message']}")
    for name, info in result["data"]["sources"].items():
        print(f"  - {name}: {info['count']}건 · 끝까지 수집: {info['complete']} · {info['note']}")
    print(f"저장 위치: {os.path.abspath(policy_store.STORE_PATH)}")
