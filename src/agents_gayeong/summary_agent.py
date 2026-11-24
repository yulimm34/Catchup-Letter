"""요약 에이전트 (담당: 이가영)

입구 두 개
  ① summarize_one_liners()      — 매일 00:00, 수집+정제(refresh) 직후 오케스트레이터가 호출
                                  전체 정책의 '한 줄 요약'(무엇을, 얼마나 지원하는지)을 만들어 저장
  ② summarize_detail(policy_id) — 사용자가 'AI 요약'을 누를 때 화면이 호출
                                  그날 처음이면 '대상·내용'을 만들어 저장, 이미 있으면 바로 돌려줌
  + card_view(policy)           — 화면이 카드 한 장을 그릴 때 쓰는 값 (배지·분야·제목·한 줄 요약·신청기간)

LLM 은 쓰고, 코드는 검사한다
  - LLM: 한 줄 요약, 대상, 내용 (각각 원문 근거 문장 인용)
  - 코드: 근거 문장이 원문에 있는지 · 숫자가 원문에 있는지 · 길이
          틀리면 그 부분만 1회 다시 작성 → 그래도 틀리면 지어내지 않음
  - 코드: 지원자격 5가지(연령·혼인여부·거주지역·소득·취업상태)는 LLM 없이 저장된 값으로 표시

저장 (정책의 summary 칸)
  {"한줄요약": "...", "지원내용": {"대상": "...", "내용": "..."},
   "지원자격": {"연령", "혼인여부", "거주지역", "소득", "취업상태"},
   "근거": {"한줄요약", "대상", "내용"}, "panel_status": "ready|partial|failed", ...}

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.summary_agent one-liners --limit 10   # 한 줄 요약 (앞 10건만 시험)
  python -X utf8 -m src.agents_gayeong.summary_agent one-liners              # 한 줄 요약 (전체)
  python -X utf8 -m src.agents_gayeong.summary_agent detail EP-4645          # 롤다운 요약 1건
"""

import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from dotenv import load_dotenv

from src.agents_gayeong import policy_store, schema

load_dotenv()

# ── 설정값 (숫자만 바꾸면 안내 문구까지 함께 바뀜) ─────────────────────────────
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
CONCURRENCY = 5                 # 한 줄 요약: 정책 하나씩, 동시에 몇 개
ONE_LINER_INPUT_CHARS = 2000    # 한 줄 요약에 보내는 원문 길이 (비용 조절)
DETAIL_INPUT_CHARS = 6000       # 롤다운 요약에 보내는 원문 길이
ONE_LINER_MAX_CHARS = 50        # 카드 한 줄 요약 길이
TARGET_MAX_CHARS = 80           # 롤다운 · 대상
CONTENT_MAX_CHARS = 100          # 롤다운 · 내용
REGION_SHOW_MAX = 3             # 거주지역: 이보다 많으면 'OO, OO 외 N곳'

UNKNOWN = "원문 확인 필요"
CHECK_NOTICE = "공고 확인 필요"
NO_LIMIT = "제한 없음"
FAILED_TEXT = "요약을 불러오지 못했어요"
READY, PARTIAL, FAILED = "ready", "partial", "failed"
DETAIL_ITEMS = ["대상", "내용"]
QUALIFICATION_ITEMS = ["연령", "혼인여부", "거주지역", "소득", "취업상태"]

ONE_LINER_PROMPT = f"""너는 청년정책 카드에 들어갈 '한 줄 요약'을 쓰는 에이전트다.
주어진 정책 정보만 보고, 이 정책이 '무엇을, 얼마나 지원하는지'를 한 줄로 쓴다.

규칙
- {ONE_LINER_MAX_CHARS}자 이내, 명사형으로 끝낸다. (예: "연 1회 8만원 한도 내 자격증 응시료 지원")
- 금액·횟수·기간 숫자는 원문 그대로 쓴다.
- 숫자를 더하거나 빼서 새 숫자를 만들지 않는다. (예: '278명, 120명' → '398명' ✕) 합계가 필요하면 숫자 없이 쓴다.
- 신청 기간·날짜보다 '무엇을 지원하는지'를 쓴다.
- 원문에 지원 금액이 없으면 무엇을 지원하는지만 쓴다.
- 정책 이름만 봐도 무슨 정책인지 알 수 있게 쓴다. 목록 기호(-, ▪, ○)나 '지원대상:' 같은 항목 이름은 쓰지 않는다.
- 형식: "[무엇을] [얼마나·몇 번] 지원/제공/운영" 으로 끝낸다.
- 근거: 이 요약의 바탕이 된 원문 내용을 짧게 쓴다. 조사·꾸밈말은 빼도 되지만, 핵심 단어(명사·숫자)는 원문 글자 그대로 쓴다.

아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.
{{"한줄요약": "", "근거": ""}}
"""

