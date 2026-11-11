"""검색/매칭 에이전트

수집+정제 에이전트(src/agents_gayeong/collector_agent.py)가 돌려준 정책 목록을 받아
사용자 프로필과 조건을 하나씩 비교하고 충족 / 미충족 / 확인필요 로 분류한다.

역할 나누기
  - 수집 에이전트: 키워드와 관련 있는 정책을 찾고, 부족하면 구청까지 추가 탐색
  - 매칭 에이전트(이 파일): 찾은 정책이 '이 사용자에게' 해당하는지 판정하고,
    판단이 안 되는 부분은 원문 근거를 찾거나 사용자에게 되물을 질문을 만든다

코드가 보장하는 것
  - 나이·지역·소득·신청기간처럼 값으로 비교 가능한 조건은 코드로 판정 (LLM 사용 안 함)
  - LLM 이 내린 판정은 근거 문장이 원문(raw_text)에 실제로 있을 때만 인정
  - 판정을 확정하지 못하면 '확인필요'로 남기고 지어내지 않음

에이전트(LLM)가 판단하는 것
  1. 코드로 판정 못 한 조건(자유 문장으로 된 취업 상태, 소득 문장 등)을 원문 근거로 판정
  2. 원문에 있는 추가 요건(중복수급 제한, 무주택 등)을 찾아냄
  3. 사용자에게 무엇을 물어봐야 판정할 수 있는지 결정 (question_to_user)

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_matching.matching_agent          # 저장된 수집 결과로 실행
  python -X utf8 -m src.agents_matching.matching_agent --live   # 수집 에이전트부터 실제 실행
"""

import csv
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

from src.application_status import review_application_status  # 유림님 신청기간 해석 재사용

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # 테스트 환경 등 dotenv 가 없어도 동작
    pass

BASE_DIR = Path(__file__).resolve().parents[2]
REGION_CSV = BASE_DIR / "data" / "official_region_codes.csv"

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# OPENAI_API_KEY 가 없으면 MOCK 모드 (원문 단어 비교로 흉내만 냄)
USE_MOCK_LLM = not os.getenv("OPENAI_API_KEY")

# TODO(팀 합의): 테스트 기준일. 만 나이 계산과 마감 판단에 사용. 비우면 실행 당일
BASE_DATE = os.getenv("MATCHING_BASE_DATE")

# TODO(팀 합의) 신청 기간이 끝난 정책 처리
#   "표시": 자격 판정은 그대로 두고 apply_status 에 '모집 종료' 표시 (수집 에이전트와 같은 방식)
#   "제외": 미충족으로 분류
CLOSED_POLICY_MODE = "표시"

# TODO(팀 합의) 원문 지원대상에 혼인·소득 요건이 아예 없을 때
#   False: 합의안대로 확인필요 / True: 제한 없음으로 보고 통과
TREAT_UNMENTIONED_AS_NO_LIMIT = False

PASS, EXCLUDE, CHECK = "통과", "제외", "확인필요"
UNMENTIONED = "언급없음"  # LLM 전용 값 → 코드에서 PASS 또는 CHECK 로 변환
J_OK, J_NO, J_CHECK = "충족", "미충족", "확인필요"
CLOSED = "모집 종료"

EMPLOYMENT_VALUES = {"미취업", "재직", "자영업", "프리랜서", "창업", "기타", "무관"}

# 기준 중위소득 (월, 원). 2026년 보건복지부 고시값 — 사용 전 고시 원문과 반드시 대조
MEDIAN_INCOME_MONTHLY = {
    1: 2_564_238, 2: 4_199_292, 3: 5_359_036,
    4: 6_494_738, 5: 7_556_719, 6: 8_555_952,
}

# 코드가 직접 아는 질문. LLM 이 만든 needed_user_info 는 LLM 이 쓴 질문을 그대로 쓴다
KNOWN_QUESTIONS = {
    "household_annual": "가구원 전체의 연소득 합계를 알려주시면 중위소득 기준을 확인할 수 있어요. (만 원 단위)",
    "income_annual": "본인의 연소득을 알려주세요. (만 원 단위)",
}


