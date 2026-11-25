"""메일 발송 에이전트 (담당: 김예원)

로그인한 사용자에게 맞춤 소식지(이미지 한 장)를 만들어, 사람이 승인한 뒤에만 보낸다.
소식지 = 사용자가 내 정책함에 저장(스크랩)한 정책이 먼저, 남는 칸은 AI 맞춤 추천으로 채움.
정책 개수는 마이페이지 소식지 유형(layout_3 / layout_4 / layout_5)을 따르고, 칸은 항상 꽉 채운다.
AI 추천 우선순위: 관심 분야 + 충족 → 관심 분야 + 확인필요 → 다른 분야 + 충족 → 다른 분야 + 확인필요 → …
같은 순위 안에서는 사용자 조건(기혼·재직자 등)을 실제로 요구하는 정책, 스크랩과 비슷한 정책이 먼저.
이름·이메일·저장 정책은 오케스트레이터(스케줄러)가 로그인 사용자 정보로 넘겨준다.

발송 조건 (하나라도 빠지면 보내지 않음 = decision "skip")
  1. 회원가입한 회원 (이메일 있음)
  2. 내 정책함에 저장(스크랩)한 정책이 있음
  3. 마이페이지 소식지 설정(주기·레이아웃·수신시간) + 수신 동의   ← 스케줄러가 확인
  4. 개인정보 설정 > 나의 조건 8개 모두 설정
     (지역, 생년월일, 혼인여부, 연소득, 학력, 취업상태, 특화분야, 관심분야)
후보가 모자라면 있는 만큼(최소 3개) 넣고, 3개도 안 되면 보내지 않는다.

흐름
  1. 후보 모으기 (코드)        스크랩 정책 + 내 조건으로 빠른 검색한 추천 후보. 이미 보낸 정책은 제외
                                (단, 스크랩 정책이 7일 안에 마감되면 다시 알려 줌)
  2. 재확인 (매칭 에이전트)    후보를 정밀 판정으로 다시 확인. 모집 종료 탈락.
                                AI 추천은 판정으로 순위를 매김 (충족이 먼저, 개인 대상 아님·다른 대상 전용은 맨 뒤)
                                부족하면 다음 후보를 더 확인해 칸을 꽉 채움. 저장한 정책은 판정과 관계없이 넣음
  3. 판단 (LLM + 코드 규칙)     보낼지 말지, 무엇을, 어떤 순서로. 개수는 레이아웃 값. 결과는 코드가 다시 검사
  4. 소식지 만들기 (코드)       카드 내용·신청기간·조건 일치율은 정책 데이터에서만 가져옴 (LLM 이 쓰지 않음)
                                카드 순서 = 일치율 높은 순 (맨 위 큰 칸 → 좌 → 우 → 다음 줄)
  5. 사람 승인 (코드로 강제)    approved=True 가 아니면 발송 함수가 동작하지 않음
  6. 발송 + 기록                보낸 정책을 사용자별로 기록해 다음 소식지에서 중복 방지

응답 형식 (합의안)
  {"agent": "mail", "status": ..., "data": {"decision": "send"|"skip", "reason", "draft", "approved", "sent_at"},
   "message", "searched_sources"}
  draft["layout"], draft["letter"]["layout"] 에 실제로 그릴 레이아웃 개수(3/4/5)가 들어간다.

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_mail.mail_agent                      # 이하영 시험 소식지 초안 (3개 레이아웃)
  python -X utf8 -m src.agents_mail.mail_agent --layout 5           # 5개 레이아웃으로 초안 만들기
  python -X utf8 -m src.agents_mail.mail_agent --send 받는주소       # 초안 확인 후 승인 → 실제 발송
"""

import json
import math
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from src.agents_mail import newsletter
from src.agents_matching import matching_agent as matching

BASE_DIR = Path(__file__).resolve().parents[2]
OUT_DIR = BASE_DIR / "test_results" / "mail"
SENT_LOG = BASE_DIR / "data" / "mail_sent_log.json"   # .gitignore 에 추가 권장 (사용자 기록)
KST = timezone(timedelta(hours=9))

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
USE_MOCK_LLM = not os.getenv("OPENAI_API_KEY")

MIN_ITEMS, MAX_ITEMS, TARGET_ITEMS = 3, 5, 4   # TARGET_ITEMS 는 레이아웃 값이 없을 때만 쓰는 기본값
AI_RECHECK_LIMIT = 12       # 정밀 판정(LLM)으로 한 번에 다시 확인할 추천 후보 수
AI_MAX_BATCHES = 3          # 좋은 후보가 모자라면 다음 후보를 더 확인하는 최대 횟수 (12 × 3 = 36건)
REMIND_DAYS = 7             # 이미 보낸 스크랩 정책도 이 날짜 안에 마감되면 다시 알림

PERIOD_LABELS = {"weekly": "이번 주", "biweekly": "이번 2주", "monthly": "이번 달"}
STATUS_LABELS = {"모집 중": "진행중", "상시 모집": "상시", "모집 예정": "모집 예정", "확인 필요": "공고 확인"}

# 마이페이지 소식지 유형 → 정책 개수 (모르는 값이면 3개)
LAYOUT_COUNTS = {"layout_3": 3, "layout_4": 4, "layout_5": 5}


def _layout_count(settings):
    return LAYOUT_COUNTS.get((settings or {}).get("type"), 3)


# ---------------------------------------------------------------
# 보낸 기록
# ---------------------------------------------------------------

def load_sent_log(path=SENT_LOG):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_sent_log(log, path=SENT_LOG):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