DETAIL_PROMPT = f"""너는 청년정책 'AI 요약' 화면의 지원내용을 쓰는 에이전트다. 주어진 원문만 보고 쓴다.

- 대상: 누가 지원받을 수 있는지 한 줄 ({TARGET_MAX_CHARS}자 이내, 예: "은평구 거주 19~39세 미취업 청년")
- 내용: 무엇을 얼마나 지원하는지 한 줄 ({CONTENT_MAX_CHARS}자 이내, 예: "자격증 응시료 연 1회 최대 10만원")

규칙
- 원문에 있는 내용만 쓴다. 금액·나이·횟수는 원문 숫자 그대로.
- 나이는 원문 표현 그대로 쓴다. (예: "만 19~39세", "1987년생~2007년생", "부부 모두 만 49세 이하")
- 목록 기호(-, ▪, ○)나 '지원대상:' 같은 항목 이름 없이, 한 문장으로 핵심만 쓴다.
- 원문에 없으면 "{UNKNOWN}", 근거는 빈 문자열.
- 형식을 모든 정책에서 똑같이 맞춘다.
  대상: "[거주지역] [나이] [자격 조건] [대상]"  (예: "서울 거주 만 19~39세 미취업 청년")
  내용: "[지원 항목] [금액·횟수·기간]"          (예: "자격증 응시료 연 1회 최대 10만원")
- 근거: 각 항목의 바탕이 된 원문 내용을 짧게 쓴다. 조사·꾸밈말은 빼도 되지만, 핵심 단어(명사·숫자)는 원문 글자 그대로 쓴다.

아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.
{{"대상": {{"요약": "", "근거": ""}}, "내용": {{"요약": "", "근거": ""}}}}
"""

REWRITE_NOTE = """[검사에서 나온 문제]
{problems}
위 문제만 고쳐서 처음과 같은 JSON 형식으로 다시 출력한다. 원문에서 찾을 수 없으면 "원문 확인 필요"."""


# ---------------------------------------------------------------
# 공통 도구
# ---------------------------------------------------------------

def now():
    return datetime.now(schema.KST).isoformat(timespec="seconds")


def parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    return json.loads(text)


def ask(client, instructions, content):
    response = client.responses.create(model=MODEL, instructions=instructions, input=content, temperature=0)
    return parse_json(response.output_text)


def get_client(client):
    if client is not None:
        return client
    from openai import OpenAI
    return OpenAI()


def source_of(policy):
    return (policy.get("raw_text") or "") + " " + " ".join((policy.get("details") or {}).values())


def one_liner_input(policy):
    """한 줄 요약용: 제목 + 지원내용·지원대상 부분 + 원문 앞부분 (비용을 줄이려고 필요한 부분만)."""
    details = policy.get("details") or {}
    parts = [f"정책명: {policy.get('title')}",
             f"[지원내용] {details.get('상세내용') or ''}",
             f"[지원대상·유의사항] {details.get('유의사항') or ''}",
             "[원문 앞부분]\n" + (policy.get("raw_text") or "")]
    return "\n".join(parts)[:ONE_LINER_INPUT_CHARS]


def detail_input(policy):
    lines = [f"정책명: {policy.get('title')}"]
    for key, text in (policy.get("details") or {}).items():
        if text:
            lines.append(f"[{key}] {text}")
    lines.append("[원문]\n" + (policy.get("raw_text") or ""))
    return "\n".join(lines)[:DETAIL_INPUT_CHARS]


# ---------------------------------------------------------------
# 코드 검사
# ---------------------------------------------------------------

NUMBER = re.compile(r"\d[\d,]*")


