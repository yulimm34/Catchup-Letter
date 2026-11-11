"""수집+정제 에이전트 (담당: 이가영)

사용자 조건(키워드 + 프로필)을 받아 맞는 정책을 찾아 공통 형식으로 돌려준다.

에이전트(LLM)가 판단하는 것
  1. 온통청년 결과로 충분한가
  2. 부족하면 거주지 기준으로 구청(현재 은평구청)을 추가 탐색할지
  3. 찾은 결과 중 실제로 키워드·프로필에 맞는 정책은 무엇인가
  4. 끝까지 없으면 지어내지 않고 '못 찾음 + 확인한 출처'로 반환

코드가 보장하는 것
  - 실제 데이터는 도구가 가져온 것만 반환 (LLM은 policy_id 만 고름)
  - policy_id 기준 중복 제거, 필수 필드 누락 기록
  - 추가 탐색 최대 2회, 전체 반복 최대 6회
  - 최종 출력은 합의한 20개 컬럼 형식 (schema.finalize)

응답 형식 (데이터 형식 합의안)
  {"agent": "collector", "status": ..., "data": {"policies": [...], "not_found_sources": [...]},
   "message": ..., "searched_sources": [...]}

진행 상태 알림
  collect(..., on_progress=함수) 로 넘기면 단계마다 {"stage": ..., "message": ...} 를 보낸다.
  화면(웹서비스·테스트 화면)은 이 message 를 그대로 보여 주면 된다.

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.collector_agent
"""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from src.agents_gayeong import eunpyeong_source, sample_sources, schema, youth_source

load_dotenv()

# 유림님 프로젝트와 같은 모델 (.env 의 OPENAI_MODEL 값이 우선)
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# True: 샘플 데이터 사용 / False: 실제 도구 사용
USE_SAMPLE_YOUTH = False      # 온통청년: 실제 캐시 사용
USE_SAMPLE_EUNPYEONG = False  # 은평구청: 실제 페이지 실시간 수집

MAX_ROUNDS = 6         # LLM ↔ 도구 왕복 최대 횟수
MAX_EXTRA_SEARCH = 2   # 구청 추가 탐색 최대 횟수

REQUIRED_FIELDS = ["title", "source_url", "region", "apply_end", "raw_text"]


SYSTEM_PROMPT = """너는 청년정책 수집 에이전트다. 사용자 키워드와 프로필에 맞는 정책을 찾는다.

작업 순서
1. search_youth_policies 로 온통청년을 먼저 검색한다.
2. 결과 중 키워드와 실제로 관련 있고 사용자 거주지·조건에 맞을 수 있는 정책이 없으면,
   사용자 거주지의 구청을 search_eunpyeong_policies 로 추가 검색한다.
   (현재 지원하는 구청은 은평구청뿐이다. 거주지가 은평구가 아니면 추가 검색하지 않는다.)
3. 찾은 결과가 실제 정책 공고인지, 키워드와 관련 있는지 판단해 고른다.

규칙
- 도구 결과에 없는 정책을 절대 만들어내지 않는다.
- policy_ids 에는 도구 결과에 나온 policy_id 만 넣는다.
- 자격 충족 여부를 확정하지 않는다. 그 판단은 다음 단계(매칭)가 한다.
- apply_type 이 "마감"인 정책도 키워드와 관련 있으면 고르되, message 에 마감되었다는 사실을 반드시 알린다.

모든 검색이 끝나면 아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.
{"status": "success" 또는 "insufficient_results",
 "policy_ids": ["골라낸 정책 id"],
 "message": "어떤 출처를 확인했고 왜 이 정책을 골랐는지, 못 찾았다면 원문 확인·문의 안내를 한국어로 2~3문장"}
"""


TOOLS = [
    {
        "type": "function",
        "name": "search_youth_policies",
        "description": "온통청년(청년정책 공식 API)에서 키워드와 지역으로 정책을 검색한다.",
        "parameters": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "검색 키워드"},
                "region": {"type": "string", "description": "사용자 거주 지역"},
            },
            "required": ["keyword", "region"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "search_eunpyeong_policies",
        "description": "은평구청 공고에서 키워드로 정책을 검색한다. 온통청년 결과가 부족할 때만 사용한다.",
        "parameters": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "검색 키워드"},
            },
            "required": ["keyword"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]


# ---------------------------------------------------------------
# 도구: 실제 데이터를 가져오는 부분 (LLM 없이 코드로 동작)
# ---------------------------------------------------------------

def search_youth_policies(keyword, region):
    if USE_SAMPLE_YOUTH:
        return sample_sources.search_samples(sample_sources.YOUTH_SAMPLES, keyword)
    return youth_source.search(keyword, region)


def search_eunpyeong_policies(keyword):
    if USE_SAMPLE_EUNPYEONG:
        return sample_sources.search_samples(sample_sources.EUNPYEONG_SAMPLES, keyword)
    return eunpyeong_source.search(keyword)


def clean_policy(policy):
    """정제: 필수 필드가 비어 있으면 missing_fields 에 기록한다.
    TODO: 유림님 data_quality.py / normalize_policy_data.py 로 교체 가능."""
    missing = set(policy.get("missing_fields") or [])
    for field in REQUIRED_FIELDS:
        if not policy.get(field):
            missing.add(field)
    policy["missing_fields"] = sorted(missing)
    return policy


def region_view(region):
    """전국 정책은 지역 코드가 수백 개라 LLM 에게는 개수만 보여 준다."""
    if len(region) > 5:
        return f"{len(region)}개 지역 (광역·전국 단위 가능)"
    return region


