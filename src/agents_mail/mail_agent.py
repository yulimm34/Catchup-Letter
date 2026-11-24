"""메일 발송 에이전트 (담당: 김예원)

로그인한 사용자에게 맞춤 소식지(이미지 한 장)를 만들어, 사람이 승인한 뒤에만 보낸다.
소식지 = 사용자가 내 정책함에 저장(스크랩)한 정책이 먼저, 모자라면 AI 맞춤 추천으로 채움.
정책 개수는 마이페이지 소식지 유형(layout_3 / layout_4 / layout_5)을 따른다.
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
  2. 재확인 (매칭 에이전트)    후보를 정밀 판정으로 다시 확인. 모집 종료 탈락,
                                미충족은 AI 추천만 탈락 (저장한 정책은 일치율을 보여 주고 남김)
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
AI_RECHECK_LIMIT = 6        # 정밀 판정(LLM)으로 다시 확인할 추천 후보 수
REMIND_DAYS = 7             # 이미 보낸 스크랩 정책도 이 날짜 안에 마감되면 다시 알림
LOW_SCORE = 60              # LLM 의 '보내지 않기' 판단을 받아들이는 기준 (후보 평균 일치율이 이보다 낮을 때만)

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
        chips.append(str(raw["region"]))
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


def collect_candidates(user, scraps, policies, already_sent, base):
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
    liked = set(interests(user))
    excluded = set(scraps) | already_sent
    ranked = []
    for r in fast["data"]["results"]:
        if r["policy_id"] in excluded or r["apply_status"] == matching.CLOSED:
            continue
        days = d_day(by_id[r["policy_id"]], base)
        in_interest = bool(liked & set(by_id[r["policy_id"]].get("category") or []))
        ranked.append((0 if in_interest else 1,
                       0 if r["judgement"] == matching.J_OK else 1,
                       days if days is not None and days >= 0 else 999,
                       len(r["missing_info"]), r["policy_id"]))
    ai_pool = [by_id[pid] for *_, pid in sorted(ranked)[:AI_RECHECK_LIMIT]]
    return scrap_pool, ai_pool


# ---------------------------------------------------------------
# 2. 재확인 (매칭 에이전트 정밀 판정) + 조건 일치율
# ---------------------------------------------------------------

def match_score(result):
    """조건 일치율 = 통과한 조건 수 / 확인한 조건 수 (입력하지 않은 조건은 빼고 계산).
    LLM 이 지어낸 숫자가 아니라 매칭 결과에서 바로 계산하므로 근거를 설명할 수 있다."""
    trace = result.get("trace") or {}
    checked = [f for f in trace.get("fields", []) if f["result"] != matching.SKIP]
    checked += trace.get("extras", [])
    if not checked:
        return None, "확인한 조건 없음"
    passed = sum(1 for f in checked if f["result"] == matching.PASS)
    return round(passed / len(checked) * 100), f"확인한 조건 {len(checked)}개 중 {passed}개 일치"


def recheck(user, pool, base, client=None, mock=None, keep=()):
    """keep: 미충족이어도 남길 정책 id (사용자가 직접 저장한 정책)"""
    if not pool:
        return {}
    response = matching.match(match_conditions(user), pool, mode="precise", base_date=base, client=client, mock=mock)
    keep = set(keep)
    checked = {}
    for r in response["data"]["results"]:
        if r["apply_status"] == matching.CLOSED:
            continue
        if r["judgement"] == matching.J_NO and r["policy_id"] not in keep:
            continue
        score, note = match_score(r)
        checked[r["policy_id"]] = {**r, "score": score, "score_note": note}
    return checked


# ---------------------------------------------------------------
# 3. 판단 (LLM) + 코드 검사
# ---------------------------------------------------------------

SYSTEM_PROMPT = """너는 청년정책 소식지 편집 에이전트다. 후보 정책 중 이번 소식지에 넣을 정책을 고른다.

규칙
- 입력의 count 개수만큼 고른다. 후보가 count 보다 적으면 있는 만큼 고른다.
- 사용자가 저장한 스크랩(origin=스크랩) 정책을 먼저 모두 넣고, 자리가 남을 때만 AI 추천(origin=AI 추천)으로 채운다.
- 마감이 가까운 정책(d_day 가 작은 것)을 앞에 둔다. 조건 일치율(score)이 높은 정책을 우선한다.
- 소식지에 보여 주는 순서는 코드가 조건 일치율 높은 순으로 다시 정렬한다. 너는 어떤 정책을 넣을지에 집중한다.
- 후보 대부분이 일치율이 낮아 사용자에게 도움이 안 된다고 판단되면 decision 을 "skip" 으로 하고 이유를 쓴다.
- 후보 목록에 없는 id 는 절대 쓰지 않는다.