def sent_ids(log, user_id):
    return {row["policy_id"] for row in log.get(user_id, [])}


# ---------------------------------------------------------------
# 0. 발송 조건: 나의 조건 8개
# ---------------------------------------------------------------

def _raw_conditions(user):
    """마이페이지 '나의 조건 설정'에 저장된 값 그대로 (스케줄러가 user["raw_conditions"]로 넘김).
    없으면 매칭용으로 바뀐 값에서 가져온다."""
    raw = user.get("raw_conditions")
    if isinstance(raw, dict):
        return raw
    income = user.get("income_range") or {}
    return {"region": user.get("region"), "birthdate": user.get("birth_date"), "marital": user.get("marital"),
            "income_min": income.get("min"), "income_max": income.get("max"),
            "education": user.get("education"), "employment": user.get("employment"),
            "special": user.get("special_target"), "interests": user.get("categories") or user.get("interest_category")}


def _filled(value):
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, tuple, set)):
        return any(_filled(v) for v in value)
    return True  # 숫자 0 도 '설정함'


def missing_conditions(user):
    """비어 있는 '나의 조건' 항목 이름 목록. '제한없음', '전체', 연소득 0 은 설정한 것으로 본다."""
    raw = _raw_conditions(user)
    checks = [("지역", raw.get("region")), ("생년월일", raw.get("birthdate")), ("혼인여부", raw.get("marital")),
              ("연소득", [raw.get("income_min"), raw.get("income_max")]), ("학력", raw.get("education")),
              ("취업상태", raw.get("employment")), ("특화분야", raw.get("special")),
              ("관심분야", raw.get("interests"))]
    return [label for label, value in checks if not _filled(value)]


def _as_list(value):
    if value is None:
        return []
    return [str(v) for v in (value if isinstance(value, (list, tuple)) else [value]) if str(v).strip()]


def condition_chips(user, base):
    """소식지 맨 위 큰 칸 아래에 보여 줄 '나의 조건' 칩 (예: 서울, 만 28세, 미혼, 연소득 0원 ...).
    '제한없음'·'전체'는 조건이 아니므로 칩에서 뺀다."""
    raw = _raw_conditions(user)
    chips = []
    if _filled(raw.get("region")) and raw.get("region") != "전체":
        sigungu = raw.get("sigungu")
        chips.append(f'{raw["region"]} {sigungu}' if _filled(sigungu) and sigungu != "전체" else str(raw["region"]))
    birth = str(raw.get("birthdate") or "")[:10]
    try:
        born = date.fromisoformat(birth)
        chips.append(f"만 {base.year - born.year - ((base.month, base.day) < (born.month, born.day))}세")
    except ValueError:
        pass
    if _filled(raw.get("marital")) and raw.get("marital") not in ("무관", "제한없음"):
        chips.append(str(raw["marital"]))
    low, high = raw.get("income_min"), raw.get("income_max")
    if low is not None or high is not None:
        def won(v):
            return "0원" if not v else f"{int(v):,}만 원"
        chips.append(f"연소득 {won(low)}" if (low or 0) == (high or 0) else f"연소득 {won(low)}~{won(high)}")
    for key in ("education", "employment", "special", "interests"):
        chips += [v for v in _as_list(raw.get(key)) if v not in ("제한없음", "전체")]
    return list(dict.fromkeys(chips))


# ---------------------------------------------------------------
# 1. 후보 모으기
# ---------------------------------------------------------------

def d_day(policy, base):
    end = policy.get("apply_end")
    if not end or policy.get("apply_type") in ("상시", "마감"):
        return None
    return (date.fromisoformat(end) - base).days


def match_conditions(user):
    """매칭에 넘길 조건. 관심 분야는 '거르기'가 아니라 '우선순위'로만 쓰므로 분야 필터는 뺀다."""
    return {**user, "categories": [], "interest_category": [], "open_only": False}


def interests(user):
    return user.get("categories") or user.get("interest_category") or []


STOPWORDS = {"청년", "지원", "사업", "정책", "운영", "프로그램", "지원사업", "추진", "모집", "신청", "대상",
             "위한", "통한", "관련", "제공", "경우", "이상", "이하", "단위", "기타"}
JOSA = re.compile(r"(으로|에서|에게|까지|부터|을|를|이|가|은|는|의|에|로|과|와|도|및)$")


def _policy_text(policy):
    details = policy.get("details") or {}
    return " ".join([policy.get("title") or "", " ".join(map(str, policy.get("keywords") or [])),
                     str(details.get("상세내용") or "")[:400]])


def _key_words(policy):
    """정책의 핵심 단어 (제목·키워드·상세내용 앞부분). 조사·흔한 단어는 뺀다."""
    words = set()
    for word in re.findall(r"[가-힣A-Za-z0-9]{2,}", _policy_text(policy)):
        word = JOSA.sub("", word) if len(word) > 2 else word
        if len(word) >= 2 and word not in STOPWORDS:
            words.add(word)
    return words


def similarity(scrap_words, policy):
    """스크랩한 정책들의 핵심 단어가 이 정책에 몇 개 나오는지."""
    text = _policy_text(policy)
    return sum(1 for word in scrap_words if word in text)