# ---------------------------------------------------------------
# 사용자 프로필 정리 (합의안 형식과 수집 에이전트 테스트 형식 모두 받기)
# ---------------------------------------------------------------

def get_base_date(base_date=None):
    if base_date:
        return base_date if isinstance(base_date, date) else date.fromisoformat(base_date)
    if BASE_DATE:
        return date.fromisoformat(BASE_DATE)
    return date.today()


def full_age(birth_date, base_date):
    b = date.fromisoformat(birth_date)
    return base_date.year - b.year - ((base_date.month, base_date.day) < (b.month, b.day))


def normalize_profile(profile, base_date):
    """합의안 형식(birth_date, income dict)과 간단 형식(age, income 숫자)을 같은 모양으로."""
    income = profile.get("income")
    if isinstance(income, dict):
        annual, household = income.get("annual"), income.get("household_annual")
    else:
        annual, household = income, None

    extra = dict(profile.get("extra_info") or {})
    if household is None and extra.get("household_annual") is not None:
        household = extra["household_annual"]

    if profile.get("birth_date"):
        age = full_age(profile["birth_date"], base_date)
    else:
        age = profile.get("age")

    return {
        "region": profile.get("region"),
        "age": age,
        "marital": profile.get("marital"),
        "employment": profile.get("employment"),
        "education": profile.get("education"),
        "income_annual": annual,
        "household_annual": household,
        "household_size": profile.get("household_size"),
        "extra_info": extra,
    }


# ---------------------------------------------------------------
# 지역 코드 (온통청년 정책은 지역이 5자리 시군구 코드 목록)
# ---------------------------------------------------------------

_REGION_CODES = None


def region_codes():
    """'서울특별시 은평구' → '11380'. data/official_region_codes.csv 에서 읽음."""
    global _REGION_CODES
    if _REGION_CODES is None:
        _REGION_CODES = {}
        if REGION_CSV.exists():
            with REGION_CSV.open(encoding="utf-8-sig") as file:
                for row in csv.DictReader(file):
                    if row["시군구명"] and not row["읍면동명"]:
                        _REGION_CODES[f"{row['시도명']} {row['시군구명']}"] = row["법정동코드"][:5]
    return _REGION_CODES


def user_region_code(user_region):
    return region_codes().get((user_region or "").strip())


# ---------------------------------------------------------------
# 규칙 판정 (코드)
# ---------------------------------------------------------------

def _r(result, reason, need=None):
    return {"result": result, "reason": reason, "need_user_info": need}


def check_region(user, policy):
    regions = policy.get("region")
    if not regions:
        return _r(CHECK, "원문에 거주지 요건이 없음")
    user_region = user["region"] or ""
    parts = user_region.split()
    sido, sigungu = (parts[0], parts[-1]) if len(parts) >= 2 else (user_region, None)

    codes = [r for r in regions if re.fullmatch(r"\d{5}", str(r))]
    if codes:  # 온통청년: 시군구 코드 목록
        code = user_region_code(user_region)
        if code is None:
            return _r(CHECK, f"'{user_region}'의 지역 코드를 찾지 못함")
        if code in codes:
            return _r(PASS, f"거주지 코드 {code}가 정책 적용 지역에 포함")
        return _r(EXCLUDE, f"거주지 {user_region}이(가) 정책 적용 지역({len(codes)}개 시군구)에 없음")

    for r in regions:  # 지역명 (은평구청 등)
        r = str(r).strip()
        if r == "전국" or r == user_region or r == sido or (sigungu and r in (sigungu, f"{sido} {sigungu}")):
            return _r(PASS, f"거주지 {user_region}이(가) 요건 '{r}'에 해당")
        if sido.startswith(r) and len(r) >= 2:  # '서울' 처럼 줄여 쓴 시·도
            return _r(PASS, f"거주지 {user_region}이(가) 요건 '{r}'에 해당")
    return _r(EXCLUDE, f"거주지 {user_region}이(가) 요건 {regions}에 해당하지 않음")