아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.
{"decision": "send" | "skip", "reason": "승인하는 사람이 읽을 한두 문장", "picks": ["정책 id", ...]}
"""


def call_llm(candidates, client=None, count=TARGET_ITEMS):
    if client is None:
        from openai import OpenAI

        client = OpenAI()
    response = client.responses.create(
        model=MODEL, instructions=SYSTEM_PROMPT, temperature=0,
        input=json.dumps({"count": count, "candidates": candidates}, ensure_ascii=False),
    )
    return matching.parse_json(response.output_text)


def mock_decide(candidates, count=TARGET_ITEMS):
    scraps = [c["id"] for c in candidates if c["origin"] == "스크랩"]
    ais = [c["id"] for c in candidates if c["origin"] != "스크랩"]
    picks = (scraps + ais)[:count]
    return {"decision": "send", "reason": "MOCK: 저장한 정책을 먼저 넣고 남은 자리를 추천으로 채웠습니다.", "picks": picks}


def _balanced_fill(picks, candidates, count=TARGET_ITEMS):
    """LLM 이 고른 결과를 레이아웃 개수(후보가 모자라면 있는 만큼)에 맞춘다.
    저장한 정책(스크랩)을 먼저 모두 넣고, 남는 자리만 AI 추천으로 채운다. 순서는 LLM 이 정한 순서를 따른다."""
    origin = {c["id"]: c["origin"] for c in candidates}
    order = [c["id"] for c in candidates]  # 이미 마감 임박·일치율 순으로 정렬됨
    picks = [p for p in dict.fromkeys(picks) if p in origin]
    target = min(count, len(order))

    def ranked(is_scrap):
        mine = [p for p in picks if (origin[p] == "스크랩") == is_scrap]
        return mine + [i for i in order if (origin[i] == "스크랩") == is_scrap and i not in mine]

    scraps = ranked(True)[:target]
    ais = ranked(False)[:target - len(scraps)]
    chosen = set(scraps + ais)
    final = [p for p in picks if p in chosen]
    final += [i for i in order if i in chosen and i not in final]
    rank = {i: n for n, i in enumerate(order)}
    return final, rank


def decide(candidates, client=None, mock=None, count=TARGET_ITEMS):
    mock = USE_MOCK_LLM if mock is None else mock
    if len(candidates) < MIN_ITEMS:
        return "skip", f"보낼 수 있는 정책이 {len(candidates)}건으로 최소 {MIN_ITEMS}건보다 적습니다.", [], []

    notes = []
    if len(candidates) < count:
        notes.append(f"선택한 레이아웃은 {count}개지만 후보가 {len(candidates)}건이라 {len(candidates)}개 레이아웃으로 만듭니다.")
    try:
        llm = mock_decide(candidates, count) if mock else call_llm(candidates, client, count)
    except Exception as error:
        llm = mock_decide(candidates, count)
        notes.append(f"LLM 판단 실패로 기본 규칙 사용 ({error.__class__.__name__})")

    scores = [c["score"] for c in candidates if c["score"] is not None]
    average = sum(scores) / len(scores) if scores else 0
    if llm.get("decision") == "skip":
        if average < LOW_SCORE:
            return "skip", llm.get("reason") or "후보 정책의 조건 일치율이 낮습니다.", [], notes
        notes.append(f"LLM 이 보내지 않기를 제안했지만 후보 평균 일치율({average:.0f}%)이 낮지 않아 보냅니다.")

    unknown = [p for p in llm.get("picks", []) if p not in {c["id"] for c in candidates}]
    if unknown:
        notes.append(f"후보에 없는 정책 {len(unknown)}건은 뺐습니다.")
    picks, _ = _balanced_fill(llm.get("picks", []), candidates, count)
    return "send", llm.get("reason") or "", picks, notes


# ---------------------------------------------------------------
# 4. 소식지 만들기 (정책 데이터에서만)
# ---------------------------------------------------------------

def _teaser(policy, limit=48):
    summary = policy.get("summary")
    if isinstance(summary, dict) and summary.get("개요"):
        text = summary["개요"]
    else:
        text = next((l.strip() for l in ((policy.get("details") or {}).get("상세내용") or "").splitlines() if l.strip()),
                    policy.get("title", ""))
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
        scrap_pool, ai_pool = collect_candidates(user, scraps, policies, already, base)
        checked = recheck(user, scrap_pool + ai_pool, base, client=client, mock=mock,
                          keep=[p["policy_id"] for p in scrap_pool])

        by_id = {p["policy_id"]: p for p in policies}
        scrap_set = {p["policy_id"] for p in scrap_pool}
        candidates = []
        for pid, r in checked.items():
            days = d_day(by_id[pid], base)
            candidates.append({"id": pid, "title": r["title"], "origin": "스크랩" if pid in scrap_set else "AI 추천",
                               "judgement": r["judgement"], "score": r["score"],
                               "d_day": days, "category": (by_id[pid].get("category") or ["참여·기타"])[0]})
        candidates.sort(key=lambda c: (c["d_day"] if c["d_day"] is not None and c["d_day"] >= 0 else 999,
                                       -(c["score"] or 0)))

        decision, reason, picks, notes = decide(candidates, client=client, mock=mock, count=count)
        trace = {"requested_layout": count, "layout_type": settings.get("type"),
                 "scrap_candidates": [p["policy_id"] for p in scrap_pool],
                 "ai_candidates": [p["policy_id"] for p in ai_pool],
                 "rechecked": candidates, "excluded_after_recheck":
                     [p["policy_id"] for p in scrap_pool + ai_pool if p["policy_id"] not in checked],
                 "notes": notes}
        if decision == "skip":
            return envelope("success", {**empty, "reason": reason, "trace": trace}, f"보내지 않음: {reason}")

        items = []
        for pid in picks:
            policy, r = by_id[pid], checked[pid]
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