# 특정 대상만 받는 정책을 알아보는 단어. 사용자가 해당 특화분야를 고르지 않았으면 AI 추천에서 뺀다.
# (값: 이 단어가 있어도 추천해도 되는 사용자의 특화분야. 빈 튜플이면 마이페이지 선택지로 확인할 수 없어 항상 뺌)
TARGET_GROUP_WORDS = {
    "자립준비청년": (), "보호종료": (), "북한이탈": (), "다문화": (), "취약계층": (),
    "저소득": ("기초생활수급자",), "수급자": ("기초생활수급자",), "차상위": ("기초생활수급자",),
    "한부모": ("한부모가정",), "장애인": ("장애인",), "농업인": ("농업인",), "영농": ("농업인",),
    "제대군인": ("군인",), "장병": ("군인",),
    # 자녀·출산 정보는 마이페이지에서 받지 않으므로 확인할 수 없음 → 항상 다른 대상 전용으로 봄
    "신생아": (), "출산": (), "임신": (), "임산부": (), "다자녀": (), "자녀": (),
}

# 제목만 봐도 개인이 신청하는 지원이 아닌 사업 (시설·특구·펀드를 만드는 사업)
INSTITUTION_TITLE_WORDS = ["확충", "조성", "건립", "구축", "설치", "펀드", "특구", "인프라", "기반 마련", "활성화 사업"]


def institution_project(policy, r=None):
    """시설·특구·펀드 등을 만드는 사업인지 (청년 개인이 신청해 받는 지원이 아님)."""
    if r is not None and r.get("direct_application") is False:
        return True
    title = policy.get("title") or ""
    return any(word in title for word in INSTITUTION_TITLE_WORDS)


# 내 상황(나의 조건)과 관심 분야를 나타내는 단어. 정책 제목·상세내용에 많이 나올수록 '내 상황에 맞춘 정책'
SITUATION_WORDS = {
    ("marital", "기혼"): ["신혼", "신혼부부", "결혼", "부부", "혼인"],
    ("marital", "미혼"): ["1인 가구", "1인가구", "미혼"],
    ("employment", "재직자"): ["근로자", "직장인", "재직", "중소기업"],
    ("employment", "미취업자"): ["구직", "취업준비", "취준", "미취업"],
    ("employment", "자영업자"): ["자영업", "소상공인"],
    ("employment", "예비창업자"): ["창업"],
    ("interests", "주거"): ["전세", "월세", "임차", "보증금", "주택", "주거비", "임대", "버팀목", "이사"],
    ("interests", "일자리"): ["취업", "채용", "일자리", "구직", "인턴", "면접"],
    ("interests", "교육·자립훈련"): ["교육", "훈련", "자격증", "강의", "수강"],
    ("interests", "금융·복지·문화"): ["대출", "적금", "자산", "통장", "문화", "복지"],
    ("interests", "참여·기타"): ["참여", "활동", "봉사"],
}


def situation_words(user):
    raw = _raw_conditions(user)
    words = []
    for (key, value), group in SITUATION_WORDS.items():
        if value in _as_list(raw.get(key)) or raw.get(key) == value:
            words += group
    return words


def situation_match(words, policy):
    """내 상황·관심 분야 단어가 정책에 몇 종류 나오는지."""
    text = _policy_text(policy)
    return sum(1 for word in set(words) if word in text)


def other_target_group(user, policy):
    """이 정책이 사용자에게 해당하지 않는 특정 대상 전용인지. 해당하면 그 대상 이름, 아니면 None."""
    mine = set(user.get("special_target") or [])
    targets = [t for t in (policy.get("special_target") or []) if t not in ("무관", "제한없음", "기타")]
    if targets and not mine & set(targets):
        return targets[0]
    details = policy.get("details") or {}
    text = (policy.get("title") or "") + " " + str(details.get("상세내용") or "")[:200]
    for word, allowed in TARGET_GROUP_WORDS.items():
        if word in text and not mine & set(allowed):
            return word
    return None


PLACE_IN_TITLE = re.compile(r"[가-힣]{1,4}(?:시|군|구)(?=[\s·ㆍ,)\]]|$)")


def _title_place_outside(user_sido, policy):
    """정책 이름 앞쪽의 시·군·구 이름이 사용자 시·도 밖의 곳인지 (예: 경기도 사용자에게 '화순군 …')."""
    names = getattr(matching, "region_names", None)
    if names is None or not user_sido:
        return False
    title = (policy.get("title") or "")[:20]
    for word in PLACE_IN_TITLE.findall(title):
        try:
            full = names.normalize_name(word)
        except Exception:
            full = None
        if full and full != "전국" and not full.startswith(user_sido):
            return True
    return False


def narrower_region(user, policy):
    """다른 지역 전용 정책인지.
    - 사용자 지역 밖의 시·군·구 전용 (예: 사용자 '경기도 고양시', 정책 '경기도 구리시')
    - 사용자가 시·도만 골랐는데 정책은 그 안의 일부 시·군·구만 대상 (어느 시·군인지 확인할 수 없음)
    - 정책 이름에 다른 시·도의 시·군·구가 들어 있음 (예: '화순군 만원임대주택 지원')
    추천 순위를 뒤로 보낸다."""
    mine = (matching.normalize_region(user.get("region")) or "").split()
    if not mine:
        return False
    if _title_place_outside(mine[0], policy):
        return True
    regions = [" ".join(str(r).split()) for r in (policy.get("region") or [])]
    if not regions or "전국" in regions:
        return False
    if any(mine[:len(r.split())] == r.split() for r in regions):
        return False  # 사용자 지역이 정책 대상 안에 있음 (경기도 / 경기도 고양시)
    inside = [r for r in regions if r.split()[:len(mine)] == mine]
    return True if not inside else all(len(r.split()) > len(mine) for r in inside)


