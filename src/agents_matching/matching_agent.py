"""검색/매칭 에이전트 (담당: 김예원)

수집 에이전트(src/agents_gayeong/collector_agent.py)가 저장소에서 찾아 준 정책을
사용자의 검색 조건과 하나씩 비교해 충족 / 미충족 / 확인필요 로 분류한다.

사용자는 두 종류다. 에이전트는 둘을 구분하지 않고 '검색 조건' 하나만 받는다.
  - 비로그인: 맞춤정책 안내 화면에서 고른 필터가 검색 조건이 된다. 고르지 않은 항목이 많다.
  - 로그인  : 마이페이지에 저장한 내 조건을 불러와 검색 조건으로 쓴다. (화면에서 바꿀 수 있음)
  비어 있는 항목은 '미입력'으로 보고 거르지 않는다. (결과에 '확인하지 않은 조건'으로 표시)

두 가지 모드
  - fast   : 검색 목록용. 코드 규칙만 사용 (LLM 호출 없음, 되묻기 없음). 수백 건도 바로 처리
  - precise: 상세 보기·AI 맞춤형 정책함·소식지용. 코드 규칙 + LLM 원문 판정 + 되묻기

코드가 보장하는 것
  - 나이·지역·혼인·취업상태·학력·특화분야·소득·신청기간처럼 값으로 비교할 수 있는 조건은 코드가 판정
  - LLM 판정은 근거 문장이 원문에 실제로 있을 때만 인정
  - 사용자 정보 없이 내린 LLM 판정(추측)은 확인필요로 바꾸고 되묻기
  - 특화분야(기초생활수급자·장애인 등)와 소득은 LLM 에 보내지 않음 (외부 AI 로 민감 정보 전달 최소화)

판정 기록(trace)에 남기는 것
  - no_limit: 정책 쪽이 '무관·제한없음·전국'이라 통과한 조건. 조건 일치율 계산에서 뺀다
    (조건이 느슨한 정책이 100% 로 보이지 않도록)
  - direct_application (precise 모드): 청년 개인이 직접 신청해 받는 지원인지 (LLM 이 원문 근거로 판정)
    False = 기관·기업·지자체 대상 사업 (예: 펀드 투자, 특구 조성). 근거 문장이 원문에 있을 때만 인정

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_matching.matching_agent          # 저장된 수집 결과로 실행
  python -X utf8 -m src.agents_matching.matching_agent --live   # 수집 에이전트부터 실제 실행
"""

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # 테스트 환경 등 dotenv 가 없어도 동작
    pass

try:  # 가영님 지역명 정리 함수 ('서울 은평구' → '서울특별시 은평구')
    from src.agents_gayeong import region_names
except Exception:  # 법정동 파일이 없거나 모듈이 없어도 동작
    region_names = None

BASE_DIR = Path(__file__).resolve().parents[2]
KST = timezone(timedelta(hours=9))

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# OPENAI_API_KEY 가 없으면 MOCK 모드 (원문 단어 비교로 흉내만 냄)
USE_MOCK_LLM = not os.getenv("OPENAI_API_KEY")

# TODO(팀 합의) 원문 지원대상에 혼인·소득·학력·특화분야 요건이 아예 없을 때
#   False: 합의안대로 확인필요 / True: 제한 없음으로 보고 통과
TREAT_UNMENTIONED_AS_NO_LIMIT = False

PASS, EXCLUDE, CHECK, SKIP = "통과", "제외", "확인필요", "미입력"
UNMENTIONED = "언급없음"  # LLM 전용 값 → 코드에서 PASS 또는 CHECK 로 변환
J_OK, J_NO, J_CHECK = "충족", "미충족", "확인필요"
CLOSED, UPCOMING = "모집 종료", "모집 예정"
NO_LIMIT = "무관"
NATIONWIDE = "전국"

# 설계정의서 v0.3 의 허용 값 (온통청년 조건 화면과 같은 이름)
EMPLOYMENTS = ["재직자", "자영업자", "미취업자", "프리랜서", "일용근로자", "(예비)창업자",
               "단기근로자", "영농종사자", "기타"]
EDUCATIONS = ["고졸 미만", "고교 재학", "고졸 예정", "고교 졸업", "대학 재학", "대졸 예정",
              "대학 졸업", "석·박사", "기타"]
SPECIAL_TARGETS = ["중소기업", "여성", "기초생활수급자", "한부모가정", "장애인", "농업인", "군인",
                   "지역인재", "기타"]
CATEGORIES = ["일자리", "주거", "교육·직업·훈련", "금융·복지·문화", "참여·기타"]