def check_age(user, policy):
    # 온통청년은 제한 없음을 0 으로 주는 경우가 있어 0 은 값 없음으로 본다 (유림님 추천 엔진과 같은 기준)
    lo = policy.get("age_min") or None
    hi = policy.get("age_max") or None
    if lo is None and hi is None:
        return _r(CHECK, "원문에 연령 요건이 없음")
    age = user["age"]
    if age is None:
        return _r(CHECK, "사용자 나이 정보 없음")
    if (lo is None or age >= lo) and (hi is None or age <= hi):
        return _r(PASS, f"만 {age}세, 요건 {lo or ''}~{hi or ''}세")
    return _r(EXCLUDE, f"만 {age}세가 요건 {lo or ''}~{hi or ''}세 범위 밖")


def check_marital(user, policy):
    m = policy.get("marital")
    if m is None:
        return _r(CHECK, "혼인 요건 값 없음")
    if m == "무관" or m == user["marital"]:
        return _r(PASS, f"혼인 요건 '{m}'")
    return _r(EXCLUDE, f"혼인 요건 '{m}'과(와) 다름")


def check_employment(user, policy):
    allowed = policy.get("employment") or []
    if not allowed:
        return _r(CHECK, "취업 상태 요건 값 없음")
    if not all(a in EMPLOYMENT_VALUES for a in allowed):
        # 은평구청처럼 원문 문장이 그대로 들어온 경우 → LLM 이 판단
        return _r(CHECK, f"취업 상태 요건이 문장으로 되어 있음: {allowed}")
    if "무관" in allowed or user["employment"] in allowed:
        return _r(PASS, f"취업 상태 '{user['employment']}' 허용")
    return _r(EXCLUDE, f"취업 상태 '{user['employment']}'이(가) 요건 {allowed}에 없음")


def check_income(user, policy):
    inc = policy.get("income") or {}
    t, v, text = inc.get("type"), inc.get("value"), inc.get("text") or ""
    if t == "무관":
        return _r(PASS, "소득 요건 없음")
    if t is None or t == "기타":
        return _r(CHECK, f"소득 요건 값 없음 또는 해석 필요 '{text}'")
    if v is None:
        return _r(CHECK, f"소득 기준값 누락 '{text}'")

    if t == "연소득":
        if user["income_annual"] is None:
            return _r(CHECK, "본인 연소득 미입력", need="income_annual")
        ok = user["income_annual"] <= v
        return _r(PASS if ok else EXCLUDE, f"연소득 {user['income_annual']}만 원, 기준 {v}만 원 이하")

    if t == "중위소득":
        if user["household_annual"] is None:
            return _r(CHECK, f"가구 소득 미입력 ('{text}' 판단 불가)", need="household_annual")
        monthly = MEDIAN_INCOME_MONTHLY.get(user["household_size"])
        if monthly is None:
            return _r(CHECK, "가구원 수에 맞는 기준 중위소득 값 없음")
        ratio = user["household_annual"] * 10_000 / (monthly * 12) * 100
        ok = ratio <= v
        return _r(PASS if ok else EXCLUDE, f"가구 소득 기준 중위소득 {ratio:.0f}%, 기준 {v}% 이하")

    return _r(CHECK, f"알 수 없는 소득 기준 종류: {t}")


FIELD_LABELS = {
    "region": "거주지",
    "age": "나이",
    "marital": "혼인",
    "employment": "취업 상태",
    "income": "소득",
}

RULES = {
    "region": check_region,
    "age": check_age,
    "marital": check_marital,
    "employment": check_employment,
    "income": check_income,
}


# ---------------------------------------------------------------
# 신청 기간 (자격과 따로 표시)
# ---------------------------------------------------------------