def _title_key(policy):
    return re.sub(r"[\s·ㆍ\-_()\[\]]", "", policy.get("title") or "")


def in_interest(user, policy):
    liked = set(interests(user))
    return (not liked) or bool(liked & set(policy.get("category") or []))


def collect_candidates(user, scraps, policies, already_sent, base):
    """반환: (스크랩 정책 목록, AI 추천 후보 전체를 좋은 순으로 정렬한 목록)."""
    by_id = {p["policy_id"]: p for p in policies}
    scrap_pool = []
    for pid in scraps:
        policy = by_id.get(pid)
        if not policy:
            continue  # 저장소에서 사라진 정책
        days = d_day(policy, base)
        if pid not in already_sent or (days is not None and 0 <= days <= REMIND_DAYS):
            scrap_pool.append(policy)

    fast = matching.match(match_conditions(user), policies, mode="fast", base_date=base)
    my_words = situation_words(user)
    scrap_words = set()
    for pid in scraps:
        if pid in by_id:
            scrap_words |= _key_words(by_id[pid])
    excluded = set(scraps) | already_sent
    seen_titles = {_title_key(p) for p in scrap_pool}
    ranked = []
    for r in fast["data"]["results"]:
        if r["policy_id"] in excluded or r["apply_status"] == matching.CLOSED:
            continue
        policy = by_id[r["policy_id"]]
        title = _title_key(policy)
        if title in seen_titles:
            continue  # 같은 이름의 정책이 여러 출처에서 들어온 경우 하나만
        seen_titles.add(title)
        days = d_day(policy, base)
        # 개인 대상 아님·다른 대상 전용·다른 시군 전용 → 맨 뒤 / 관심 분야 → 내 상황 단어 → 충족 여부 → 스크랩과 비슷한 정도 → 마감
        ranked.append(((1 if institution_project(policy) else 0,
                        1 if other_target_group(user, policy) else 0,
                        1 if narrower_region(user, policy) else 0,
                        0 if in_interest(user, policy) else 1,
                        -situation_match(my_words, policy),
                        0 if r["judgement"] == matching.J_OK else 1,
                        -similarity(scrap_words, policy),
                        days if days is not None and days >= 0 else 999,
                        len(r["missing_info"]), r["policy_id"]), policy))
    ai_ranked = [policy for _, policy in sorted(ranked, key=lambda x: x[0])]
    return scrap_pool, ai_ranked


# ---------------------------------------------------------------
# 2. 재확인 (매칭 에이전트 정밀 판정) + 조건 일치율
# ---------------------------------------------------------------

def match_score(result):
    """조건 일치율 = 통과한 조건 수 / 확인한 조건 수.
    확인한 조건 = 사용자가 입력했고, 정책 쪽에도 실제 제한이 있는 조건.
    정책이 '무관·제한없음·전국'이라 저절로 통과한 조건은 빼서, 조건이 느슨한 정책이 100% 로 보이지 않게 한다.
    LLM 이 지어낸 숫자가 아니라 매칭 결과에서 바로 계산하므로 근거를 설명할 수 있다."""
    trace = result.get("trace") or {}
    checked = [f for f in trace.get("fields", [])
               if f["result"] != matching.SKIP and not f.get("no_limit")]
    checked += trace.get("extras", [])
    if not checked:
        return None, "자격 조건 제한 없음", 0
    passed = sum(1 for f in checked if f["result"] == matching.PASS)
    return round(passed / len(checked) * 100), f"확인한 조건 {len(checked)}개 중 {passed}개 일치", passed


def recheck(user, pool, base, client=None, mock=None):
    """정밀 판정 + 조건 일치율. 모집 종료만 빼고 모두 돌려준다 (순위는 ai_tier 가 정함).
    passed = 사용자 조건 중 정책이 실제로 요구했고 통과한 개수 (많을수록 내 상황에 맞춘 정책)."""
    if not pool:
        return {}
    response = matching.match(match_conditions(user), pool, mode="precise", base_date=base, client=client, mock=mock)
    checked = {}
    for r in response["data"]["results"]:
        if r["apply_status"] == matching.CLOSED:
            continue
        score, note, passed = match_score(r)
        checked[r["policy_id"]] = {**r, "score": score, "score_note": note, "passed": passed}
    return checked


def ai_tier(user, policy, r):
    """AI 추천 순위 묶음 (작을수록 먼저). 칸은 무조건 채우므로 빼지 않고 뒤로 보낸다.
    0 관심 분야+(충족·확인필요) / 1 다른 분야+(충족·확인필요) / 2 관심 분야+미충족 / 3 다른 분야+미충족
    +6 다른 대상 전용·다른 지역 전용 / +12 개인 대상 아님 / 20 정밀 판정 전
    같은 묶음 안에서는 내 상황 단어(신혼·전세 등) → 충족 먼저 → 내 조건을 실제로 요구한 개수 순."""
    if r is None:
        return 20
    interest = in_interest(user, policy)
    if r["judgement"] == matching.J_NO:
        tier = 2 if interest else 3
    else:
        tier = 0 if interest else 1
    if other_target_group(user, policy) or narrower_region(user, policy):
        tier += 6
    if institution_project(policy, r):
        tier += 12
    return tier


# ---------------------------------------------------------------
# 3. 판단 (LLM) + 코드 검사
# ---------------------------------------------------------------