# 예전 합의안 표기 → 현재 표기 (예전 데이터·프로필도 받기 위함)
EMPLOYMENT_ALIASES = {"미취업": "미취업자", "재직": "재직자", "자영업": "자영업자", "창업": "(예비)창업자"}
EDUCATION_ALIASES = {"대학교 졸업": "대학 졸업", "대졸": "대학 졸업", "고졸": "고교 졸업"}

# 기준 중위소득 (월, 원). 2026년 보건복지부 고시값 — 사용 전 고시 원문과 반드시 대조
MEDIAN_INCOME_MONTHLY = {
    1: 2_564_238, 2: 4_199_292, 3: 5_359_036,
    4: 6_494_738, 5: 7_556_719, 6: 8_555_952,
}

FIELD_LABELS = {
    "region": "거주지",
    "age": "나이",
    "marital": "혼인",
    "employment": "취업상태",
    "education": "학력",
    "special_target": "특화분야",
    "income": "소득",
}

KNOWN_QUESTIONS = {
    "household": "가구원 수와 가구 전체 연소득(만 원)을 알려주시면 중위소득 기준을 확인할 수 있어요.",
}


# ---------------------------------------------------------------
# 검색 조건 정리 (비로그인 필터 · 로그인 내 조건 · 예전 프로필 형식 모두 받기)
# ---------------------------------------------------------------