def review_apply(policy, base_date):
    """반환: (apply_status, reason). 값은 유림님 application_status 와 같은 표기."""
    if policy.get("apply_type") == "마감":
        return CLOSED, "원문(메뉴 경로)에 마감으로 표시됨"
    if policy.get("apply_type") == "상시":
        return "상시 모집", "상시 접수"

    start, end = policy.get("apply_start"), policy.get("apply_end")
    if start and end:
        period = f"{start} ~ {end}"
    else:
        period = policy.get("apply_period_text") or ""  # 온통청년: '20260101 ~ 20261231' 형식
    review = review_application_status({"application_period_text": period}, today=base_date)
    return review["status"], review["reason"]


# ---------------------------------------------------------------
# LLM 판단 (코드로 못 한 것만)
# ---------------------------------------------------------------

SYSTEM_PROMPT = """너는 청년정책 매칭 에이전트다. 코드가 판정하지 못한 조건만 정책 원문을 근거로 판정한다.

입력: user(사용자 정보), policy(정책 원문 포함), unresolved(코드가 판정하지 못한 조건과 이유),
      candidate_lines(원문에서 제한·제외 표현이 들어 있어 코드가 골라 둔 문장)

할 일
1. unresolved 의 각 조건을 원문에서 찾아 판정한다.
   - 통과: 원문 조건에 사용자가 해당함
   - 제외: 원문 조건에 사용자가 해당하지 않음
   - 언급없음: 원문 지원대상에 그 조건이 아예 없음
   - 확인필요: 원문에 있지만 사용자 정보만으로 판단할 수 없음
2. 지역·나이·혼인·취업 상태·소득 이외의 추가 자격 요건(중복수급 제한, 무주택, 학력, 다른 사업 참여 이력 등)을 찾는다.
   candidate_lines 는 한 문장도 빠짐없이 검토하고, 자격 요건이면 extra_requirements 에 넣는다.
   user_basis 에는 판정에 쓴 사용자 정보를 쓴다: user 의 필드 이름(예: "education") 또는 "extra_info.키".
   - user 정보나 extra_info 로 확인할 수 없는 요건(사용자의 수급 이력, 주택 소유 여부 등)은
     절대 추측하지 말고 result 를 확인필요로, user_basis 를 null 로 두고 질문을 쓴다.
   extra_info 값은 {"question": 물었던 질문, "answer": 사용자 답} 형식이다.
   다음은 자격 요건이 아니므로 extra_requirements 에 넣지 않는다.
   - 제출서류 안내 (예: "(해당자만 제출) 근로계약서")
   - "~도 지원가능"처럼 대상을 넓혀 주는 예외 중 user 정보로 해당 없음이 분명한 것
     (예: 단기근로자 예외는 미취업자에게 해당 없음)
   - unresolved 에서 이미 판정한 지역·나이·혼인·취업 상태·소득 조건의 반복

규칙
- evidence 에는 원문 문장을 한 글자도 바꾸지 말고 그대로 옮긴다. 원문에 없으면 빈 문자열.
- 원문에 없는 조건을 만들어내지 않는다. 자격을 확정하는 표현을 쓰지 않는다.
- needed_user_info 는 짧은 영어 snake_case 키로 쓴다. user.extra_info 에 같은 의미의 키가 있으면 그 키를 쓴다.
- extra_requirements 의 result 는 통과·제외·확인필요 셋 중 하나만 쓴다. (언급없음은 쓰지 않는다)
- kind: 지원을 막는 조건이면 "제한", "~도 지원가능"처럼 대상을 넓혀 주는 문장이면 "예외허용".
- 모든 extra_requirements 에 question 을 쓴다. 사용자에게 바로 보여줄 한국어 한 문장으로,
  '예'라고 답하면 지원을 막는 상황이 되도록 긍정문으로 쓴다. 부정문("~않으신가요?")은 쓰지 않는다.
  (좋은 예: "올해 국민취업지원제도나 서울시 청년수당을 받으셨나요?", "사업자등록이 되어 있나요?")

아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.
{"field_judgements": [{"field": "employment", "result": "통과|제외|언급없음|확인필요", "evidence": "원문 문장"}],
 "extra_requirements": [{"requirement": "요건 요약", "kind": "제한|예외허용", "result": "통과|제외|확인필요", "evidence": "원문 문장",
                         "user_basis": "필드 이름 또는 extra_info.키 또는 null",
                         "needed_user_info": "키 또는 null", "question": "질문 또는 null"}]}
"""


def parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    return json.loads(text)


RESTRICTION_WORDS = ["중복", "불가", "제외", "참여자", "수급", "무주택", "소유", "이수", "졸업", "재학"]
DOCUMENT_WORDS = ["제출", "서류", "사본", "영수증", "증명서"]  # 제출서류 안내는 자격 요건이 아님


def candidate_lines(policy):
    """원문에서 제한·제외 표현이 있는 줄을 코드로 먼저 골라 LLM 이 빠뜨리지 않게 한다."""
    texts = [policy.get("raw_text") or ""] + [str(v) for v in (policy.get("details") or {}).values()]
    lines = []
    for text in texts:
        for line in re.split(r"[\n]|(?<=[.다])\s+", text):
            line = line.strip()
            if (line and any(w in line for w in RESTRICTION_WORDS)
                    and not any(w in line for w in DOCUMENT_WORDS) and line not in lines):
                lines.append(line)
    return lines[:20]


def llm_input(user, policy, unresolved):
    return {
        "user": {
            "region": user["region"],
            "age": user["age"],
            "marital": user["marital"],
            "employment": user["employment"],
            "education": user["education"],
            "extra_info": user["extra_info"],
        },
        "policy": {
            "title": policy.get("title"),
            "employment": policy.get("employment"),
            "income_text": (policy.get("income") or {}).get("text"),
            "details": policy.get("details"),
            "raw_text": (policy.get("raw_text") or "")[:6000],
        },
        "unresolved": [{"field": f, "reason": c["reason"]} for f, c in unresolved.items()],
        "candidate_lines": candidate_lines(policy),
    }


def call_llm(payload, client=None):
    """LLM 호출부. 수집 에이전트와 같은 OpenAI Responses API 사용."""
    if client is None:
        from openai import OpenAI

        client = OpenAI()
    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM_PROMPT,
        input=json.dumps(payload, ensure_ascii=False),
        temperature=0,  # 같은 입력에 같은 판단이 나오도록
    )
    return parse_json(response.output_text)


def mock_llm(payload):
    """API 키 없이 흐름을 확인하기 위한 흉내. 실제 판단 품질과는 무관."""
    raw = payload["policy"]["raw_text"]
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    user = payload["user"]

    judgements = []
    for item in payload["unresolved"]:
        field = item["field"]
        if field == "employment":
            # 정책 employment 문장이 원문에 그대로 있으면 그 줄을 근거로 사용
            wanted = [e for e in (payload["policy"]["employment"] or []) if user["employment"] and user["employment"] in e]
            hit = next((l for l in lines for e in wanted if e in l), "")
            judgements.append({"field": field, "result": PASS if hit else CHECK, "evidence": hit})
        elif field == "marital":
            hit = next((l for l in lines if "미혼" in l or "기혼" in l), "")
            judgements.append({"field": field, "result": CHECK if hit else UNMENTIONED, "evidence": hit})
        elif field == "income":
            hit = next((l for l in lines if "소득" in l), "")
            judgements.append({"field": field, "result": CHECK if hit else UNMENTIONED, "evidence": hit})

    extras = []
    hit = next((l for l in lines if "중복수급" in l), "")
    if hit:
        answer = user["extra_info"].get("duplicate_benefit")
        if isinstance(answer, dict):
            answer = answer.get("answer") == "예"
        extras.append({
            "requirement": "유사 사업 중복수급 불가",
            "result": CHECK if answer is None else (EXCLUDE if answer else PASS),
            "evidence": hit,
            "user_basis": None if answer is None else "extra_info.duplicate_benefit",
            "needed_user_info": "duplicate_benefit",
            "question": "올해 국민취업지원제도, 서울시 청년수당 등 비슷한 지원을 받으신 적이 있나요?",
        })
    return {"field_judgements": judgements, "extra_requirements": extras}