SYSTEM_PROMPT = """너는 청년정책 소식지 편집 에이전트다. 후보 정책 중 이번 소식지에 넣을 정책을 고른다.

규칙
- 입력의 count 개수만큼 고른다. 후보가 count 보다 적으면 있는 만큼 고른다.
- 사용자가 저장한 스크랩(origin=스크랩) 정책을 먼저 모두 넣고, 자리가 남을 때만 AI 추천(origin=AI 추천)으로 채운다.
- AI 추천은 scrap_titles(사용자가 저장한 정책)와 성격이 비슷한 정책(같은 분야, 비슷한 지원 내용)을 고른다.
- summary 를 읽고 청년 개인이 직접 신청해서 받는 지원이 아닌 것(기업·기관 대상 투자, 시설·특구 조성 등)은 고르지 않는다.
- 마감이 가까운 정책(d_day 가 작은 것)을 앞에 둔다. 조건 일치율(score)이 높은 정책을 우선한다.
- 소식지에 보여 주는 순서는 코드가 조건 일치율 높은 순으로 다시 정렬한다. 너는 어떤 정책을 넣을지에 집중한다.
- 소식지는 항상 보낸다. decision 은 언제나 "send" 다. 후보는 이미 좋은 순서(tier 가 작을수록 좋음)로 정렬돼 있다.
- AI 추천은 tier 가 작은 후보를 우선한다. 같은 tier 안에서만 순서를 바꿀 수 있다.
- 후보 목록에 없는 id 는 절대 쓰지 않는다.

아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.
{"decision": "send" | "skip", "reason": "승인하는 사람이 읽을 한두 문장", "picks": ["정책 id", ...]}
"""


def call_llm(candidates, client=None, count=TARGET_ITEMS, scrap_titles=()):
    if client is None:
        from openai import OpenAI

        client = OpenAI()
    response = client.responses.create(
        model=MODEL, instructions=SYSTEM_PROMPT, temperature=0,
        input=json.dumps({"count": count, "scrap_titles": list(scrap_titles), "candidates": candidates},
                         ensure_ascii=False),
    )
    return matching.parse_json(response.output_text)


def mock_decide(candidates, count=TARGET_ITEMS):
    scraps = [c["id"] for c in candidates if c["origin"] == "스크랩"]
    ais = [c["id"] for c in candidates if c["origin"] != "스크랩"]
    picks = (scraps + ais)[:count]
    return {"decision": "send", "reason": "MOCK: 저장한 정책을 먼저 넣고 남은 자리를 추천으로 채웠습니다.", "picks": picks}


def _balanced_fill(picks, candidates, count=TARGET_ITEMS):
    """레이아웃 개수만큼 꽉 채운다 (후보가 그보다 적을 때만 있는 만큼).
    저장한 정책(스크랩)을 먼저 넣고, 남는 칸은 AI 추천을 tier 순서대로. 같은 tier 에서는 LLM 이 고른 것을 먼저."""
    origin = {c["id"]: c["origin"] for c in candidates}
    tier = {c["id"]: c.get("tier", 0) for c in candidates}
    order = [c["id"] for c in candidates]
    rank = {i: n for n, i in enumerate(order)}
    picked = [p for p in dict.fromkeys(picks) if p in origin]
    target = min(count, len(order))

    scraps = [p for p in picked if origin[p] == "스크랩"]
    scraps += [i for i in order if origin[i] == "스크랩" and i not in scraps]
    scraps = scraps[:target]
    ais = sorted((i for i in order if origin[i] != "스크랩"),
                 key=lambda i: (tier[i], 0 if i in picked else 1, rank[i]))
    return scraps + ais[:target - len(scraps)], rank


def decide(candidates, client=None, mock=None, count=TARGET_ITEMS, scrap_titles=()):
    """소식지는 건너뛰지 않는다. 보낼 정책이 하나도 없을 때만 skip."""
    mock = USE_MOCK_LLM if mock is None else mock
    if not candidates:
        return "skip", "보낼 수 있는 정책이 없습니다 (정책 저장소 확인 필요).", [], []

    notes = []
    if len(candidates) < count:
        notes.append(f"선택한 레이아웃은 {count}개지만 후보가 {len(candidates)}건이라 {len(candidates)}개로 만듭니다.")
    try:
        llm = mock_decide(candidates, count) if mock else call_llm(candidates, client, count, scrap_titles)
    except Exception as error:
        llm = mock_decide(candidates, count)
        notes.append(f"LLM 판단 실패로 기본 규칙 사용 ({error.__class__.__name__})")
    if llm.get("decision") == "skip":
        notes.append("LLM 이 보내지 않기를 제안했지만 소식지는 항상 보내므로 무시했습니다.")

    unknown = [p for p in llm.get("picks", []) if p not in {c["id"] for c in candidates}]
    if unknown:
        notes.append(f"후보에 없는 정책 {len(unknown)}건은 뺐습니다.")
    picks, _ = _balanced_fill(llm.get("picks", []), candidates, count)
    return "send", llm.get("reason") or "", picks, notes


# ---------------------------------------------------------------
# 4. 소식지 만들기 (정책 데이터에서만)
# ---------------------------------------------------------------

BULLETS = "○●◎◦•·ㆍ-–※▶▷■□◆◇*>"
HEADING_ONLY = re.compile(r"^(지원\s*대상|지원\s*내용|사업\s*개요|사업\s*목적|신청\s*자격|대상|내용|개요|목적)\s*[:：]?$")


