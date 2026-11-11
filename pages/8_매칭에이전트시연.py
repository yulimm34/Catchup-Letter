# 검색/매칭 에이전트 시연 화면 (멘토 시연용)
"""
에이전트가 무엇을 판단했는지 순서대로 보여준다.

  1. 사용자와 데이터 선택
  2. 수집 에이전트가 넘긴 정책
  3. 조건별 판정 (코드가 판정한 것 / LLM 이 원문을 읽고 판정한 것)
  4. 에이전트의 다음 행동 (되묻기 포함)
  5. 답변 반영 후 다시 판정한 결과

시연 전 .env 에 OPENAI_API_KEY 를 넣어야 실제 LLM 으로 동작한다.
"""

import copy
import json
from datetime import date, timedelta
from html import escape
from pathlib import Path

import streamlit as st

from src.agents_matching import matching_agent as m

st.set_page_config(
    page_title="매칭 에이전트 시연 | Catch-Up Letter",
    page_icon="💌",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ROOT = Path(__file__).resolve().parents[1]
CSS_PATH = ROOT / "css" / "style.css"
FIXTURE = ROOT / "tests" / "fixtures" / "collector_hayoung_jagyeokjeung.json"

if CSS_PATH.exists():
    st.html(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>")

try:
    from src.navbar import render_navbar

    render_navbar()
except Exception:  # 네비게이션 오류가 시연을 막지 않도록
    pass


# ---------------------------------------------------------------
# 화면 전용 CSS (프로젝트 공통 색상 사용)
# ---------------------------------------------------------------
st.html("""
<style>
.st-key-md-area { max-width: 980px; margin: 0 auto; }
.st-key-md-area [data-testid="stVerticalBlock"] { gap: 0.6rem; }

.md-title { font-size: 30px; font-weight: 800; letter-spacing: -0.8px;
            color: var(--main-text, #24362E); margin: 6px 0 4px; }
.md-lead { color: var(--sub-text, #68736D); font-size: 15px; line-height: 1.7; margin-bottom: 6px; }

.md-mode { display: inline-block; padding: 5px 12px; border-radius: 999px; font-size: 13px;
           font-weight: 700; margin: 4px 0 10px; }
.md-mode.live { background: #E9F2EB; color: var(--main-green, #176344); }
.md-mode.mock { background: #FFF0F2; color: #E9282D; }

.md-step { display: flex; align-items: baseline; gap: 12px; margin: 34px 0 6px;
           padding-top: 18px; border-top: 1px solid var(--line-color, #E7EAE4); }
.md-step-no { flex: none; width: 30px; height: 30px; border-radius: 50%;
              background: var(--main-green, #176344); color: #fff; font-weight: 800;
              display: inline-flex; align-items: center; justify-content: center; font-size: 15px; }
.md-step-title { font-size: 21px; font-weight: 800; color: var(--main-text, #24362E); }
.md-step-desc { color: var(--sub-text, #68736D); font-size: 14px; margin: 0 0 8px 42px; line-height: 1.6; }

.md-profile { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px 18px;
              background: #fff; border: 1px solid var(--line-color, #E7EAE4); border-radius: 12px;
              padding: 16px 18px; }
.md-profile div { font-size: 14px; color: var(--main-text, #24362E); }
.md-profile span { display: block; font-size: 12px; color: var(--sub-text, #68736D); margin-bottom: 2px; }

.md-sources { font-size: 15px; font-weight: 700; color: var(--main-text, #24362E); }
.md-sources b { color: var(--main-green, #176344); }
.md-quote { border-left: 3px solid var(--main-green, #176344); padding: 6px 12px; margin: 6px 0 4px;
            color: var(--main-text, #24362E); font-size: 14px; line-height: 1.7; background: #fff; }

.md-policy-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 14px 0 8px; }
.md-policy-title { font-size: 17px; font-weight: 800; color: var(--main-text, #24362E); margin-right: 4px; }
.md-policy-title a { color: inherit; text-decoration: underline; text-underline-offset: 3px; }

.chip { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12.5px; font-weight: 700;
        white-space: nowrap; }
.chip.ok { background: #E9F2EB; color: #176344; }
.chip.no { background: #FFF0F2; color: #C81E23; }
.chip.check { background: #FFF4DD; color: #8A5300; }
.chip.neutral { background: #F1F2EF; color: #4D5751; }
.chip.closed { background: #F1F2EF; color: #4D5751; border: 1px dashed #A9B0AB; }

.md-table-wrap { overflow-x: auto; }
.md-table { width: 100%; border-collapse: collapse; background: #fff; font-size: 14px;
            border: 1px solid var(--line-color, #E7EAE4); border-radius: 10px; overflow: hidden; }
.md-table th { text-align: left; font-weight: 700; color: var(--sub-text, #68736D); font-size: 12.5px;
               padding: 9px 12px; background: #FAFBF9; border-bottom: 1px solid var(--line-color, #E7EAE4); }
.md-table td { padding: 10px 12px; border-bottom: 1px solid #F0F2EE; vertical-align: top; line-height: 1.6;
               color: var(--main-text, #24362E); }
.md-table tr:last-child td { border-bottom: none; }
.md-table tr.llm td { background: #FFFBFB; }
.by { font-size: 12.5px; font-weight: 700; white-space: nowrap; }
.by.code { color: #4D5751; }
.by.llm { color: #E9282D; }
.by.held { color: #8A5300; }

.md-action { background: #fff; border: 2px solid var(--main-green, #176344); border-radius: 14px;
             padding: 18px 20px; margin-top: 4px; }
.md-action.ask { border-color: #E9282D; }
.md-action-status { font-size: 13px; font-weight: 700; color: var(--sub-text, #68736D); }
.md-action-text { font-size: 20px; font-weight: 800; color: var(--main-text, #24362E); margin: 4px 0 6px;
                  letter-spacing: -0.4px; }
.md-action-msg { font-size: 14px; color: var(--sub-text, #68736D); line-height: 1.6; }

.md-arrow { color: var(--sub-text, #68736D); padding: 0 6px; }
.md-note { font-size: 13px; color: var(--sub-text, #68736D); line-height: 1.7; }
</style>
""")


# ---------------------------------------------------------------
# 화면 도우미
# ---------------------------------------------------------------
JUDGEMENT_CHIP = {m.J_OK: "ok", m.J_NO: "no", m.J_CHECK: "check"}
RESULT_CHIP = {m.PASS: "ok", m.EXCLUDE: "no", m.CHECK: "check"}

NEXT_ACTION = {
    "success": ("판정을 마쳤습니다. 결과를 요약 에이전트로 넘깁니다.", ""),
    "need_user_input": ("판단에 필요한 정보가 부족해 사용자에게 먼저 묻습니다.", "ask"),
    "insufficient_results": ("조건에 맞는 정책이 없어, 확인한 출처와 함께 안내합니다.", "ask"),
    "failed": ("처리에 실패해 조건 필터 결과만 보여줍니다.", "ask"),
}


def missing_labels(keys, result):
    """missing_info 키를 화면용 한글 이름으로."""
    extra_names = {e.get("key"): e.get("requirement") for e in result["trace"]["extras"] if e.get("key")}
    return [m.FIELD_LABELS.get(k) or extra_names.get(k) or k for k in keys]


def chip(text, kind):
    return f'<span class="chip {kind}">{escape(str(text))}</span>'


def step(no, title, desc):
    st.html(
        f'<div class="md-step"><span class="md-step-no">{no}</span>'
        f'<span class="md-step-title">{escape(title)}</span></div>'
        f'<p class="md-step-desc">{escape(desc)}</p>'
    )


def by_tag(decided_by):
    if decided_by == "코드":
        return '<span class="by code">코드</span>'
    if decided_by == "LLM":
        return '<span class="by llm">LLM</span>'
    return f'<span class="by held">{escape(decided_by)}</span>'


def trace_table(result):
    rows = []
    for f in result["trace"]["fields"]:
        cls = "llm" if f["decided_by"] != "코드" else ""
        rows.append(
            f'<tr class="{cls}"><td>{escape(f["label"])}</td>'
            f'<td>{chip(f["result"], RESULT_CHIP.get(f["result"], "neutral"))}</td>'
            f'<td>{by_tag(f["decided_by"])}</td><td>{escape(f["reason"])}</td></tr>'
        )
    for e in result["trace"]["extras"]:
        rows.append(
            f'<tr class="llm"><td>추가 요건<br>{escape(e.get("requirement") or "")}</td>'
            f'<td>{chip(e["result"], RESULT_CHIP.get(e["result"], "neutral"))}</td>'
            f'<td>{by_tag("LLM 판정 보정" if e.get("note") else "LLM")}</td>'
            f'<td>원문: {escape(e["evidence"])}'
            + (f'<br><small>{escape(e["note"])}</small>' if e.get("note") else "")
            + '</td></tr>'
        )
    rows.append(
        f'<tr><td>신청 기간</td><td>{chip(result["apply_status"], "closed" if result["apply_status"] == m.CLOSED else "neutral")}</td>'
        f'<td>{by_tag("코드")}</td><td>{escape(result["apply_reason"])}</td></tr>'
    )
    return (
        '<div class="md-table-wrap"><table class="md-table">'
        '<thead><tr><th style="width:15%">조건</th><th style="width:12%">판정</th>'
        '<th style="width:12%">판정한 곳</th><th>근거</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def policy_head(result, policies_by_id):
    policy = policies_by_id.get(result["policy_id"], {})
    title = escape(result.get("title") or result["policy_id"])
    url = policy.get("source_url") or ""
    title_html = f'<a href="{escape(url)}" target="_blank">{title}</a>' if url.startswith("http") else title
    return (
        f'<div class="md-policy-head"><span class="md-policy-title">{title_html}</span>'
        f'{chip(result["judgement"], JUDGEMENT_CHIP[result["judgement"]])}'
        f'{chip(policy.get("source", ""), "neutral")}</div>'
    )


def run_matching(profile, policies, checked, base):
    with st.spinner("매칭 에이전트가 판정하는 중..."):
        return m.match(profile, policies, checked, base_date=base)


def as_open_policy(policy, base):
    """같은 정책을 신청 기간 중으로 바꾼 테스트 데이터 (TEST- 접두사)."""
    open_policy = copy.deepcopy(policy)
    open_policy.update({
        "policy_id": "TEST-" + policy["policy_id"],
        "apply_type": "기간",
        "apply_start": base.replace(day=1).isoformat(),
        "apply_end": (base + timedelta(days=20)).isoformat(),
    })
    return open_policy


class FakeEvidenceClient:
    """근거 검증 장치 시험용: 원문에 없는 문장을 근거로 '통과'라고 답하는 가짜 LLM."""

    FAKE = "미혼 청년만 신청할 수 있습니다."

    class _Response:
        def __init__(self, text):
            self.output_text = text

    def __init__(self):
        self.responses = self

    def create(self, **kwargs):
        return self._Response(json.dumps({
            "field_judgements": [{"field": "marital", "result": "통과", "evidence": self.FAKE}],
            "extra_requirements": [],
        }, ensure_ascii=False))


# ---------------------------------------------------------------
# 화면
# ---------------------------------------------------------------
state = st.session_state
state.setdefault("md_collected", None)
state.setdefault("md_policies", [])
state.setdefault("md_first", None)
state.setdefault("md_second", None)
state.setdefault("md_answers", None)
state.setdefault("md_fake_row", None)

with st.container(key="md-area"):

    st.html('<div class="md-title">매칭 에이전트 시연</div>'
            '<p class="md-lead">수집 에이전트가 찾은 정책이 이 사용자에게 해당하는지 판정하고, '
            '판단이 안 되는 부분은 원문 근거를 찾거나 사용자에게 되묻습니다.</p>')

    if m.USE_MOCK_LLM:
        st.html('<span class="md-mode mock">MOCK 모드: .env 에 OPENAI_API_KEY 가 없어 LLM 판단을 흉내만 냅니다. '
                '시연 전에 키를 넣고 다시 실행하세요.</span>')
    else:
        st.html(f'<span class="md-mode live">실제 LLM 사용 중: {escape(m.MODEL)}</span>')

    # 1. 사용자와 데이터 ------------------------------------------------
    step(1, "사용자와 데이터", "가상 페르소나 이하영의 조건으로, 수집 에이전트가 넘긴 정책을 판정합니다.")

    base = st.date_input("판정 기준일 (만 나이와 신청 기간 계산에 사용)", value=m.get_base_date(),
                         key="md_base")
    profile = m.HAYOUNG
    user = m.normalize_profile(profile, base)
    income = profile["income"]
    st.html(
        '<div class="md-profile">'
        f'<div><span>이름</span>이하영</div>'
        f'<div><span>거주지</span>{escape(profile["region"])}</div>'
        f'<div><span>생년월일</span>{profile["birth_date"]} (만 {user["age"]}세)</div>'
        f'<div><span>혼인</span>{profile["marital"]}</div>'
        f'<div><span>취업 상태</span>{profile["employment"]}</div>'
        f'<div><span>본인 연소득</span>{income["annual"]}만 원</div>'
        f'<div><span>가구원 수</span>{profile["household_size"]}명 (가구 소득 미입력)</div>'
        f'<div><span>찾는 정책</span>{escape(", ".join(profile["keywords"]))}</div>'
        '</div>'
    )

    source_options = ["저장된 수집 결과 (은평구청 실제 공고, 11월 10일 수집)"]
    if not m.USE_MOCK_LLM:
        source_options.append("수집 에이전트를 지금 실행")
    source = st.radio("정책 데이터", source_options, key="md_source")
    live = source == "수집 에이전트를 지금 실행"
    keyword = st.text_input("수집 키워드", value="자격증", key="md_keyword") if live else "자격증"

    assume_open = st.checkbox(
        "모집 중이라고 가정하기 (실제 공고는 마감 상태라, 신청 기간만 바꾼 테스트 데이터로 되묻기 장면을 보여줍니다)",
        key="md_assume_open",
    )

    no_limit = st.checkbox(
        "원문 지원대상에 혼인·소득 조건이 없으면 제한 없음으로 보기 (팀 합의 전 설정, 끄면 합의안대로 확인필요)",
        key="md_no_limit",
    )
    m.TREAT_UNMENTIONED_AS_NO_LIMIT = no_limit

    if st.button("매칭 실행", type="primary", key="md_run"):
        try:
            if live:
                from src.agents_gayeong.collector_agent import collect

                with st.spinner("수집 에이전트가 온통청년과 은평구청을 확인하는 중..."):
                    collected = collect(keyword, profile)
            else:
                collected = json.loads(FIXTURE.read_text(encoding="utf-8"))
        except Exception as error:
            st.error(f"수집 에이전트 실행 중 오류가 났습니다: {error}. 저장된 수집 결과로 다시 실행해 보세요.")
            collected = None

        if collected is not None and collected.get("status") == "failed":
            state.md_collected, state.md_policies = collected, []
            state.md_first = state.md_second = state.md_fake_row = None
        elif collected is not None:
            policies = collected.get("data") or []
            if assume_open:
                policies = [as_open_policy(p, base) for p in policies]
            state.md_collected = collected
            state.md_policies = policies
            state.md_first = run_matching(profile, policies, collected.get("checked_sources"), base)
            state.md_second = None
            state.md_answers = None
            state.md_fake_row = None

    collected, policies, first = state.md_collected, state.md_policies, state.md_first
    if collected is not None and collected.get("status") == "failed":
        st.error(f"수집 에이전트가 실패해서 매칭을 실행하지 않았습니다. {collected.get('message', '')}")
        st.html('<p class="md-note">시연은 “저장된 수집 결과”로 진행하세요. 실시간 수집을 쓰려면 온통청년 키를 '
                '.env 에 넣고 캐시를 먼저 만들어야 합니다.</p>')
        st.stop()
    if first is None:
        st.html('<p class="md-note">조건을 확인하고 매칭 실행을 누르면 단계별 판정 과정이 아래에 나타납니다.</p>')
        st.stop()

    policies_by_id = {p["policy_id"]: p for p in policies}

    # 2. 수집 에이전트가 넘긴 정책 ----------------------------------------
    step(2, "수집 에이전트가 넘긴 정책",
         "수집 에이전트가 키워드와 관련된 정책을 찾고, 부족하면 거주지 구청까지 추가로 확인합니다.")
    checked = collected.get("checked_sources") or []
    st.html('<div class="md-sources">확인한 출처: '
            + '<span class="md-arrow">→</span>'.join(f"<b>{escape(s)}</b>" for s in checked)
            + f' (넘겨받은 정책 {len(policies)}건)</div>')
    if collected.get("message"):
        st.html(f'<div class="md-quote">{escape(collected["message"])}</div>')

    # 3. 조건별 판정 ------------------------------------------------------
    step(3, "조건별 판정",
         "값으로 비교할 수 있는 조건은 코드가 판정합니다. 문장으로 된 조건과 추가 요건은 LLM이 원문을 읽고 판정하며, "
         "근거 문장이 원문에 실제로 있을 때만 인정합니다.")
    for result in first["data"]["results"]:
        st.html(policy_head(result, policies_by_id))
        st.html(trace_table(result))

    with st.expander("근거 검증 장치 시험하기 (LLM이 원문에 없는 근거를 대면?)"):
        st.html(f'<p class="md-note">가짜 LLM이 원문에 없는 문장 “{FakeEvidenceClient.FAKE}”을 근거로 '
                '혼인 조건을 ‘통과’라고 답하게 만든 뒤, 에이전트가 이를 받아들이는지 확인합니다.</p>')
        if st.button("가짜 근거로 시험하기", key="md_fake") and policies:
            item, _ = m.evaluate_policy(user, policies[0], base, client=FakeEvidenceClient(), mock=False)
            state.md_fake_row = next(f for f in item["trace"]["fields"] if f["field"] == "marital")
        row = state.get("md_fake_row")
        if row:
            st.html(
                '<div class="md-table-wrap"><table class="md-table"><thead><tr><th>조건</th><th>판정</th>'
                '<th>판정한 곳</th><th>근거</th></tr></thead><tbody>'
                f'<tr class="llm"><td>{escape(row["label"])}</td>'
                f'<td>{chip(row["result"], RESULT_CHIP.get(row["result"], "neutral"))}</td>'
                f'<td>{by_tag(row["decided_by"])}</td><td>{escape(row["reason"])}</td></tr>'
                '</tbody></table></div>'
            )

    # 4. 에이전트의 다음 행동 ---------------------------------------------
    step(4, "에이전트의 다음 행동",
         "판정 결과를 보고 다음에 할 일을 스스로 정합니다. 오케스트레이터는 이 status 값만 보고 다음 단계를 부릅니다.")
    text, cls = NEXT_ACTION.get(first["status"], (first["status"], ""))
    st.html(
        f'<div class="md-action {cls}"><div class="md-action-status">status: {escape(first["status"])}</div>'
        f'<div class="md-action-text">{escape(text)}</div>'
        f'<div class="md-action-msg">{escape(first["message"])}</div></div>'
    )

    question = first["data"].get("question_to_user")
    if first["status"] == "need_user_input" and question:
        st.html('<p class="md-note">아래 질문은 에이전트가 원문을 읽고 만든 것입니다. 답하면 그 답을 '
                'extra_info 에 넣어 다시 판정합니다. ‘예’는 원문의 제한 조건에 걸리는 상황이 있다는 뜻입니다.</p>')
        answers = {}
        for i, item in enumerate(question["items"]):
            if item.get("evidence"):
                st.html(f'<p class="md-note" style="margin:10px 0 -6px">원문: {escape(item["evidence"])}</p>')
            if item["key"] == "household_annual":
                answers[item["key"]] = st.number_input(item["question"], min_value=0, step=100, value=4000,
                                                       key=f"md_q_{i}")
            else:
                answer = st.radio(item["question"], ["아니오", "예"], horizontal=True, index=None,
                                  key=f"md_q_{i}")
                answers[item["key"]] = {"question": item["question"], "answer": answer}

        unanswered = [k for k, v in answers.items() if isinstance(v, dict) and v["answer"] is None]
        if st.button("답변하고 다시 판정", type="primary", key="md_answer"):
            if unanswered:
                st.warning("모든 질문에 답한 뒤 다시 판정해 주세요.")
                st.stop()
            answered = {**profile, "extra_info": answers}
            state.md_answers = answers
            state.md_second = run_matching(answered, policies, checked, base)

    elif first["status"] == "insufficient_results":
        st.html(f'<p class="md-note">확인한 출처: {escape(", ".join(checked) or "없음")}. '
                '사용자에게는 원문 확인과 문의처를 안내합니다.</p>')

    # 5. 다시 판정한 결과 -------------------------------------------------
    second = state.md_second
    if second is not None:
        step(5, "답변을 반영해 다시 판정한 결과", "같은 정책을 사용자 답변과 함께 다시 판정했습니다.")
        before = {r["policy_id"]: r for r in first["data"]["results"]}
        rows = []
        for r in second["data"]["results"]:
            b = before.get(r["policy_id"], {})
            gone = missing_labels([x for x in b.get("missing_info", []) if x not in r["missing_info"]], b)
            left = missing_labels(r["missing_info"], r)
            rows.append(
                f'<tr><td>{escape(r.get("title") or r["policy_id"])}</td>'
                f'<td>{chip(b.get("judgement", "-"), JUDGEMENT_CHIP.get(b.get("judgement"), "neutral"))}'
                f'<span class="md-arrow">→</span>{chip(r["judgement"], JUDGEMENT_CHIP[r["judgement"]])}</td>'
                f'<td>{escape(", ".join(gone) or "없음")}</td>'
                f'<td>{escape(", ".join(left) or "없음")}</td></tr>'
            )
        st.html(
            '<div class="md-table-wrap"><table class="md-table"><thead><tr><th>정책</th><th>판정 변화</th>'
            '<th>해결된 항목</th><th>남은 확인 항목</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
        )
        text, cls = NEXT_ACTION.get(second["status"], (second["status"], ""))
        st.html(
            f'<div class="md-action {cls}"><div class="md-action-status">status: {escape(second["status"])}</div>'
            f'<div class="md-action-text">{escape(text)}</div>'
            f'<div class="md-action-msg">{escape(second["message"])}</div></div>'
        )
        for result in second["data"]["results"]:
            with st.expander(f"다시 판정한 조건별 근거: {result.get('title') or result['policy_id']}"):
                st.html(trace_table(result))

    # 에이전트 응답 원본 -------------------------------------------------
    with st.expander("에이전트 응답 원본 보기 (합의안 형식 JSON)"):
        st.json(second if second is not None else first)

    st.html('<p class="md-note" style="margin-top:28px">추천 결과는 신청 자격을 확정하지 않습니다. '
            '실제 자격과 접수 상태는 공식 공고에서 확인해야 합니다.</p>')