def get_base_date(base_date=None):
    """가영님 schema.py 와 같은 기준: TEST_BASE_DATE, 없으면 한국 시간 오늘."""
    if base_date:
        return base_date if isinstance(base_date, date) else date.fromisoformat(str(base_date))
    value = (os.getenv("TEST_BASE_DATE") or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    return datetime.now(KST).date()


def full_age(birth_date, base_date):
    b = date.fromisoformat(str(birth_date))
    return base_date.year - b.year - ((base_date.month, base_date.day) < (b.month, b.day))


def _as_list(value):
    if value is None or value == "":
        return []
    return list(value) if isinstance(value, (list, tuple, set)) else [value]


def _pick(values, allowed, aliases=None):
    """허용 값만 남김. '무관'·'제한없음'은 고르지 않은 것과 같으므로 빈 리스트."""
    picked = []
    for value in _as_list(values):
        value = (aliases or {}).get(value, value)
        if value in allowed and value not in picked:
            picked.append(value)
    return picked


def _to_int(value):
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def normalize_region(text):
    if not text:
        return None
    text = " ".join(str(text).split())
    if region_names is not None:
        try:
            if region_names.available():
                return region_names.normalize_name(text) or text
        except Exception:
            pass
    return text


def normalize_conditions(conditions, base_date):
    """화면에서 온 검색 조건 → 판정에 쓰는 형식.

    받는 형식 (빈 값·빈 리스트는 '제한없음/미입력'):
      {"user_type": "guest" | "member", "user_id": None,
       "region": "서울특별시 은평구", "birth_date": "1998-02-10", "marital": "미혼",
       "income_range": {"min": 0, "max": 0}, "education": ["대학 졸업"],
       "employment": ["미취업자"], "special_target": [], "categories": ["일자리"],
       "open_only": False, "household": {"size": 4, "annual": None}, "extra_info": {}}
    예전 프로필 형식(age, income 숫자 또는 {"annual", "household_annual"}, household_size)도 받는다.
    """
    c = dict(conditions or {})
    extra = dict(c.get("extra_info") or {})

    # 나이: 생년월일 우선, 없으면 age
    if c.get("birth_date"):
        age = full_age(c["birth_date"], base_date)
    else:
        age = _to_int(c.get("age"))

    # 소득: 범위 (만 원). 예전 형식의 정확한 금액은 min=max 로
    income_range = c.get("income_range") or {}
    low, high = _to_int(income_range.get("min")), _to_int(income_range.get("max"))
    old_income = c.get("income")
    household_annual = None
    if isinstance(old_income, dict):
        if old_income.get("annual") is not None:
            low = high = _to_int(old_income.get("annual"))
        household_annual = _to_int(old_income.get("household_annual"))
    elif old_income is not None and low is None and high is None:
        low = high = _to_int(old_income)

    household = c.get("household") or {}
    household_size = _to_int(household.get("size") or c.get("household_size"))
    household_annual = _to_int(household.get("annual")) or household_annual
    if household_annual is None and extra.get("household_annual") is not None:
        household_annual = _to_int(extra.get("household_annual"))
    if household_size is None and extra.get("household_size") is not None:
        household_size = _to_int(extra.get("household_size"))

    marital = c.get("marital") if c.get("marital") in ("미혼", "기혼") else None

    return {
        "user_type": c.get("user_type") or ("member" if c.get("user_id") else "guest"),
        "user_id": c.get("user_id"),
        "region": normalize_region(c.get("region")),
        "age": age,
        "marital": marital,
        "employment": _pick(c.get("employment"), EMPLOYMENTS, EMPLOYMENT_ALIASES),
        "education": _pick(c.get("education"), EDUCATIONS, EDUCATION_ALIASES),
        "special_target": _pick(c.get("special_target"), SPECIAL_TARGETS),
        "income_min": low,
        "income_max": high,
        "household_size": household_size,
        "household_annual": household_annual,
        "categories": _pick(c.get("categories") or c.get("interest_category"), CATEGORIES),
        "open_only": bool(c.get("open_only")),
        "extra_info": extra,
    }


# ---------------------------------------------------------------
# 규칙 판정 (코드)
# ---------------------------------------------------------------

def _r(result, reason, need=None, no_limit=False):
    """no_limit=True: 정책 쪽에 제한이 없어서 통과한 조건 (일치율 계산에서 뺀다)."""
    return {"result": result, "reason": reason, "need_user_info": need, "no_limit": no_limit}


def _missing(policy, *fields):
    missing = set(policy.get("missing_fields") or [])
    return any(f in missing for f in fields)


def check_region(user, policy):
    if not user["region"]:
        return _r(SKIP, "거주지를 입력하지 않음")
    regions = policy.get("region")
    if not regions:
        return _r(CHECK, "정책의 거주지 요건 값 없음")
    user_words = user["region"].split()
    narrower = []
    for region in regions:
        region = " ".join(str(region).split())
        if region == NATIONWIDE:
            return _r(PASS, "전국 대상 정책", no_limit=True)
        words = region.split()
        if user_words[:len(words)] == words:  # 단어 단위 앞부분 일치 (설계정의서 5.1)
            return _r(PASS, f"거주지 {user['region']}이(가) 요건 '{region}'에 해당")
        if words[:len(user_words)] == user_words:  # 사용자가 더 넓게 고름 (예: 서울특별시만 선택)
            narrower.append(region)
    if narrower:
        return _r(CHECK, f"정책은 {', '.join(narrower[:3])} 등 일부 지역만 대상 (선택한 지역: {user['region']})")
    shown = ", ".join(regions[:3]) + (f" 외 {len(regions) - 3}곳" if len(regions) > 3 else "")
    return _r(EXCLUDE, f"거주지 {user['region']}이(가) 대상 지역({shown})에 없음")


def check_age(user, policy):
    if user["age"] is None:
        return _r(SKIP, "생년월일을 입력하지 않음")
    lo = policy.get("age_min") or None   # 0 은 값 없음으로 본다
    hi = policy.get("age_max") or None
    if lo is None and hi is None:
        if _missing(policy, "age_min", "age_max"):
            return _r(CHECK, "원문에 연령 요건 항목이 없음")
        return _r(PASS, "연령 제한 없음", no_limit=True)
    age = user["age"]
    span = f"{lo or ''}~{hi or ''}세"
    if (lo is None or age >= lo) and (hi is None or age <= hi):
        return _r(PASS, f"만 {age}세, 요건 {span}")
    return _r(EXCLUDE, f"만 {age}세가 요건 {span} 범위 밖")


def check_marital(user, policy):
    if user["marital"] is None:
        return _r(SKIP, "혼인여부를 입력하지 않음")
    m = policy.get("marital")
    if m is None:
        return _r(CHECK, "정책의 혼인 요건 값 없음")
    if m == NO_LIMIT:
        return _r(PASS, "혼인 요건 '무관'", no_limit=True)
    if m == user["marital"]:
        return _r(PASS, f"혼인 요건 '{m}'")
    return _r(EXCLUDE, f"혼인 요건 '{m}'과(와) 다름")


def _check_multi(user_values, policy_values, label, aliases=None):
    """여러 값 항목: 사용자가 고른 값 중 하나라도 정책이 허용하면 통과."""
    if not user_values:
        return _r(SKIP, f"{label}을(를) 선택하지 않음")
    if policy_values is None:
        return _r(CHECK, f"정책의 {label} 요건 값 없음")
    allowed = [(aliases or {}).get(v, v) for v in policy_values]
    if NO_LIMIT in allowed:
        return _r(PASS, f"{label} 제한 없음", no_limit=True)
    hit = [v for v in user_values if v in allowed]
    if hit:
        return _r(PASS, f"{label} '{', '.join(hit)}' 허용 (요건: {', '.join(allowed)})")
    return _r(EXCLUDE, f"{label} '{', '.join(user_values)}'이(가) 요건({', '.join(allowed)})에 없음")


def check_employment(user, policy):
    return _check_multi(user["employment"], policy.get("employment"), "취업상태", EMPLOYMENT_ALIASES)


def check_education(user, policy):
    return _check_multi(user["education"], policy.get("education"), "학력", EDUCATION_ALIASES)


def check_special_target(user, policy):
    targets = policy.get("special_target")
    if not user["special_target"]:
        if targets and NO_LIMIT not in targets:
            # 특정 대상 전용 정책인데 사용자가 특화분야를 고르지 않음 → 거르지 않고 표시만
            return _r(SKIP, f"특화분야를 선택하지 않음 (이 정책은 {', '.join(targets)} 대상)")
        return _r(SKIP, "특화분야를 선택하지 않음")
    return _check_multi(user["special_target"], targets, "특화분야")


def check_income(user, policy):
    inc = policy.get("income") or {}
    t, v, text = inc.get("type"), inc.get("value"), inc.get("text") or ""
    has_range = user["income_min"] is not None or user["income_max"] is not None

    if t == NO_LIMIT:
        return _r(PASS, "소득 요건 없음", no_limit=True)

    if t == "중위소득":
        if user["household_annual"] is None or user["household_size"] is None:
            if not has_range:
                return _r(SKIP, f"소득을 입력하지 않음 (정책 요건: '{text}')")
            return _r(CHECK, f"가구 소득 정보 없음 ('{text}' 판단 불가)", need="household")
        monthly = MEDIAN_INCOME_MONTHLY.get(user["household_size"])
        if monthly is None or v is None:
            return _r(CHECK, "중위소득 비율을 계산할 수 없음")
        ratio = user["household_annual"] * 10_000 / (monthly * 12) * 100
        ok = ratio <= v
        return _r(PASS if ok else EXCLUDE, f"가구 소득 기준 중위소득 약 {ratio:.0f}%, 기준 {v}% 이하")

    if not has_range:
        return _r(SKIP, "소득을 입력하지 않음")
    if t is None or t == "기타":
        return _r(CHECK, f"소득 요건 해석 필요 '{text}'" if text else "정책의 소득 요건 값 없음")

    if t == "연소득":
        if v is None:
            return _r(CHECK, f"소득 기준값 없음 '{text}'")
        low, high = user["income_min"], user["income_max"]
        span = f"{low if low is not None else ''}~{high if high is not None else ''}만 원"
        if low is not None and low > v:
            return _r(EXCLUDE, f"연소득 {span}이(가) 기준 {v}만 원 이하를 넘음")
        if high is not None and high <= v:
            return _r(PASS, f"연소득 {span}, 기준 {v}만 원 이하")
        return _r(CHECK, f"연소득 {span} 범위 일부만 기준 {v}만 원 이하에 해당")

    return _r(CHECK, f"알 수 없는 소득 기준 종류: {t}")


RULES = {
    "region": check_region,
    "age": check_age,
    "marital": check_marital,
    "employment": check_employment,
    "education": check_education,
    "special_target": check_special_target,
    "income": check_income,
}

# LLM 에게 원문 확인을 맡기는 항목. 지역·나이는 코드만 판정
LLM_FIELDS = {"marital", "employment", "education", "income", "special_target"}
# 사용자 값을 LLM 에 보내지 않는 항목: LLM 은 '원문에 요건이 있는지'만 답할 수 있음 (통과·제외 불가)
MENTION_ONLY_FIELDS = {"income", "special_target"}


# ---------------------------------------------------------------
# 신청 기간 (자격과 따로 표시)
# ---------------------------------------------------------------

def review_apply(policy, base_date):
    """반환: (apply_status, reason)."""
    apply_type = policy.get("apply_type")
    if apply_type == "마감":
        return CLOSED, "원문 또는 마감일 기준 마감"
    if apply_type == "상시":
        return "상시 모집", "상시 접수"
    start, end = policy.get("apply_start"), policy.get("apply_end")
    if start or end:
        if end and base_date > date.fromisoformat(end):
            return CLOSED, f"마감일 {end} 지남"
        if start and base_date < date.fromisoformat(start):
            return UPCOMING, f"{start} 접수 시작 예정"
        return "모집 중", f"신청 기간 {start or ''} ~ {end or ''}"
    period = (policy.get("details") or {}).get("신청방법", "")
    hint = period.split("\n")[0] if "신청기간" in period else ""
    return "확인 필요", hint or "신청 기간 정보 없음 (원문 확인)"


# ---------------------------------------------------------------
# LLM 판단 (precise 모드에서만, 코드로 못 한 것만)
# ---------------------------------------------------------------

SYSTEM_PROMPT = """너는 청년정책 매칭 에이전트다. 코드가 판정하지 못한 조건만 정책 원문을 근거로 판정한다.

입력: user(사용자 정보), policy(정책 원문 포함), unresolved(코드가 판정하지 못한 조건과 이유),
      candidate_lines(원문에서 제한·제외 표현이 들어 있어 코드가 골라 둔 문장)

할 일
1. unresolved 의 각 조건을 원문에서 찾아 판정한다.
   income, special_target 은 사용자 값을 주지 않으므로 '언급없음' 또는 '확인필요'로만 답한다.
   - 통과: 원문 조건에 사용자가 해당함
   - 제외: 원문 조건에 사용자가 해당하지 않음
   - 언급없음: 원문 지원대상에 그 조건이 아예 없음
   - 확인필요: 원문에 있지만 사용자 정보만으로 판단할 수 없음
2. 지역·나이·혼인·취업상태·학력·소득 이외의 추가 자격 요건(중복수급 제한, 무주택, 다른 사업 참여 이력 등)을 찾는다.
   candidate_lines 는 한 문장도 빠짐없이 검토하고, 자격 요건이면 extra_requirements 에 넣는다.
   user_basis 에는 판정에 쓴 사용자 정보를 쓴다: user 의 필드 이름(예: "employment") 또는 "extra_info.키".
   - user 정보나 extra_info 로 확인할 수 없는 요건(사용자의 수급 이력, 주택 소유 여부 등)은
     절대 추측하지 말고 result 를 확인필요로, user_basis 를 null 로 두고 질문을 쓴다.
   extra_info 값은 {"question": 물었던 질문, "answer": 사용자 답} 형식이다.
   다음은 자격 요건이 아니므로 extra_requirements 에 넣지 않는다.
   - 제출서류 안내 (예: "(해당자만 제출) 근로계약서")
   - "~도 지원가능"처럼 대상을 넓혀 주는 예외 중 user 정보로 해당 없음이 분명한 것
   - 지역·나이·혼인·취업상태·학력·소득 조건의 반복
3. 이 정책이 청년 '개인'이 직접 신청해서 받는 지원인지 판정한다 (target).
   - direct_application=false: 지원을 받는 쪽이 기업·법인·사회적기업·스타트업·기관·지자체이거나,
     정부가 시설·특구·펀드 등을 만드는 사업이라 개인이 신청할 수 없는 경우
     (예: "스타트업, 사회적 기업 등에 투자", "광역시에 도심융합특구 조성 비용 지원")
   - direct_application=true: 청년 개인(또는 그 가구)이 신청해서 돈·서비스·대출·주택 등을 받는 경우
     (창업을 준비하는 청년 개인이 신청하는 창업 지원은 true)
   - evidence 에는 판단 근거가 된 원문 문장을 그대로 옮긴다.

규칙
- evidence 에는 원문 문장을 한 글자도 바꾸지 말고 그대로 옮긴다. 원문에 없으면 빈 문자열.
- 원문에 없는 조건을 만들어내지 않는다. 자격을 확정하는 표현을 쓰지 않는다.
- extra_requirements 의 result 는 통과·제외·확인필요 셋 중 하나만 쓴다. (언급없음은 쓰지 않는다)
- kind: 지원을 막는 조건이면 "제한", "~도 지원가능"처럼 대상을 넓혀 주는 문장이면 "예외허용".
- 모든 extra_requirements 에 question 을 쓴다. 사용자에게 바로 보여줄 한국어 한 문장으로,
  '예'라고 답하면 지원을 막는 상황이 되도록 긍정문으로 쓴다. 부정문("~않으신가요?")은 쓰지 않는다.
  (좋은 예: "올해 국민취업지원제도나 서울시 청년수당을 받으셨나요?", "사업자등록이 되어 있나요?")
- needed_user_info 는 짧은 영어 snake_case 키로 쓴다. user.extra_info 에 같은 의미의 키가 있으면 그 키를 쓴다.

아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.
{"field_judgements": [{"field": "marital", "result": "통과|제외|언급없음|확인필요", "evidence": "원문 문장"}],
 "extra_requirements": [{"requirement": "요건 요약", "kind": "제한|예외허용", "result": "통과|제외|확인필요",
                         "evidence": "원문 문장", "user_basis": "필드 이름 또는 extra_info.키 또는 null",
                         "needed_user_info": "키 또는 null", "question": "질문 또는 null"}],
 "target": {"direct_application": true, "evidence": "원문 문장"}}
"""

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
    # 특화분야·소득은 보내지 않는다 (민감 정보 최소 전달). 판정은 코드가 이미 했다.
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
            "education": policy.get("education"),
            "income_text": (policy.get("income") or {}).get("text"),
            "details": policy.get("details"),
            "raw_text": (policy.get("raw_text") or "")[:6000],
        },
        "unresolved": [{"field": f, "reason": c["reason"]} for f, c in unresolved.items()],
        "candidate_lines": candidate_lines(policy),
    }


def parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    return json.loads(text)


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


NOT_INDIVIDUAL_WORDS = ["펀드", "투자", "특구", "조성", "스타트업", "사회적 기업", "사회적기업", "법인", "지자체"]


def mock_llm(payload):
    """API 키 없이 흐름을 확인하기 위한 흉내. 실제 판단 품질과는 무관."""
    raw = payload["policy"]["raw_text"]
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    user = payload["user"]

    judgements = []
    for item in payload["unresolved"]:
        field = item["field"]
        words = {"marital": ["미혼", "기혼"], "education": ["졸업", "재학"]}.get(field, [])
        hit = next((l for l in lines if any(w in l for w in words)), "")
        judgements.append({"field": field, "result": CHECK if hit else UNMENTIONED, "evidence": hit})

    extras = []
    hit = next((l for l in lines if "중복수급" in l), "")
    if hit:
        answer = user["extra_info"].get("duplicate_benefit")
        if isinstance(answer, dict):
            answer = answer.get("answer") == "예"
        extras.append({
            "requirement": "유사 사업 중복수급 불가",
            "kind": "제한",
            "result": CHECK if answer is None else (EXCLUDE if answer else PASS),
            "evidence": hit,
            "user_basis": None if answer is None else "extra_info.duplicate_benefit",
            "needed_user_info": "duplicate_benefit",
            "question": "올해 국민취업지원제도, 서울시 청년수당 등 비슷한 지원을 받으셨나요?",
        })

    org = next((l for l in lines if any(w in l for w in NOT_INDIVIDUAL_WORDS)), "")
    target = {"direct_application": not org, "evidence": org}
    return {"field_judgements": judgements, "extra_requirements": extras, "target": target}