def squash(text):
    """근거 비교용: 글자·숫자만 남긴다 (띄어쓰기, 쉼표, 따옴표, 목록 기호 차이는 무시)."""
    return re.sub(r"[^0-9A-Za-z가-힣]", "", text or "")

# 근거 검사: 근거를 줄여 써도 되지만(조사·꾸밈말 생략), 핵심 단어(명사·숫자)는 원문에 있어야 한다.
GROUNDED_RATIO = 0.7            # 근거의 핵심 단어 중 이 비율 이상이 원문에 있으면 통과
_ENDINGS = re.compile(r"(으로서|에서는|에게는|으로는|이라는|에서|에게|까지|부터|으로|하는|하여|해서|하고|이며|이고|라는|"
                      r"은|는|이|가|을|를|의|에|로|와|과|도|만|및|등)$")

def content_words(text):
    """근거에서 핵심 단어만: 글자·숫자 덩어리에서 끝의 조사·어미를 떼고, 두 글자 이상(숫자는 그대로)만 남긴다."""
    words = []
    for word in re.findall(r"[0-9A-Za-z가-힣]+", text or ""):
        if not word.isdigit() and len(word) > 2:
            word = _ENDINGS.sub("", word)
        if word.isdigit() or len(word) >= 2:
            words.append(word)
    return words

def grounded(evidence, source):
    words = content_words(evidence)
    if not words:
        return False
    plain = squash(source)
    found = sum(1 for word in words if squash(word) in plain)
    return found / len(words) >= GROUNDED_RATIO

def check_text(name, text, evidence, policy, max_chars):
    """한 칸 검사: 비어 있음 · 길이 · 근거가 원문에 있는지 · 숫자가 원문에 있는지."""
    if not text or not text.strip():
        return [f"{name}: 비어 있음"]
    if text.strip() == UNKNOWN:
        return []
    source = source_of(policy)
    issues = []
    if len(text) > max_chars:
        issues.append(f"{name}: {max_chars}자를 넘음")
    if not (evidence or "").strip():
        issues.append(f"{name}: 근거 문장이 없음")
    elif not grounded(evidence, source):
        issues.append(f"{name}: 근거의 핵심 단어가 원문에 없음")
    allowed = {n.replace(",", "") for n in NUMBER.findall(source)}
    for number in NUMBER.findall(text):
        if number.replace(",", "") not in allowed:            # '20'이 '2007' 속에 있어도 통과시키지 않음
            issues.append(f"{name}: 원문에 없는 숫자 '{number}'")
    return issues


# ---------------------------------------------------------------
# 지원자격 5가지 (코드, LLM 없음)
# ---------------------------------------------------------------

def _missing(policy, *fields):
    return any(f in (policy.get("missing_fields") or []) for f in fields)


def fmt_age(policy):
    low, high = policy.get("age_min"), policy.get("age_max")
    if low and high:
        return f"만 {low}~{high}세"
    if low:
        return f"만 {low}세 이상"
    if high:
        return f"만 {high}세 이하"
    return CHECK_NOTICE if _missing(policy, "age_min", "age_max") else NO_LIMIT


def fmt_marital(policy):
    value = policy.get("marital")
    if value == "무관":
        return NO_LIMIT
    return value or CHECK_NOTICE


def fmt_region(policy):
    regions = policy.get("region") or []
    if not regions:
        return CHECK_NOTICE
    if regions == ["전국"]:
        return "전국"
    if len(regions) <= REGION_SHOW_MAX:
        return ", ".join(regions)
    return f"{regions[0]}, {regions[1]} 외 {len(regions) - 2}곳"


def fmt_income(policy):
    income = policy.get("income") or {}
    kind, value, text = income.get("type"), income.get("value"), (income.get("text") or "").strip()
    if kind == "무관":
        return NO_LIMIT
    if kind == "연소득" and value:
        return text or f"연소득 {value:,}만원 이하"
    if kind == "중위소득" and value:
        return f"기준 중위소득 {value}% 이하"
    if text and text != "제한없음":
        return text
    return CHECK_NOTICE if _missing(policy, "income") or kind == "기타" else NO_LIMIT


def fmt_employment(policy):
    values = policy.get("employment") or []
    if values == ["무관"]:
        return NO_LIMIT
    return " · ".join(values) if values else CHECK_NOTICE