def brief(policy):
    """LLM 에게 보여 줄 요약본 (토큰 절약용, 원문은 앞부분만)."""
    return {
        "policy_id": policy["policy_id"],
        "title": policy["title"],
        "source": policy["source"],
        "region": region_view(policy.get("region") or []),
        "age_min": policy.get("age_min"),
        "age_max": policy.get("age_max"),
        "keywords": policy.get("keywords"),
        "apply_type": policy.get("apply_type"),
        "apply_period_text": policy.get("apply_period_text"),
        "missing_fields": policy.get("missing_fields"),
        "raw_text_head": (policy.get("raw_text") or "")[:500],
    }


def run_tool(name, args, store, state):
    report = state.get("report", lambda stage, message: None)
    if name == "search_youth_policies":
        report("searching_youth", f"온통청년에서 '{args['keyword']}' 관련 정책을 찾는 중입니다.")
        results = search_youth_policies(args["keyword"], args["region"])
        state["checked_sources"].add("온통청년")
        if results:
            report("searched_youth", f"온통청년에서 {len(results)}건을 확인했습니다. 관련 있는 정책인지 살펴보는 중입니다.")
        else:
            report("searched_youth", "온통청년에서 일치하는 정책을 찾지 못했습니다.")
    elif name == "search_eunpyeong_policies":
        if state["extra_searches"] >= MAX_EXTRA_SEARCH:
            return {"error": "추가 탐색 한도를 넘었습니다. 지금까지의 결과로 결론을 내세요."}
        state["extra_searches"] += 1
        report("searching_local", "거주 지역 구청(은평구청) 공고를 확인하는 중입니다.")
        results = search_eunpyeong_policies(args["keyword"])
        state["checked_sources"].add("은평구청")
        report("searched_local", f"은평구청에서 {len(results)}건을 확인했습니다.")
    else:
        return {"error": f"알 수 없는 도구: {name}"}

    view = []
    for policy in results:
        policy = clean_policy(dict(policy))
        store.setdefault(policy["policy_id"], policy)  # policy_id 기준 중복 제거
        view.append(brief(store[policy["policy_id"]]))
    return {"count": len(view), "policies": view}


# ---------------------------------------------------------------
# 에이전트 본체
# ---------------------------------------------------------------

def parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    return json.loads(text)


def collect(keyword, profile, client=None, on_progress=None):
    """오케스트레이터가 부르는 입구 함수.

    on_progress: 진행 상태를 받을 함수 (선택). {"stage": 단계, "message": 화면 문구} 를 받는다.
    반환: {"agent", "status", "data": {"policies", "not_found_sources"}, "message", "searched_sources"}
    status: success / insufficient_results / failed
    """
    client = client or OpenAI()
    store = {}

    def report(stage, message):
        if on_progress:
            try:
                on_progress({"stage": stage, "message": message})
            except Exception:
                pass  # 화면 쪽 오류가 에이전트를 멈추지 않도록

    state = {"extra_searches": 0, "checked_sources": set(), "report": report}

    def envelope(status, policies, message):
        searched = sorted(state["checked_sources"])
        found_in = {policy["source"] for policy in policies}
        return {
            "agent": "collector",
            "status": status,
            "data": {
                "policies": policies,
                "not_found_sources": [source for source in searched if source not in found_in],
            },
            "message": message,
            "searched_sources": searched,
        }

    try:
        report("start", "에이전트가 어떤 출처부터 확인할지 판단하는 중입니다.")
        user_input = json.dumps({"keyword": keyword, "profile": profile}, ensure_ascii=False)
        response = client.responses.create(
            model=MODEL, instructions=SYSTEM_PROMPT, input=user_input, tools=TOOLS,
            temperature=0,
        )

        for _ in range(MAX_ROUNDS):
            calls = [item for item in response.output if item.type == "function_call"]
            if not calls:
                break
            outputs = []
            for call in calls:
                result = run_tool(call.name, json.loads(call.arguments), store, state)
                outputs.append({
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": json.dumps(result, ensure_ascii=False),
                })
            response = client.responses.create(
                model=MODEL,
                instructions=SYSTEM_PROMPT,
                previous_response_id=response.id,
                input=outputs,
                tools=TOOLS,
                temperature=0,
            )
        else:
            report("failed", "확인 과정이 길어져 중단했습니다.")
            return envelope("failed", [], "도구 호출 반복 한도를 넘었습니다.")

        report("deciding", "찾은 정책을 검토해 결과를 정리하는 중입니다.")
        decision = parse_json(response.output_text)
        # LLM 이 고른 id 중 도구가 실제로 가져온 정책만 반환 (지어낸 정책 차단)
        selected = [schema.finalize(store[pid]) for pid in decision.get("policy_ids", []) if pid in store]
        status = decision.get("status", "insufficient_results")
        if status == "success" and not selected:
            status = "insufficient_results"
        if status == "success":
            report("done", f"완료: 관련 정책 {len(selected)}건을 찾았습니다.")
        else:
            report("done", "완료: 확인한 출처에서 관련 정책을 찾지 못했습니다.")
        return envelope(status, selected, decision.get("message", ""))

    except Exception as error:  # 오케스트레이터가 다음 행동을 고를 수 있게 failed 로 반환
        report("failed", "처리 중 문제가 생겨 결과를 가져오지 못했습니다.")
        return envelope("failed", [], f"수집 에이전트 오류: {error}")


if __name__ == "__main__":
    hayoung = {
        "name": "이하영",
        "region": "서울특별시 은평구",
        "age": 28,
        "marital": "미혼",
        "employment": "미취업",
        "income": 0,
    }
    for keyword in ["자격증", "이력서 사진"]:
        print(f"\n===== 이하영 + '{keyword}' =====")
        result = collect(keyword, hayoung, on_progress=lambda p: print(f"  [진행] {p['message']}"))
        print(json.dumps(result, ensure_ascii=False, indent=2))