def _squash(text):
    return re.sub(r"\s+", "", text or "")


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
    value = user.get(basis)
    return value not in (None, [], "")


def evidence_in_text(evidence, policy):
    """LLM 근거 문장이 원문에 실제로 있는지 확인 (띄어쓰기 차이는 무시)."""
    if not evidence:
        return False
    source = (_squash(policy.get("title")) + _squash(policy.get("raw_text"))
              + _squash(json.dumps(policy.get("details") or {}, ensure_ascii=False)))
    return _squash(evidence) in source


def _as_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    return None


# ---------------------------------------------------------------
# 정책 1건 평가
# ---------------------------------------------------------------

def _judge(results):
    if EXCLUDE in results:
        return J_NO
    if CHECK in results:
        return J_CHECK
    return J_OK


def evaluate_policy(user, policy, base_date, mode="precise", client=None, mock=None):
    mock = USE_MOCK_LLM if mock is None else mock
    checks = {field: fn(user, policy) for field, fn in RULES.items()}
    decided_by = {field: "코드" for field in checks}
    reasons, needs, extras_out = [], [], []
    llm_used = False
    direct_application, target_evidence = None, ""

    # 1) precise 모드: 코드가 확인필요로 남긴 조건 중 정책 쪽 정보가 없는 것을 LLM 에게
    if mode == "precise":
        unresolved = {f: c for f, c in checks.items()
                      if c["result"] == CHECK and not c["need_user_info"] and f in LLM_FIELDS}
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
            if field in MENTION_ONLY_FIELDS and result in (PASS, EXCLUDE):
                result = CHECK  # 사용자 값을 모르는 LLM 의 통과·제외는 인정하지 않음
            if result == UNMENTIONED:
                result = PASS if TREAT_UNMENTIONED_AS_NO_LIMIT else CHECK
                checks[field] = _r(result, "원문 지원대상에 해당 요건 언급 없음", no_limit=(result == PASS))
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
                continue  # 대상을 넓혀 주는 예외는 이미 통과한 사람을 막지 않음
            result = req.get("result", CHECK)
            if result not in (PASS, EXCLUDE, CHECK):  # '언급없음' 등 허용하지 않은 값은 되묻기로
                result = CHECK
            key = _clean_key(req.get("needed_user_info")) or f"extra_{n}"
            basis = _clean_key(req.get("user_basis"))
            note = ""
            if result in (PASS, EXCLUDE) and not has_user_basis(user, basis):
                note = f"LLM이 '{result}'라고 했으나 판단에 쓴 사용자 정보가 없어 확인필요로 변경"
                result = CHECK
            extras_out.append({"requirement": req.get("requirement"), "result": result,
                               "evidence": evidence, "key": key, "note": note})
            if result == CHECK and key not in user["extra_info"]:
                question = (_clean_key(req.get("question"))
                            or f"원문의 다음 조건에 걸리는 상황이 있으신가요? “{evidence}”")
                needs.append({"key": key, "question": question, "evidence": evidence})

        # 개인이 직접 신청하는 지원인지 (기관·기업 대상 사업 거르기용)
        target = llm.get("target") or {}
        flag = _as_bool(target.get("direct_application"))
        target_evidence = target.get("evidence") or ""
        if flag is False and evidence_in_text(target_evidence, policy):
            direct_application = False  # 근거가 원문에 있을 때만 '개인 대상 아님'으로 인정
            reasons.append(f"[지원 대상] 청년 개인이 직접 신청하는 지원이 아님: {target_evidence}")
        elif flag is True:
            direct_application = True

    # 2) 필드별 판정 → 정책 판정 (미입력은 거르지 않음)
    judgement = _judge([c["result"] for c in checks.values()] + [e["result"] for e in extras_out])

    # 3) 신청 기간
    apply_status, apply_reason = review_apply(policy, base_date)

    for field, c in checks.items():
        if c["result"] in (EXCLUDE, CHECK):
            reasons.append(f"[{FIELD_LABELS[field]}] {c['reason']}")
        if c["need_user_info"] and mode == "precise":
            needs.append({"key": c["need_user_info"], "question": KNOWN_QUESTIONS.get(c["need_user_info"])})
    reasons += [f"[추가요건] {e['requirement']}: {e['evidence']}" for e in extras_out if e["result"] != PASS]

    item = {
        "policy_id": policy["policy_id"],
        "title": policy.get("title"),
        "judgement": judgement,
        "reasons": reasons or [f"[{FIELD_LABELS[f]}] {c['reason']}" for f, c in checks.items() if c["result"] == PASS],
        "missing_info": [f for f, c in checks.items() if c["result"] == CHECK]
                        + [n["key"] for n in needs if n["key"] not in checks],
        "unchecked": [FIELD_LABELS[f] for f, c in checks.items() if c["result"] == SKIP],
        "apply_status": apply_status,
        "apply_reason": apply_reason,
        "direct_application": direct_application,
        "trace": {
            "fields": [
                {"field": f, "label": FIELD_LABELS[f], "result": c["result"],
                 "reason": c["reason"], "decided_by": decided_by[f], "no_limit": c.get("no_limit", False)}
                for f, c in checks.items()
            ],
            "extras": extras_out,
            "target_evidence": target_evidence,
            "llm_used": llm_used,
        },
    }
    return item, needs