def qualifications(policy):
    return {"연령": fmt_age(policy), "혼인여부": fmt_marital(policy), "거주지역": fmt_region(policy),
            "소득": fmt_income(policy), "취업상태": fmt_employment(policy)}


# ---------------------------------------------------------------
# 카드 한 장 (화면용)
# ---------------------------------------------------------------

def drop_numbers(text, issues):
    """검사에서 '원문에 없는 숫자'로 걸린 숫자가 들어간 단어만 지운다. (예: '코칭 10회 지원' → '코칭 지원')"""
    bad = re.findall(r"원문에 없는 숫자 '([^']+)'", " ".join(issues))
    for number in bad:
        text = re.sub(r"\s*\S*" + re.escape(number) + r"\S*", "", text)
    return " ".join(text.split())

def cut_natural(text, limit=ONE_LINER_MAX_CHARS):
    """'…' 없이 limit 글자 안에서 쉼표·가운뎃점·띄어쓰기 같은 자연스러운 곳에서 끊는다."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for mark in (",", "·", " "):
        i = cut.rfind(mark)
        if i >= limit // 2:
            return cut[:i].rstrip(" ,·.-")
    return cut.rstrip(" ,·.-")

def fallback_one_liner(policy):
    """한 줄 요약이 없을 때: 지원내용(없으면 원문)의 첫 부분을 잘라 보여 준다."""
    text = (policy.get("details") or {}).get("상세내용") or policy.get("raw_text") or ""
    text = " ".join(text.split()).lstrip("○◦•·-* ")
    return cut_natural(text)


def short_period(policy):
    """카드 신청기간: 언제까지인지만."""
    dot = lambda value: value.replace("-", ".")
    kind = policy.get("apply_type")
    if kind == "상시":
        return "상시"
    if policy.get("apply_end"):
        return f"~ {dot(policy['apply_end'])}"
    if policy.get("apply_start"):
        return f"{dot(policy['apply_start'])} ~"
    if kind == "예정":
        return "모집 예정"
    if kind == "운영중":
        return "운영 중 · 공고 확인"
    if kind == "마감":
        return "마감"
    return CHECK_NOTICE


def card_view(policy):
    summary = policy.get("summary") or {}
    return {
        "policy_id": policy["policy_id"],
        "badge": policy_store.status_badge(policy),
        "category": policy.get("category") or [],
        "title": policy.get("title"),
        "한줄요약": summary.get("한줄요약") or fallback_one_liner(policy),
        "신청기간": short_period(policy),
        "source_url": policy.get("source_url"),
    }


# ---------------------------------------------------------------
# ① 한 줄 요약 (전체, 매일 00:00)
# ---------------------------------------------------------------

def make_one_liner(policy, client):
    """정책 1건 → (한 줄 요약, 근거, 상태). 상태: ready / fallback"""
    answer = ask(client, ONE_LINER_PROMPT, one_liner_input(policy))
    text, evidence = str(answer.get("한줄요약") or ""), str(answer.get("근거") or "")
    problems = check_text("한줄요약", text, evidence, policy, ONE_LINER_MAX_CHARS)
    if problems:
        retry = ask(client, ONE_LINER_PROMPT, one_liner_input(policy) + "\n\n"
                    + REWRITE_NOTE.format(problems="\n".join(problems)))
        text, evidence = str(retry.get("한줄요약") or ""), str(retry.get("근거") or "")
        problems = check_text("한줄요약", text, evidence, policy, ONE_LINER_MAX_CHARS)
    if problems and all("자를 넘음" in issue or "원문에 없는 숫자" in issue for issue in problems):
        trimmed = cut_natural(drop_numbers(text, problems))   # 원문에 없는 숫자는 빼고, 길면 자연스럽게 줄임
        if len(trimmed) >= 8 and not check_text("한줄요약", trimmed, evidence, policy, ONE_LINER_MAX_CHARS):
            return trimmed, evidence, READY
    if problems or text.strip() == UNKNOWN:
        return fallback_one_liner(policy), "", "fallback"     # 지어내지 않고 원문 일부로
    return text, evidence, READY


def summarize_one_liners(policy_ids=None, client=None, on_progress=None, limit=None, concurrency=CONCURRENCY,
                         only_missing=True):
    """전체(또는 지정한) 정책의 한 줄 요약을 만들어 저장한다. 오케스트레이터가 refresh() 다음에 호출.
    limit: 시험용으로 앞 N건만.
    반환 data: {"done", "fallback", "failed", "total"}
    """
    lock = threading.Lock()

    def report(stage, message):
        if on_progress:
            with lock:
                try:
                    on_progress({"stage": stage, "message": message})
                except Exception:
                    pass

    policies = policy_store.load_policies()
    if only_missing:                                          # 이미 한 줄 요약이 있는 정책은 건너뜀 (비용·시간 절약)
        policies = [p for p in policies if not (p.get("summary") or {}).get("한줄요약")]
    if policy_ids is not None:
        wanted = set(policy_ids)
        policies = [p for p in policies if p["policy_id"] in wanted]
    if limit:
        policies = policies[:limit]
    if not policies:
        return {"agent": "summary", "status": "insufficient_results",
                "data": {"done": 0, "fallback": 0, "failed": [], "total": 0},
                "message": "요약할 정책이 없습니다.", "searched_sources": []}

    client = get_client(client)
    report("start", f"한 줄 요약 {len(policies)}건을 만드는 중입니다. (동시에 {concurrency}건)")
    results, failed, finished = {}, [], 0

    def work(policy):
        try:
            text, evidence, state = make_one_liner(policy, client)
        except Exception as error:                            # 한 건 실패가 전체를 멈추지 않도록
            return policy, None, str(error)
        summary = dict(policy.get("summary") or {})
        summary.update({"한줄요약": text, "one_liner_status": state, "created_at": now()})
        summary.setdefault("근거", {})["한줄요약"] = evidence
        return policy, summary, None

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        for future in as_completed([pool.submit(work, p) for p in policies]):
            policy, summary, error = future.result()
            finished += 1
            if error:
                failed.append(f"{policy['policy_id']}: {error}")
            else:
                results[policy["policy_id"]] = summary
            if finished % 50 == 0 or finished == len(policies):
                report("progress", f"한 줄 요약 {finished}/{len(policies)}건 처리")

    policy_store.update_summaries(results)
    fallback = sum(1 for s in results.values() if s["one_liner_status"] == "fallback")
    done = len(results) - fallback
    status = "failed" if not results else "success"
    message = f"한 줄 요약 {done}건 저장 (원문 일부로 대신한 것 {fallback}건, 실패 {len(failed)}건)"
    report("done", f"완료: {message}")
    return {"agent": "summary", "status": status,
            "data": {"done": done, "fallback": fallback, "failed": failed, "total": len(policies)},
            "message": message, "searched_sources": []}


# ---------------------------------------------------------------
# ② 롤다운 AI 요약 (클릭한 정책 1건)
# ---------------------------------------------------------------

def make_detail(policy, client, report=lambda stage, message: None):
    report("writing", f"'{policy.get('title')}' AI 요약을 만드는 중입니다.")
    answer = ask(client, DETAIL_PROMPT, detail_input(policy))
    texts = {name: str((answer.get(name) or {}).get("요약") or UNKNOWN) for name in DETAIL_ITEMS}
    evidence = {name: str((answer.get(name) or {}).get("근거") or "") for name in DETAIL_ITEMS}
    limits = {"대상": TARGET_MAX_CHARS, "내용": CONTENT_MAX_CHARS}

    def check_all():
        return {name: check_text(name, texts[name], evidence[name], policy, limits[name])
                for name in DETAIL_ITEMS if check_text(name, texts[name], evidence[name], policy, limits[name])}

    problems, retried = check_all(), False
    if problems:
        retried = True
        report("rewriting", "원문과 맞지 않는 부분을 다시 쓰는 중입니다.")
        fixed = ask(client, DETAIL_PROMPT, detail_input(policy) + "\n\n" + REWRITE_NOTE.format(
            problems="\n".join(i for issues in problems.values() for i in issues)))
        for name in problems:
            item = fixed.get(name) or {}
            texts[name], evidence[name] = str(item.get("요약") or UNKNOWN), str(item.get("근거") or "")
        problems = check_all()
    for name in problems:                                     # 끝까지 틀리면 지어내지 않음
        texts[name], evidence[name] = UNKNOWN, ""
    return texts, evidence, retried, [i for issues in problems.values() for i in issues]


def failed_detail(policy):
    """LLM 실패 시: 지원자격(코드)은 보여 주고 대상·내용만 실패 안내. 저장하지 않음."""
    summary = dict(policy.get("summary") or {})
    summary.update({"지원내용": {name: FAILED_TEXT for name in DETAIL_ITEMS},
                    "지원자격": qualifications(policy), "panel_status": FAILED})
    return summary


def summarize_detail(policy_id, client=None, on_progress=None, force=False):
    """'AI 요약' 클릭 시 화면이 호출. 그날 만든 요약이 있으면 바로, 없으면 만들어 저장 후 돌려준다.
    반환 data: {"policy_id", "summary", "reused", "panel_status"}
    """
    def report(stage, message):
        if on_progress:
            try:
                on_progress({"stage": stage, "message": message})
            except Exception:
                pass

    def envelope(status, summary, reused, message):
        return {"agent": "summary", "status": status,
                "data": {"policy_id": policy_id, "summary": summary, "reused": reused,
                         "panel_status": (summary or {}).get("panel_status")},
                "message": message, "searched_sources": []}

    policy = policy_store.get_policy(policy_id)
    if policy is None:
        return envelope("failed", None, False, "저장소에 없는 정책입니다.")

    saved = policy.get("summary") or {}
    if saved.get("지원내용") and saved.get("panel_status") in (READY, PARTIAL) and not force:
        report("reused", "오늘 만든 AI 요약을 보여 드려요.")
        return envelope("success", saved, True, "저장된 AI 요약")

    try:
        texts, evidence, retried, issues = make_detail(policy, get_client(client), report)
    except Exception as error:
        report("failed", "AI 요약을 불러오지 못했어요. 지원자격만 보여 드려요.")
        return envelope("failed", failed_detail(policy), False, f"요약 실패: {error}")

    summary = dict(saved)
    summary.update({
        "지원내용": texts,
        "지원자격": qualifications(policy),
        "panel_status": PARTIAL if issues else READY,
        "retried": retried,
        "issues": issues,
        "detail_created_at": now(),
    })
    summary.setdefault("근거", {}).update(evidence)
    # 저장이 실패해도(DB 권한 없음 등) 만든 요약은 화면에 보여 준다. 다음에 누르면 다시 만든다.
    try:
        policy_store.update_summary(policy_id, summary)
        save_error = None
    except Exception as error:
        save_error = str(error)
    if save_error:
        report("not_saved", "AI 요약을 만들었지만 저장하지 못했어요. (화면에는 보여 드려요)")
        return envelope("success", summary, False, f"새로 만든 AI 요약 (저장 실패: {save_error})")
    report("done", "AI 요약을 만들었어요.")
    return envelope("success", summary, False, "새로 만든 AI 요약")


# ---------------------------------------------------------------
# 실행
# ---------------------------------------------------------------

if __name__ == "__main__":
    args = sys.argv[1:]
    progress = lambda p: print(f"  [진행] {p['message']}")
    if args and args[0] == "one-liners":
        limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
        result = summarize_one_liners(on_progress=progress, limit=limit)
        print(f"\n상태: {result['status']} · {result['message']}")
        for policy in policy_store.load_policies()[: (limit or 5)]:
            card = card_view(policy)
            print(f" - [{card['badge']}] {card['title']}\n     → {card['한줄요약']}  ({card['신청기간']})")
    else:
        ids = args[1:] if args and args[0] == "detail" else (args or ["EP-4645"])
        for policy_id in ids:
            result = summarize_detail(policy_id, on_progress=progress, force=True)
            s = result["data"]["summary"] or {}
            print(f"\n■ {policy_id} · {result['message']} · 상태 {result['data']['panel_status']}")
            print("  [지원내용]")
            for name in DETAIL_ITEMS:
                print(f"   {name}: {(s.get('지원내용') or {}).get(name)}   (근거: {(s.get('근거') or {}).get(name) or '-'})")
            print("  [지원자격]")
            for name in QUALIFICATION_ITEMS:
                print(f"   {name}: {(s.get('지원자격') or {}).get(name)}")
            if s.get("issues"):
                print("  남은 문제: " + " / ".join(s["issues"]))