def _clean_key(value):
    """LLM 이 null 을 문자열 "null" 로 주는 경우까지 정리."""
    if value is None or str(value).strip().lower() in ("", "null", "none"):
        return None
    return str(value).strip()


def has_user_basis(user, basis):
    """판정 근거로 댄 사용자 정보가 실제로 있는지 확인."""
    if not basis:
        return False
    if basis.startswith("extra_info."):
        return user["extra_info"].get(basis.split(".", 1)[1]) is not None
    return user.get(basis) is not None


def _squash(text):
    return re.sub(r"\s+", "", text or "")


def evidence_in_text(evidence, policy):
    """LLM 근거 문장이 원문에 실제로 있는지 확인 (띄어쓰기 차이는 무시)."""
    if not evidence:
        return False
    source = _squash(policy.get("raw_text")) + _squash(json.dumps(policy.get("details") or {}, ensure_ascii=False))
    return _squash(evidence) in source


# ---------------------------------------------------------------
# 정책 1건 평가
# ---------------------------------------------------------------

def evaluate_policy(user, policy, base_date, client=None, mock=USE_MOCK_LLM):
    checks = {field: fn(user, policy) for field, fn in RULES.items()}
    decided_by = {field: "코드" for field in checks}  # 시연 화면용: 누가 판정했는지
    llm_used = False
    reasons, needs, extras_out = [], [], []

    # 1) 코드가 확인필요로 남긴 조건 중, 사용자 정보 부족이 아닌 것만 LLM 에게 넘김
    unresolved = {f: c for f, c in checks.items() if c["result"] == CHECK and not c["need_user_info"]}
    if unresolved or policy.get("raw_text"):
        payload = llm_input(user, policy, unresolved)
        try:
            llm = mock_llm(payload) if mock else call_llm(payload, client)
            llm_used = True
        except Exception as error:  # LLM 실패해도 규칙 판정 결과는 살림
            llm = {"field_judgements": [], "extra_requirements": []}
            reasons.append(f"LLM 판단 실패로 규칙 판정만 사용 ({error.__class__.__name__})")

        for j in llm.get("field_judgements", []):
            field, result, evidence = j.get("field"), j.get("result"), j.get("evidence", "")
            if field not in unresolved:
                continue
            if result == UNMENTIONED:
                result = PASS if TREAT_UNMENTIONED_AS_NO_LIMIT else CHECK
                checks[field] = _r(result, "원문 지원대상에 해당 요건 언급 없음")
                decided_by[field] = "LLM"
            elif result in (PASS, EXCLUDE):
                if evidence_in_text(evidence, policy):  # 근거가 원문에 있을 때만 인정
                    checks[field] = _r(result, f"원문 근거: {evidence}")
                    decided_by[field] = "LLM"
                else:
                    checks[field]["reason"] += f" (LLM이 '{result}'라고 했으나 근거 '{evidence}'가 원문에 없어 보류)"
                    decided_by[field] = "LLM 근거 보류"
            elif result == CHECK and evidence:
                checks[field]["reason"] += f" / 원문: {evidence}"
                decided_by[field] = "LLM"

        for n, req in enumerate(llm.get("extra_requirements", []), start=1):
            evidence = req.get("evidence", "")
            if not evidence_in_text(evidence, policy):
                continue  # 원문에 없는 요건은 버림
            if req.get("kind") == "예외허용":
                continue  # 대상을 넓혀 주는 예외는 이미 통과한 사람을 막지 않으므로 판정에서 뺌
            result = req.get("result", CHECK)
            if result not in (PASS, EXCLUDE, CHECK):  # '언급없음' 등 허용하지 않은 값은 되묻기로
                result = CHECK
            key = _clean_key(req.get("needed_user_info")) or f"extra_{n}"
            basis = _clean_key(req.get("user_basis"))
            note = ""
            # 사용자 정보에 근거하지 않은 통과·제외는 추측으로 보고 되묻기로 바꾼다
            if result in (PASS, EXCLUDE) and not has_user_basis(user, basis):
                note = f"LLM이 '{result}'라고 했으나 판단에 쓴 사용자 정보가 없어 확인필요로 변경"
                result = CHECK
            extras_out.append({"requirement": req.get("requirement"), "result": result,
                               "evidence": evidence, "key": key, "note": note})
            if result == CHECK and key not in user["extra_info"]:
                question = _clean_key(req.get("question")) or f"원문의 다음 조건에 걸리는 상황이 있으신가요? “{evidence}”"
                needs.append({"key": key, "question": question, "evidence": evidence})

    # 2) 필드별 판정 → 정책 판정
    results = [c["result"] for c in checks.values()] + [e["result"] for e in extras_out]
    if EXCLUDE in results:
        judgement = J_NO
    elif CHECK in results:
        judgement = J_CHECK
    else:
        judgement = J_OK

    # 3) 신청 기간
    apply_status, apply_reason = review_apply(policy, base_date)
    if apply_status == CLOSED and CLOSED_POLICY_MODE == "제외":
        judgement = J_NO

    for field, c in checks.items():
        if c["result"] != PASS:
            reasons.append(f"[{field}] {c['reason']}")
        if c["need_user_info"]:
            needs.append({"key": c["need_user_info"], "question": KNOWN_QUESTIONS.get(c["need_user_info"])})
    reasons += [f"[추가요건] {e['requirement']}: {e['evidence']}" for e in extras_out if e["result"] != PASS]
    passed = [f"[{f}] {c['reason']}" for f, c in checks.items() if c["result"] == PASS]

    item = {
        "policy_id": policy["policy_id"],
        "title": policy.get("title"),
        "judgement": judgement,
        "reasons": reasons or passed,  # 충족이면 통과 근거를, 아니면 걸린 이유를 보여줌
        "passed": passed,
        "missing_info": [f for f, c in checks.items() if c["result"] == CHECK]
                        + [n["key"] for n in needs if n["key"] not in checks],
        "apply_status": apply_status,
        "apply_reason": apply_reason,
        # 시연·디버깅용 판정 과정 (오케스트레이터는 쓰지 않아도 됨)
        "trace": {
            "fields": [
                {"field": f, "label": FIELD_LABELS[f], "result": c["result"],
                 "reason": c["reason"], "decided_by": decided_by[f]}
                for f, c in checks.items()
            ],
            "extras": extras_out,
            "llm_used": llm_used,
        },
    }
    return item, needs


