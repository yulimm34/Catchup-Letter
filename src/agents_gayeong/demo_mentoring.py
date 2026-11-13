"""멘토링 시연 스크립트 · 수집+정제 에이전트 (담당: 이가영)

한 번 실행하면 아래 순서대로 보여 준다. (--pause 를 붙이면 단계마다 Enter 로 넘김)
  1. 단위 테스트 (API 비용 없음)
  2. 수집 트리거: 전날 정책을 지우고 전부 새로 가져와 교체 (온통청년은 캐시, 은평구청은 실제 페이지)
  3. 키워드 없이 전체 목록 + 거주 지역에 따라 달라지는 결과 (은평구 vs 천안시)
  4. 온통청년 조건 컬럼 (학력·전공요건·취업상태·특화분야·혼인·소득)
  5. 에이전트 판단: '자격증' — 단순 키워드 검색 vs 에이전트 (온통청년 → 은평구청 추가 탐색)
  6. 에이전트 판단: '이력서 사진' — 지어내지 않고 '찾지 못함'

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.demo_mentoring --pause
  python -X utf8 -m src.agents_gayeong.demo_mentoring --no-llm      # OpenAI 호출 없이 1·3·4 단계만
"""

import subprocess
import sys

from src.agents_gayeong import collector_agent, policy_store, refresh

HAYOUNG = {"name": "이하영", "region": "서울특별시 은평구", "age": 28, "marital": "미혼",
           "employment": "미취업자", "education": "대학 졸업", "income": 0}
CHEONAN = {**HAYOUNG, "name": "천안 거주 청년", "region": "충청남도 천안시"}
CONDITION_EXAMPLES = [
    ("EP-4645", "은평구청 · 원문 문장을 LLM 이 정리"),
    ("20261101005400214669", "온통청년 · 코드를 이름으로 변환"),
]

PAUSE = "--pause" in sys.argv
NO_LLM = "--no-llm" in sys.argv


def title(number, text):
    print("\n" + "=" * 64)
    print(f" [{number}] {text}")
    print("=" * 64)


def pause():
    if PAUSE:
        input("\n▶ Enter 를 누르면 다음 단계로 넘어갑니다 ")


def short(values, limit=3):
    if not values:
        return "확인 필요"
    return ", ".join(values[:limit]) + (f" 외 {len(values) - limit}" if len(values) > limit else "")


# ---------------------------------------------------------------

def step_tests():
    title(1, "단위 테스트 — 판단 흐름·안전장치·형식·지역 변환·전체 교체 (API 비용 없음)")
    done = subprocess.run([sys.executable, "-X", "utf8", "-m", "unittest", "tests.test_collector_agent"],
                          capture_output=True, text=True, encoding="utf-8")
    lines = [line for line in (done.stderr or "").splitlines() if line.startswith(("Ran ", "OK", "FAILED"))]
    print("  " + " · ".join(lines) if lines else "  테스트 결과를 읽지 못했습니다. tests 폴더를 확인하세요.")


def step_refresh():
    title(2, "수집 트리거 — 전날 정책을 지우고 전부 새로 가져와 교체 (오케스트레이터가 매일 00:00 호출)")
    print("  ※ 시연에서는 온통청년을 캐시로 불러오고, 은평구청은 실제 페이지를 읽어 LLM 으로 정리합니다.\n")
    result = refresh.refresh(fetch_youth=False)
    print(f"\n  상태: {result['status']} · {result['message']}")
    for name, info in result["data"]["sources"].items():
        state = "오늘 것으로 교체" if info["replaced"] else "전날 유지"
        print(f"  - {name}: {info['count']}건 · {state} · {info['note']}")


def step_list():
    title(3, "키워드 없이 전체 목록 — 거주 지역에 맞는 정책만 (LLM 없이)")
    store = policy_store.load_store()
    print(f"  저장소 기준: {store['updated_at']} · 전체 {len(store['policies'])}건\n")
    results = {}
    for profile in (HAYOUNG, CHEONAN):
        listed = collector_agent.collect("", profile)
        results[profile["region"]] = {p["policy_id"]: p for p in listed["data"]["policies"]}
        print(f"  ■ {profile['region']}: {len(listed['data']['policies'])}건")
        for policy in listed["data"]["policies"][:3]:
            print(f"     - {policy['title']} | {short(policy.get('region'))}")
    only_here = [p for pid, p in results[HAYOUNG["region"]].items() if pid not in results[CHEONAN["region"]]]
    print(f"\n  은평구 거주자에게만 보이는 정책 {len(only_here)}건 (예시):")
    for policy in only_here[:3]:
        print(f"     - {policy['title']} | {short(policy.get('region'))}")


def step_conditions():
    title(4, "온통청년 조건 컬럼 — 학력·전공요건·취업상태·특화분야·혼인·소득")
    for policy_id, how in CONDITION_EXAMPLES:
        policy = policy_store.get_policy(policy_id)
        if not policy:
            print(f"  {policy_id}: 저장소에 없습니다.")
            continue
        print(f"\n  ■ {policy['title']} ({how})")
        print(f"     지역 {short(policy.get('region'))} · 나이 {policy.get('age_min')}~{policy.get('age_max')} · 상태 {policy.get('apply_type')}")
        print(f"     취업상태 {short(policy.get('employment'), 5)} · 학력 {short(policy.get('education'), 5)}")
        print(f"     전공요건 {short(policy.get('major'), 5)} · 특화분야 {short(policy.get('special_target'), 5)}")
        print(f"     혼인 {policy.get('marital') or '확인 필요'} · 소득 {(policy.get('income') or {}).get('text') or '확인 필요'}")
        print(f"     원문에 없어 비워 둔 항목: {', '.join(policy.get('missing_fields') or []) or '없음'}")


def step_agent(number, keyword):
    title(number, f"에이전트 판단 — 이하영 + '{keyword}'")
    plain = policy_store.search_policies(keyword, region=HAYOUNG["region"])
    print(f"  ① 단순 키워드 검색(코드): {len(plain)}건")
    for policy in plain[:5]:
        print(f"     - {policy['title']}")
    if len(plain) > 5:
        print(f"     ... 외 {len(plain) - 5}건")

    print("\n  ② 에이전트 (LLM 판단 + 코드 검사):")
    result = collector_agent.collect(keyword, HAYOUNG, on_progress=lambda p: print(f"     [진행] {p['message']}"))
    print(f"\n     상태: {result['status']}")
    print(f"     확인한 출처: {', '.join(result['searched_sources'])}")
    print(f"     고른 정책: {', '.join(p['title'] for p in result['data']['policies']) or '없음'}")
    print(f"     안내: {result['message']}")


def main():
    store = policy_store.load_store()
    if not store["policies"] and NO_LLM:
        print("저장소가 비어 있습니다. --no-llm 없이 한 번 실행해 수집 트리거부터 진행하세요.")
        return

    step_tests(); pause()
    if NO_LLM:
        print("\n  (--no-llm: 2단계 수집 트리거는 건너뛰고 기존 저장소를 사용합니다)")
    else:
        step_refresh(); pause()
    step_list(); pause()
    step_conditions(); pause()
    if NO_LLM:
        print("\n  (--no-llm: 5·6단계 에이전트 판단은 OpenAI 호출이 필요해 건너뜁니다)")
        return
    step_agent(5, "자격증"); pause()
    step_agent(6, "이력서 사진")
    print("\n" + "=" * 64)
    print(" 시연 끝 · 화면으로 보려면: python -m streamlit run src/agents_gayeong/collector_demo.py")
    print("=" * 64)


if __name__ == "__main__":
    main()