def _teaser(policy, limit=48):
    """카드 한 줄 설명. 요약 개요가 있으면 그것, 없으면 상세내용에서 머리말이 아닌 첫 문장."""
    summary = policy.get("summary")
    if isinstance(summary, dict) and summary.get("개요"):
        text = summary["개요"]
    else:
        text = ""
        for line in str((policy.get("details") or {}).get("상세내용") or "").splitlines():
            line = line.strip().lstrip(BULLETS).strip()
            if len(line) < 6 or HEADING_ONLY.match(line):
                continue
            label, sep, rest = line.partition(":")
            if sep and len(label) <= 8 and len(rest.strip()) >= 6:
                line = rest.strip()  # '지원대상 : 무주택 청년' → '무주택 청년'
            text = line
            break
        text = text or policy.get("title", "")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _period(policy):
    if policy.get("apply_type") == "상시":
        return "상시"
    if policy.get("apply_start") or policy.get("apply_end"):
        return f'{policy.get("apply_start") or ""} ~ {policy.get("apply_end") or ""}'
    for line in ((policy.get("details") or {}).get("신청방법") or "").splitlines():
        if "신청기간" in line:
            return line.split(":", 1)[-1].split("*")[0].strip()
    return "공고 확인"


def _status(policy, result, base):
    days = d_day(policy, base)
    if days is not None and 0 <= days <= REMIND_DAYS:
        return "마감임박"
    if policy.get("apply_type") is None and "매월" in _period(policy):
        return "매월 접수"
    return STATUS_LABELS.get(result["apply_status"], result["apply_status"])


def compose_letter(user, items, settings, base, issue_no):
    week = (base.day - 1) // 7 + 1
    return {
        "user_name": user.get("name") or "회원",
        "interest": (interests(user) or ["청년정책"])[0],
        "period_label": PERIOD_LABELS.get((settings or {}).get("cycle"), "이번 주"),
        "issue": f"{base.year}. {base.month}. {week}주 · Vol. {issue_no}",
        "layout": len(items),   # 실제로 그릴 레이아웃 (3/4/5). items[0] 이 맨 위 큰 칸
        "items": items,
    }


# ---------------------------------------------------------------
# 에이전트 실행
# ---------------------------------------------------------------

def envelope(status, data, message, sources=None):
    return {"agent": "mail", "status": status, "data": data, "message": message,
            "searched_sources": list(sources or [])}