# ---------------------------------------------------------------
# 다음 행동 결정 + 응답
# ---------------------------------------------------------------

JUDGEMENT_ORDER = {J_OK: 0, J_CHECK: 1, J_NO: 2}


def decide(evaluated):
    visible = [(i, n) for i, n in evaluated if i["judgement"] != J_NO]
    if not visible:
        return "insufficient_results", "조건에 맞는 정책이 없습니다.", None

    # 아직 신청할 수 있는 정책에 대해서만 되묻는다 (마감된 정책 때문에 묻지 않음)
    questions = {}
    for item, needs in visible:
        if item["apply_status"] == CLOSED:
            continue
        for need in needs:
            if need["key"] not in questions:
                questions[need["key"]] = {
                    "question": need["question"] or f"'{need['key']}' 정보를 알려주세요.",
                    "evidence": need.get("evidence"),
                }

    ok = sum(1 for i, _ in visible if i["judgement"] == J_OK)
    closed = sum(1 for i, _ in visible if i["apply_status"] == CLOSED)
    summary = f"충족 {ok}건, 확인필요 {len(visible) - ok}건" + (f" (이 중 모집 종료 {closed}건)" if closed else "")

    if questions:
        return "need_user_input", summary + " — 추가 정보가 있으면 더 정확히 판단할 수 있습니다.", {
            "keys": list(questions),
            "text": " / ".join(q["question"] for q in questions.values()),
            "items": [{"key": k, **q} for k, q in questions.items()],
        }
    return "success", summary, None


def envelope(status, data, message, checked_sources):
    return {
        "agent": "matching",
        "status": status,
        "data": data,
        "checked_sources": checked_sources,   # 수집 에이전트와 같은 키 이름
        "message": message,
    }