# ---------------------------------------------------------------
# 다음 행동 결정 + 응답
# ---------------------------------------------------------------

JUDGEMENT_ORDER = {J_OK: 0, J_CHECK: 1, J_NO: 2}


def _filtered_out(user, policy, item):
    """화면 필터(분야 탭·접수 중만 보기)로 목록에서 빼는 정책. 자격과 별개."""
    if user["categories"] and not set(user["categories"]) & set(policy.get("category") or []):
        return "분야"
    if user["open_only"] and item["apply_status"] in (CLOSED, UPCOMING):
        return "접수 중 아님"
    return None


def decide(visible, mode):
    if not visible:
        return "insufficient_results", "조건에 맞는 정책이 없습니다.", None

    questions = {}
    if mode == "precise":
        for item, needs in visible:
            if item["apply_status"] == CLOSED:
                continue  # 마감된 정책 때문에 묻지 않음
            for need in needs:
                if need["key"] not in questions:
                    questions[need["key"]] = {
                        "question": need.get("question") or f"'{need['key']}' 정보를 알려주세요.",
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


def envelope(status, data, message, searched_sources):
    return {
        "agent": "matching",
        "status": status,
        "data": data,
        "message": message,
        "searched_sources": searched_sources,  # 합의안·설계정의서와 같은 키 이름
    }


def match(conditions, policies, searched_sources=None, mode="precise", base_date=None,
          client=None, mock=None, include_excluded=None):
    """오케스트레이터가 부르는 입구 함수.

    conditions : 검색 조건 (normalize_conditions 설명 참고). 비로그인·로그인 같은 형식
    policies   : 정책 리스트 (수집 에이전트 응답의 data.policies)
    mode       : "fast" (목록, LLM 없음) / "precise" (상세·정책함·소식지, LLM + 되묻기)
    include_excluded : 미충족도 결과에 넣을지. 기본값은 fast=False, precise=True
    """
    searched_sources = list(searched_sources or [])
    if mode not in ("fast", "precise"):
        mode = "precise"
    include_excluded = (mode == "precise") if include_excluded is None else include_excluded
    empty = {"results": [], "question_to_user": None, "mode": mode}
    try:
        base = get_base_date(base_date)
        user = normalize_conditions(conditions, base)
        if not policies:
            return envelope("insufficient_results", {**empty, "base_date": base.isoformat()},
                            "수집 단계에서 찾은 정책이 없습니다.", searched_sources)

        evaluated, counts = [], {"total": len(policies), "filtered": 0, "excluded": 0}
        for policy in policies:
            item, needs = evaluate_policy(user, policy, base, mode=mode, client=client, mock=mock)
            reason = _filtered_out(user, policy, item)
            if reason:
                counts["filtered"] += 1
                continue
            if item["judgement"] == J_NO:
                counts["excluded"] += 1
            evaluated.append((item, needs))

        visible = [(i, n) for i, n in evaluated if i["judgement"] != J_NO]
        status, message, question = decide(visible, mode)
        unchecked = sorted({u for i, _ in visible for u in i["unchecked"]})
        if unchecked and visible:
            message += f" · 입력하지 않은 조건({', '.join(unchecked)})은 확인하지 않았습니다."

        shown = evaluated if include_excluded else visible
        results = sorted((i for i, _ in shown), key=lambda i: JUDGEMENT_ORDER[i["judgement"]])
        if mode == "fast":  # 목록에는 판정 과정이 필요 없으므로 가볍게
            for r in results:
                r.pop("trace", None)
        return envelope(status, {"results": results, "question_to_user": question,
                                 "base_date": base.isoformat(), "mode": mode,
                                 "user_type": user["user_type"], "counts": counts},
                        message, searched_sources)
    except Exception as error:
        return envelope("failed", {**empty}, f"매칭 에이전트 오류: {error}", searched_sources)


def match_collector_result(conditions, collector_response, **kwargs):
    """수집 에이전트 응답을 그대로 넘기는 편의 함수 (v0.3 형식, 예전 형식 모두 받음)."""
    data = collector_response.get("data")
    policies = data.get("policies") if isinstance(data, dict) else (data or [])
    sources = collector_response.get("searched_sources") or collector_response.get("checked_sources")
    return match(conditions, policies or [], searched_sources=sources, **kwargs)


# ---------------------------------------------------------------
# 실행 예시
# ---------------------------------------------------------------

# 로그인 사용자: 마이페이지에 저장된 내 조건 (이하영)
HAYOUNG = {
    "user_type": "member",
    "user_id": "test-user-01",
    "region": "서울특별시 은평구",
    "birth_date": "1998-02-10",
    "marital": "미혼",
    "income_range": {"min": 0, "max": 0},
    "education": ["대학 졸업"],
    "employment": ["미취업자"],
    "special_target": [],
    "categories": [],
    "open_only": False,
    "household": {"size": 4, "annual": None},
    "extra_info": {},
}

# 비로그인 사용자: 검색 화면에서 지역과 취업상태만 고름
GUEST = {
    "user_type": "guest",
    "region": "서울특별시",
    "employment": ["미취업자"],
}

FIXTURE = BASE_DIR / "tests" / "fixtures" / "collector_v3_hayoung_jagyeokjeung.json"


def _show(title, response):
    print(f"\n===== {title} =====")
    print(json.dumps(response, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    print(f"LLM: {'MOCK' if USE_MOCK_LLM else MODEL} / 기준일: {get_base_date()}")

    if "--live" in sys.argv:
        from src.agents_gayeong.collector_agent import collect

        collected = collect("자격증", HAYOUNG)
    else:
        collected = json.loads(FIXTURE.read_text(encoding="utf-8"))

    _show("1. 비로그인 · 빠른 검색 (목록)", match_collector_result(GUEST, collected, mode="fast"))
    _show("2. 로그인(이하영) · 정밀 판정 (실제 공고, 마감)", match_collector_result(HAYOUNG, collected))

    policies = (collected.get("data") or {}).get("policies") or []
    base = get_base_date()
    open_policies = [
        {**p, "policy_id": "TEST-" + p["policy_id"], "apply_type": "기간",
         "apply_start": base.replace(day=1).isoformat(), "apply_end": (base + timedelta(days=20)).isoformat()}
        for p in policies
    ]
    first = match(HAYOUNG, open_policies, collected.get("searched_sources"))
    _show("3. 로그인(이하영) · 모집 중이라고 가정 → 되묻기", first)

    if first["status"] == "need_user_input":
        answers = {i["key"]: {"question": i["question"], "answer": "아니오"}
                   for i in first["data"]["question_to_user"]["items"] if i["key"] != "household"}
        answered = {**HAYOUNG, "extra_info": answers}
        _show("4. 답변 반영 후 재판정", match(answered, open_policies, collected.get("searched_sources")))