def run_mail_agent(user, scraps, policies, settings=None, sent_log=None, base_date=None,
                   client=None, mock=None, render=True, out_dir=OUT_DIR):
    """오케스트레이터가 사용자별로 부르는 입구 함수. 발송하지 않고 '승인 대기 초안'까지만 만든다."""
    empty = {"decision": "skip", "reason": "", "draft": None, "approved": False, "sent_at": None}
    try:
        base = matching.get_base_date(base_date)
        settings = settings or {}
        if settings.get("enabled") is False:
            return envelope("success", {**empty, "reason": "소식지 수신을 거부한 사용자입니다."}, "보내지 않음")
        if not user.get("email"):
            return envelope("failed", {**empty, "reason": "이메일 주소가 없습니다."}, "보내지 않음")
        if not scraps:
            reason = "내 정책함에 저장한 정책이 없습니다."
            return envelope("success", {**empty, "reason": reason}, f"보내지 않음: {reason}")
        missing = missing_conditions(user)
        if missing:
            reason = f"나의 조건 설정이 완료되지 않았습니다: {', '.join(missing)}"
            return envelope("success", {**empty, "reason": reason, "missing_conditions": missing},
                            f"보내지 않음: {reason}")

        count = _layout_count(settings)
        log = sent_log if sent_log is not None else load_sent_log()
        already = sent_ids(log, user.get("user_id"))
        scrap_pool, ai_ranked = collect_candidates(user, scraps, policies, already, base)
        checked = recheck(user, scrap_pool, base, client=client, mock=mock)
        by_id = {p["policy_id"]: p for p in policies}
        scrap_set = set(checked)
        need = max(0, count - len(scrap_set))

        # AI 추천: 좋은 후보(관심 분야 + 충족·확인필요)가 칸 수만큼 모일 때까지 정밀 판정을 이어서 한다
        ai_checked, position, batches = {}, 0, 0
        while need and position < len(ai_ranked) and batches < AI_MAX_BATCHES:
            batch = ai_ranked[position:position + AI_RECHECK_LIMIT]
            position += len(batch)
            batches += 1
            ai_checked.update(recheck(user, batch, base, client=client, mock=mock))
            good = sum(1 for pid, r in ai_checked.items()
                       if ai_tier(user, by_id[pid], r) == 0 and situation_match(situation_words(user), by_id[pid]))
            if good >= need:
                break
        # 그래도 칸이 모자라면 정밀 판정 전 후보로 채운다 (일치율 없이 표시)
        usable = [pid for pid, r in ai_checked.items() if ai_tier(user, by_id[pid], r) < 12]
        unchecked = []
        if len(usable) < need:
            for policy in ai_ranked[position:]:
                if len(usable) + len(unchecked) >= need:
                    break
                unchecked.append(policy["policy_id"])

        scrap_words = {w for p in scrap_pool for w in _key_words(p)}
        my_words = situation_words(user)
        candidates = []
        for pid in list(checked) + list(ai_checked) + unchecked:
            policy = by_id[pid]
            r = checked.get(pid) or ai_checked.get(pid)
            is_scrap = pid in scrap_set
            candidates.append({"id": pid, "title": policy.get("title"), "origin": "스크랩" if is_scrap else "AI 추천",
                               "tier": -1 if is_scrap else ai_tier(user, policy, r),
                               "judgement": r["judgement"] if r else "정밀 판정 전",
                               "score": r["score"] if r else None, "passed": r["passed"] if r else 0,
                               "similar": similarity(scrap_words, policy),
                               "situation": situation_match(my_words, policy),
                               "summary": _teaser(policy, 90),
                               "d_day": d_day(policy, base), "category": (policy.get("category") or ["참여·기타"])[0]})
        # 스크랩 먼저 → AI 추천은 순위(tier) → 내 상황 단어(신혼·전세 등) → 내 조건을 실제로 요구한 개수
        #   → 스크랩과 비슷한 정도 → 마감 순
        judged_rank = {matching.J_OK: 0, matching.J_CHECK: 1}
        candidates.sort(key=lambda c: (c["tier"], -(c["score"] or 0) if c["tier"] < 0 else -c["situation"],
                                       judged_rank.get(c["judgement"], 2), -c["passed"], -c["similar"],
                                       c["d_day"] if c["d_day"] is not None and c["d_day"] >= 0 else 999))
        results = {**ai_checked, **checked}

        decision, reason, picks, notes = decide(candidates, client=client, mock=mock, count=count,
                                                scrap_titles=[p.get("title") for p in scrap_pool])
        trace = {"requested_layout": count, "layout_type": settings.get("type"),
                 "scrap_candidates": [p["policy_id"] for p in scrap_pool],
                 "ai_rechecked": list(ai_checked), "ai_unchecked_fill": unchecked, "recheck_batches": batches,
                 "candidates": candidates,
                 "scrap_keywords": sorted({w for p in scrap_pool for w in _key_words(p)})[:30],
                 "situation_words": my_words,
                 "notes": notes}
        if decision == "skip":
            return envelope("success", {**empty, "reason": reason, "trace": trace}, f"보내지 않음: {reason}")

        items = []
        for pid in picks:
            policy = by_id[pid]
            r = results.get(pid) or {"apply_status": matching.review_apply(policy, base)[0],
                                     "score": None, "score_note": "조건 확인 전"}
            items.append({"policy_id": pid, "category": (policy.get("category") or ["참여·기타"])[0],
                          "status": _status(policy, r, base), "d_day": d_day(policy, base), "title": policy["title"],
                          "teaser": _teaser(policy), "period": _period(policy),
                          "origin": "스크랩" if pid in scrap_set else "AI 추천",
                          "score": r["score"], "score_note": r["score_note"]})
        # 보여 주는 순서 = 조건 일치율 높은 순 (맨 위 큰 칸 → 왼쪽 → 오른쪽 → 다음 줄)
        # 일치율이 같으면 마감이 가까운 정책을 앞에 둔다.
        items.sort(key=lambda i: (-(i["score"] if i["score"] is not None else -1),
                                  i["d_day"] if isinstance(i.get("d_day"), int) and i["d_day"] >= 0 else 999))
        picks = [i["policy_id"] for i in items]
        if items:
            items[0]["conditions"] = condition_chips(user, base)
        letter = compose_letter(user, items, settings, base, len({row.get("issue") for row in log.get(user.get("user_id"), [])}) + 1)

        image = None
        if render:
            Path(out_dir).mkdir(parents=True, exist_ok=True)
            image = str(Path(out_dir) / f"letter_{user.get('user_id')}_{base.isoformat()}.png")
            newsletter.render_png(letter, image)
        draft = {"to": user["email"], "subject": f"[케첩레터] {letter['user_name']}님만을 위한 맞춤 정책이 도착했어요",
                 "letter": letter, "layout": letter["layout"], "image": image, "link": newsletter.site_url(),
                 "policy_ids": picks, "user_id": user.get("user_id")}
        message = f"초안 완성: {len(items)}개 레이아웃 (선택 {count}개) · 스크랩 {sum(i['origin'] == '스크랩' for i in items)}, " \
                  f"AI 추천 {sum(i['origin'] != '스크랩' for i in items)} · 사람 승인 대기"
        return envelope("success", {"decision": "send", "reason": reason, "draft": draft, "approved": False,
                                    "sent_at": None, "trace": trace}, message)
    except Exception as error:
        return envelope("failed", {**empty, "reason": f"{error.__class__.__name__}: {error}"}, "메일 에이전트 오류")


def approve_and_send(response, approved, approver, sent_log=None, log_path=SENT_LOG, sender=None, password=None):
    """사람 승인 후에만 발송. approved 가 True 가 아니면 아무것도 보내지 않는다."""
    data = dict(response.get("data") or {})
    if data.get("decision") != "send" or not data.get("draft"):
        return envelope("failed", data, "보낼 초안이 없습니다.")
    if approved is not True:
        return envelope("success", {**data, "approved": False}, "승인되지 않아 보내지 않았습니다.")
    draft = data["draft"]
    sender = sender or os.getenv("MAIL_ADDRESS")
    password = password or os.getenv("MAIL_APP_PASSWORD")
    if not (sender and password):
        return envelope("failed", {**data, "approved": True}, ".env 의 MAIL_ADDRESS, MAIL_APP_PASSWORD 를 확인하세요.")
    message = newsletter.build_message(draft["letter"], draft["image"], sender, draft["to"], draft["subject"])
    newsletter.send_message(message, sender, password, draft["to"])

    sent_at = datetime.now(KST).isoformat(timespec="seconds")
    log = sent_log if sent_log is not None else load_sent_log(log_path)
    rows = log.setdefault(draft["user_id"], [])
    issue = draft["letter"]["issue"]
    rows += [{"policy_id": pid, "sent_at": sent_at, "issue": issue, "approver": approver} for pid in draft["policy_ids"]]
    save_sent_log(log, log_path)
    return envelope("success", {**data, "approved": True, "sent_at": sent_at, "approver": approver},
                    f"발송 완료: {draft['to']}")