def match(profile, policies, checked_sources=None, base_date=None, client=None, mock=None):
    """오케스트레이터가 부르는 입구 함수.

    profile  : 사용자 프로필 (합의안 형식 권장)
    policies : 수집 에이전트 응답의 data (정책 리스트)
    반환     : {"agent", "status", "data": {"results", "question_to_user"}, "checked_sources", "message"}
    """
    checked_sources = list(checked_sources or [])
    mock = USE_MOCK_LLM if mock is None else mock
    try:
        base = get_base_date(base_date)
        user = normalize_profile(profile, base)
        if not policies:
            return envelope("insufficient_results", {"results": [], "question_to_user": None},
                            "수집 단계에서 찾은 정책이 없습니다.", checked_sources)

        evaluated = [evaluate_policy(user, p, base, client=client, mock=mock) for p in policies]
        status, message, question = decide(evaluated)
        results = sorted((i for i, _ in evaluated), key=lambda i: JUDGEMENT_ORDER[i["judgement"]])
        return envelope(status, {"results": results, "question_to_user": question, "base_date": base.isoformat()},
                        message, checked_sources)
    except Exception as error:
        return envelope("failed", {"results": [], "question_to_user": None},
                        f"매칭 에이전트 오류: {error}", checked_sources)


def match_collector_result(profile, collector_response, **kwargs):
    """수집 에이전트 응답을 그대로 넘기는 편의 함수."""
    return match(profile, collector_response.get("data") or [],
                 checked_sources=collector_response.get("checked_sources"), **kwargs)


# ---------------------------------------------------------------
# 실행 예시: 이하영
# ---------------------------------------------------------------

HAYOUNG = {
    "user_id": "test-user-01",
    "region": "서울특별시 은평구",
    "birth_date": "1998-02-10",
    "marital": "미혼",
    "employment": "미취업",
    "education": "대학교 졸업",
    "income": {"annual": 0, "household_annual": None},
    "household_size": 4,
    "interest_category": ["일자리"],
    "keywords": ["자격증", "응시료"],
    "extra_info": {},
}

if __name__ == "__main__":
    print(f"LLM: {'MOCK' if USE_MOCK_LLM else MODEL} / 기준일: {get_base_date()}")

    if "--live" in sys.argv:
        from src.agents_gayeong.collector_agent import collect

        collected = collect("자격증", HAYOUNG)
    else:
        fixture = BASE_DIR / "tests" / "fixtures" / "collector_hayoung_jagyeokjeung.json"
        collected = json.loads(fixture.read_text(encoding="utf-8"))

    print("\n===== 1. 실제 수집 결과 그대로 (모집 종료 정책) =====")
    print(json.dumps(match_collector_result(HAYOUNG, collected), ensure_ascii=False, indent=2))

    # 모집 중인 정책이었다면? 같은 정책을 신청 기간 중으로 바꾼 테스트 데이터 (TEST- 접두사)
    open_policies = [
        {**p, "policy_id": "TEST-" + p["policy_id"], "apply_type": "기간",
         "apply_start": "2026-11-01", "apply_end": "2026-11-30"}
        for p in collected.get("data") or []
    ]
    first = match(HAYOUNG, open_policies, collected.get("checked_sources"))
    print("\n===== 2. 모집 중이라고 가정 → 되묻기 =====")
    print(json.dumps(first, ensure_ascii=False, indent=2))

    # 되묻기 답을 extra_info 에 넣어 다시 매칭 (오케스트레이터가 할 일을 흉내)
    if first["status"] == "need_user_input":
        q = first["data"]["question_to_user"]
        answers = {i["key"]: (4000 if i["key"] == "household_annual" else {"question": i["question"], "answer": "아니오"})
                   for i in q["items"]}
        answered = {**HAYOUNG, "extra_info": answers}
        print(f"\n===== 3. 답변 {answers} 반영 후 재매칭 =====")
        print(json.dumps(match(answered, open_policies, collected.get("checked_sources")),
                         ensure_ascii=False, indent=2))