# ---------------------------------------------------------------
# 시험 데이터 (이하영)
# ---------------------------------------------------------------

def demo_data(base, layout="layout_3"):
    """실제 은평구청 공고 1건(모집 중으로 바꾼 테스트본) + 화면 확인용 테스트 정책."""
    fixture = BASE_DIR / "tests" / "fixtures" / "collector_v3_hayoung_jagyeokjeung.json"
    real = json.loads(fixture.read_text(encoding="utf-8"))["data"]["policies"][0]
    real = {**real, "policy_id": "TEST-" + real["policy_id"], "apply_type": None, "apply_start": None, "apply_end": None}

    def p(pid, title, category, region, start, end, overview, **extra):
        data = {"policy_id": pid, "title": title, "source": "온통청년", "source_url": "https://www.youthcenter.go.kr",
                "category": [category], "keywords": [], "region": [region], "age_min": 19, "age_max": 34,
                "marital": "무관", "employment": ["무관"], "education": ["무관"], "major": ["무관"],
                "special_target": ["무관"], "income": {"text": "제한없음", "type": "무관", "value": None},
                "apply_type": "기간", "apply_start": start, "apply_end": end,
                "details": {"상세내용": overview, "신청방법": "온라인 신청", "제출서류": "", "유의사항": "", "문의처": ""},
                "raw_text": overview, "missing_fields": [], "summary": None, "collected_at": base.isoformat()}
        data.update(extra)
        return data

    soon = (base + timedelta(days=5)).isoformat()
    later = (base + timedelta(days=45)).isoformat()
    start = base.replace(day=1).isoformat()
    policies = [
        real,
        p("TEST-H01", "(테스트) 청년 월세 한시 특별지원", "주거", "서울특별시", start, later,
          "무주택 청년에게 월 최대 20만 원의 월세를 지원해요."),
        p("TEST-E01", "(테스트) 데이터 분석 실무 교육 과정", "교육·직업·훈련", "전국", start, soon,
          "취업 준비 청년을 위한 데이터 분석 무료 교육이에요.", employment=["미취업자"]),
        p("TEST-C01", "(테스트) 청년 문화예술패스", "금융·복지·문화", "서울특별시", start, later,
          "공연·전시 관람에 쓸 수 있는 문화 포인트를 지급해요."),
        p("TEST-J01", "(테스트) 청년 면접 정장 무료 대여", "일자리", "서울특별시 은평구", start, later,
          "면접을 앞둔 청년에게 정장을 무료로 빌려드려요.", employment=["미취업자"]),
        p("TEST-B01", "(테스트) 부산 청년 일자리 도약", "일자리", "부산광역시", start, later,
          "부산 거주 청년의 취업을 지원해요."),
    ]
    user = {**matching.HAYOUNG, "name": "이하영", "email": os.getenv("TEST_RECEIVER", "hayoung@example.com"),
            "categories": ["일자리"],
            "raw_conditions": {"region": "서울", "birthdate": "1998-02-10", "marital": "미혼",
                               "income_min": 0, "income_max": 0, "education": ["대학 졸업"],
                               "employment": ["미취업자"], "special": ["여성"], "interests": ["일자리"]}}
    scraps = ["TEST-EP-4645", "TEST-E01"]
    settings = {"enabled": True, "cycle": "weekly", "type": layout, "time": "오전 8시"}
    return user, scraps, policies, settings


def _arg_layout(argv):
    """--layout 3/4/5 (또는 layout_4) 를 마이페이지 값 형식으로 바꾼다. 없으면 layout_3."""
    if "--layout" in argv and argv.index("--layout") + 1 < len(argv):
        value = argv[argv.index("--layout") + 1]
        value = value if value.startswith("layout_") else f"layout_{value}"
        if value in LAYOUT_COUNTS:
            return value
    return "layout_3"


if __name__ == "__main__":
    base = matching.get_base_date()
    layout = _arg_layout(sys.argv)
    print(f"LLM: {'MOCK' if USE_MOCK_LLM else MODEL} / 기준일: {base} / 레이아웃: {layout}")
    user, scraps, policies, settings = demo_data(base, layout)
    if "--send" in sys.argv:
        receivers = [a for a in sys.argv[sys.argv.index("--send") + 1:] if "@" in a]
        if receivers:
            user["email"] = receivers[0]

    result = run_mail_agent(user, scraps, policies, settings, sent_log={})
    shown = {**result, "data": {k: v for k, v in result["data"].items() if k != "trace"}}
    print(json.dumps(shown, ensure_ascii=False, indent=2))
    print("\n[판단 과정]")
    print(json.dumps(result["data"].get("trace"), ensure_ascii=False, indent=2))

    draft = result["data"].get("draft")
    if draft and draft.get("image"):
        preview = Path(draft["image"]).with_suffix(".html")
        preview.write_text(newsletter.preview_html(draft["letter"], draft["image"]), encoding="utf-8")
        print(f"\n소식지 이미지: {draft['image']}\n메일 미리보기: {preview}")

    if "--send" in sys.argv and draft:
        answer = input(f"\n{draft['to']} 로 보낼까요? 승인하려면 '승인' 입력: ").strip()
        sent = approve_and_send(result, approved=(answer == "승인"), approver="김예원")
        print(sent["message"])
