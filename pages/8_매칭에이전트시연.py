# 검색/매칭 에이전트 시연 화면 (멘토 시연용)
"""
맞춤정책 안내 화면에서 매칭 에이전트가 하는 일을 순서대로 보여준다.

  1. 사용자와 검색 조건 (로그인: 저장된 내 조건 / 비로그인: 직접 고른 필터)
  2. 빠른 검색 (목록) — 코드 규칙만 사용, LLM 호출 없음
  3. AI 정밀 판정 (카드 클릭) — 코드 + LLM 원문 판정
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
FIXTURE = ROOT / "tests" / "fixtures" / "collector_v3_hayoung_jagyeokjeung.json"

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
.md-list td.small { font-size: 12.5px; color: var(--sub-text, #68736D); }
</style>
""")


# ---------------------------------------------------------------
# 화면 도우미
# ---------------------------------------------------------------
JUDGEMENT_CHIP = {m.J_OK: "ok", m.J_NO: "no", m.J_CHECK: "check"}
RESULT_CHIP = {m.PASS: "ok", m.EXCLUDE: "no", m.CHECK: "check", m.SKIP: "neutral"}

NEXT_ACTION = {
    "success": ("판정을 마쳤습니다. 결과를 요약 에이전트로 넘깁니다.", ""),
    "need_user_input": ("판단에 필요한 정보가 부족해 사용자에게 먼저 묻습니다.", "ask"),
    "insufficient_results": ("조건에 맞는 정책이 없어, 확인한 출처와 함께 안내합니다.", "ask"),
    "failed": ("처리에 실패해 조건 필터 결과만 보여줍니다.", "ask"),
}

REGION_OPTIONS = ["선택 안 함", "서울특별시", "서울특별시 은평구", "서울특별시 강남구",
                  "경기도", "경기도 고양시", "부산광역시"]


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


def table(headers, rows, widths=None):
    head = "".join(
        f'<th style="width:{widths[i]}">{escape(h)}</th>' if widths and widths[i] else f"<th>{escape(h)}</th>"
        for i, h in enumerate(headers)
    )
    return (f'<div class="md-table-wrap"><table class="md-table md-list"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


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
        note = f'<br><small>{escape(e["note"])}</small>' if e.get("note") else ""
        rows.append(
            f'<tr class="llm"><td>추가 요건<br>{escape(e.get("requirement") or "")}</td>'
            f'<td>{chip(e["result"], RESULT_CHIP.get(e["result"], "neutral"))}</td>'
            f'<td>{by_tag("LLM 판정 보정" if e.get("note") else "LLM")}</td>'
            f'<td>원문: {escape(e["evidence"])}{note}</td></tr>'
        )
    rows.append(
        f'<tr><td>신청 기간</td><td>{chip(result["apply_status"], "closed" if result["apply_status"] == m.CLOSED else "neutral")}</td>'
        f'<td>{by_tag("코드")}</td><td>{escape(result["apply_reason"])}</td></tr>'
    )
    return table(["조건", "판정", "판정한 곳", "근거"], rows, ["15%", "12%", "12%", None])


def action_box(response):
    text, cls = NEXT_ACTION.get(response["status"], (response["status"], ""))
    st.html(
        f'<div class="md-action {cls}"><div class="md-action-status">status: {escape(response["status"])}</div>'
        f'<div class="md-action-text">{escape(text)}</div>'
        f'<div class="md-action-msg">{escape(response["message"])}</div></div>'
    )


def missing_labels(keys, result):
    extra_names = {e.get("key"): e.get("requirement") for e in result.get("trace", {}).get("extras", []) if e.get("key")}
    return [m.FIELD_LABELS.get(k) or extra_names.get(k) or k for k in keys]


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


def load_store_policies():
    try:
        from src.agents_gayeong import policy_store

        store = policy_store.load_store()
        return store.get("policies") or [], store.get("sources") or {}, store.get("updated_at")
    except Exception:
        return [], {}, None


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
for key in ("md_collected", "md_policies", "md_conditions", "md_fast", "md_target",
            "md_first", "md_second", "md_fake_row"):
    state.setdefault(key, None)

with st.container(key="md-area"):

    st.html('<div class="md-title">매칭 에이전트 시연</div>'
            '<p class="md-lead">맞춤정책 안내 화면에서, 수집 에이전트가 찾은 정책이 이 사용자에게 해당하는지 판정합니다. '
            '목록은 코드로 빠르게 거르고, 카드를 열면 에이전트가 원문을 읽고 판단하거나 사용자에게 되묻습니다.</p>')

    if m.USE_MOCK_LLM:
        st.html('<span class="md-mode mock">MOCK 모드: .env 에 OPENAI_API_KEY 가 없어 LLM 판단을 흉내만 냅니다. '
                '시연 전에 키를 넣고 다시 실행하세요.</span>')
    else:
        st.html(f'<span class="md-mode live">실제 LLM 사용 중: {escape(m.MODEL)}</span>')

    # 1. 사용자와 검색 조건 ------------------------------------------------
    step(1, "사용자와 검색 조건",
         "로그인 사용자는 저장된 내 조건을 불러오고, 비로그인 사용자는 필터를 직접 고릅니다. "
         "에이전트는 두 경우 모두 같은 형식의 검색 조건을 받습니다.")

    base = st.date_input("판정 기준일 (만 나이와 신청 기간 계산에 사용, .env 의 TEST_BASE_DATE)",
                         value=m.get_base_date(), key="md_base")
    user_type = st.radio("사용자", ["로그인 사용자 (이하영의 저장된 내 조건)", "비로그인 사용자 (필터 직접 선택)"],
                         key="md_user_type", horizontal=True)
    member = user_type.startswith("로그인")

    if member:
        conditions = copy.deepcopy(m.HAYOUNG)
        user = m.normalize_conditions(conditions, base)
        st.html(
            '<div class="md-profile">'
            f'<div><span>이름</span>이하영 (로그인)</div>'
            f'<div><span>거주지</span>{escape(user["region"] or "")}</div>'
            f'<div><span>생년월일</span>{conditions["birth_date"]} (만 {user["age"]}세)</div>'
            f'<div><span>혼인</span>{user["marital"]}</div>'
            f'<div><span>취업상태</span>{escape(", ".join(user["employment"]))}</div>'
            f'<div><span>학력</span>{escape(", ".join(user["education"]))}</div>'
            f'<div><span>연소득</span>{user["income_min"]}~{user["income_max"]}만 원</div>'
            f'<div><span>가구원 수</span>{user["household_size"]}명 (가구 소득 미입력)</div>'
            '</div>'
        )
    else:
        c1, c2 = st.columns(2)
        region = c1.selectbox("지역", REGION_OPTIONS, index=1, key="md_g_region")
        marital = c2.selectbox("혼인여부", ["제한없음", "미혼", "기혼"], key="md_g_marital")
        c3, c4, c5 = st.columns(3)
        use_birth = c3.checkbox("생년월일 입력", key="md_g_use_birth")
        birth = c3.date_input("생년월일", value=date(1998, 2, 10), key="md_g_birth",
                              min_value=date(1970, 1, 1), max_value=date(2012, 12, 31), disabled=not use_birth)
        income_min = c4.number_input("연소득 (만 원 이상)", min_value=0, value=None, step=100, key="md_g_inc_min")
        income_max = c5.number_input("연소득 (만 원 이하)", min_value=0, value=None, step=100, key="md_g_inc_max")
        education = st.multiselect("학력 (비우면 제한없음)", m.EDUCATIONS, key="md_g_edu")
        employment = st.multiselect("취업상태 (비우면 제한없음)", m.EMPLOYMENTS, default=["미취업자"], key="md_g_emp")
        special = st.multiselect("특화분야 (비우면 제한없음)", m.SPECIAL_TARGETS, key="md_g_special")
        c6, c7 = st.columns(2)
        categories = c6.multiselect("분야 탭 (비우면 전체)", m.CATEGORIES, key="md_g_cat")
        open_only = c7.checkbox("마감임박 (접수 중인 정책만 보기)", key="md_g_open")
        conditions = {
            "user_type": "guest",
            "region": None if region == "선택 안 함" else region,
            "birth_date": birth.isoformat() if use_birth else None,
            "marital": None if marital == "제한없음" else marital,
            "income_range": {"min": income_min, "max": income_max},
            "education": education,
            "employment": employment,
            "special_target": special,
            "categories": categories,
            "open_only": open_only,
        }
        st.html('<p class="md-note">비로그인 사용자의 조건은 저장하지 않고 이번 검색에만 씁니다. '
                '특화분야와 소득은 외부 AI(LLM)로 보내지 않고 코드로만 비교합니다.</p>')

    store_policies, store_sources, store_updated = load_store_policies()
    source_options = ["저장된 수집 결과 (은평구청 실제 공고 1건)"]
    if store_policies:
        source_options.append(f"정책 저장소 전체 ({len(store_policies)}건, 키워드 없이 필터만)")
    if not m.USE_MOCK_LLM:
        source_options.append("수집 에이전트를 지금 실행 (키워드 검색)")
    source = st.radio("정책 데이터", source_options, key="md_source")
    live = source.startswith("수집 에이전트")
    keyword = st.text_input("수집 키워드", value="자격증", key="md_keyword") if live else "자격증"

    c8, c9 = st.columns(2)
    assume_open = c8.checkbox("모집 중이라고 가정하기 (실제 공고가 마감이라 되묻기 장면을 보여 주는 테스트 데이터)",
                              key="md_assume_open")
    no_limit = c9.checkbox("원문에 혼인·소득·학력 조건이 없으면 제한 없음으로 보기 (팀 합의 전 설정)",
                           key="md_no_limit")
    m.TREAT_UNMENTIONED_AS_NO_LIMIT = no_limit

    if st.button("검색 (빠른 검색 실행)", type="primary", key="md_run"):
        collected = None
        try:
            if live:
                from src.agents_gayeong.collector_agent import collect

                norm = m.normalize_conditions(conditions, base)
                profile = {"region": norm["region"], "age": norm["age"], "marital": norm["marital"],
                           "employment": (norm["employment"] or [None])[0]}
                with st.spinner("수집 에이전트가 저장된 정책에서 관련 정책을 찾는 중..."):
                    collected = collect(keyword, profile)
            elif source.startswith("정책 저장소"):
                collected = {"status": "success", "data": {"policies": store_policies, "not_found_sources": []},
                             "message": f"정책 저장소 전체를 불러왔습니다. (기준: {store_updated})",
                             "searched_sources": sorted(store_sources)}
            else:
                collected = json.loads(FIXTURE.read_text(encoding="utf-8"))
        except Exception as error:
            collected = {"status": "failed", "data": {"policies": []}, "message": str(error), "searched_sources": []}

        policies = (collected.get("data") or {}).get("policies") or []
        if assume_open:
            policies = [as_open_policy(p, base) for p in policies]
        state.md_collected, state.md_policies, state.md_conditions = collected, policies, conditions
        state.md_first = state.md_second = state.md_fake_row = state.md_target = None
        if collected.get("status") == "failed":
            state.md_fast = None
        else:
            with st.spinner("빠른 검색 중 (코드 규칙만 사용)..."):
                state.md_fast = m.match(conditions, policies, collected.get("searched_sources"),
                                        mode="fast", base_date=base)

    collected, policies, fast = state.md_collected, state.md_policies or [], state.md_fast
    if collected is not None and collected.get("status") == "failed":
        st.error(f"수집 에이전트가 실패해서 매칭을 실행하지 않았습니다. {collected.get('message', '')}")
        st.html('<p class="md-note">시연은 “저장된 수집 결과”로 진행하세요.</p>')
        st.stop()
    if fast is None:
        st.html('<p class="md-note">조건을 확인하고 검색을 누르면 단계별 판정 과정이 아래에 나타납니다.</p>')
        st.stop()

    policies_by_id = {p["policy_id"]: p for p in policies}
    run_conditions = state.md_conditions

    # 2. 빠른 검색 (목록) ---------------------------------------------------
    step(2, "빠른 검색 (목록)",
         "검색 목록에서는 LLM을 부르지 않고 코드 규칙만으로 거릅니다. 수백 건도 바로 처리되며, "
         "입력하지 않은 조건은 거르지 않고 ‘확인하지 않은 조건’으로 표시합니다.")
    sources = collected.get("searched_sources") or []
    counts = fast["data"].get("counts", {})
    st.html('<div class="md-sources">확인한 출처: '
            + '<span class="md-arrow">→</span>'.join(f"<b>{escape(s)}</b>" for s in sources)
            + f' (넘겨받은 정책 {counts.get("total", 0)}건, 조건 미충족 {counts.get("excluded", 0)}건, '
              f'분야·접수 필터 {counts.get("filtered", 0)}건 제외)</div>')
    if collected.get("message"):
        st.html(f'<div class="md-quote">{escape(collected["message"])}</div>')
    action_box(fast)

    results = fast["data"]["results"]
    rows = []
    for r in results[:30]:
        rows.append(
            f'<tr><td>{escape(r.get("title") or r["policy_id"])}</td>'
            f'<td>{chip(r["judgement"], JUDGEMENT_CHIP[r["judgement"]])}</td>'
            f'<td>{chip(r["apply_status"], "closed" if r["apply_status"] == m.CLOSED else "neutral")}</td>'
            f'<td class="small">{escape(", ".join(r["unchecked"]) or "없음")}</td>'
            f'<td class="small">{escape((r["reasons"] or [""])[0])}</td></tr>'
        )
    if rows:
        st.html(table(["정책", "판정", "신청", "확인하지 않은 조건", "주요 사유"], rows,
                      ["30%", "10%", "11%", "17%", None]))
        if len(results) > 30:
            st.html(f'<p class="md-note">상위 30건만 표시 (전체 {len(results)}건)</p>')
    if not results:
        st.stop()

    # 3. AI 정밀 판정 ------------------------------------------------------
    step(3, "AI 정밀 판정 (카드의 “AI 요약 / 원문” 클릭)",
         "정책 1건을 열면 에이전트가 원문을 읽고 코드가 판단하지 못한 조건과 추가 요건을 확인합니다. "
         "근거 문장이 원문에 실제로 있을 때만 인정합니다.")
    labels = {f'{r.get("title")} ({r["policy_id"]})': r["policy_id"] for r in results}
    picked = st.selectbox("정밀 판정할 정책", list(labels), key="md_pick")
    if st.button("AI 정밀 판정", type="primary", key="md_precise"):
        target = policies_by_id[labels[picked]]
        state.md_target = target
        with st.spinner("매칭 에이전트가 원문을 읽고 판정하는 중..."):
            state.md_first = m.match(run_conditions, [target], sources, mode="precise", base_date=base)
        state.md_second = state.md_fake_row = None

    first, target = state.md_first, state.md_target
    if first is None:
        st.stop()

    for result in first["data"]["results"]:
        url = (target or {}).get("source_url") or ""
        title = escape(result.get("title") or result["policy_id"])
        title_html = f'<a href="{escape(url)}" target="_blank">{title}</a>' if url.startswith("http") else title
        st.html(f'<div class="md-policy-head"><span class="md-policy-title">{title_html}</span>'
                f'{chip(result["judgement"], JUDGEMENT_CHIP[result["judgement"]])}'
                f'{chip((target or {}).get("source", ""), "neutral")}</div>')
        st.html(trace_table(result))

    with st.expander("근거 검증 장치 시험하기 (LLM이 원문에 없는 근거를 대면?)"):
        st.html(f'<p class="md-note">가짜 LLM이 원문에 없는 문장 “{FakeEvidenceClient.FAKE}”을 근거로 '
                '혼인 조건을 ‘통과’라고 답하게 만든 뒤, 에이전트가 이를 받아들이는지 확인합니다.</p>')
        if st.button("가짜 근거로 시험하기", key="md_fake") and target:
            fake_user = m.normalize_conditions({**run_conditions, "marital": "미혼"}, base)
            fake_policy = {**target, "marital": None}
            item, _ = m.evaluate_policy(fake_user, fake_policy, base, client=FakeEvidenceClient(), mock=False)
            state.md_fake_row = next(f for f in item["trace"]["fields"] if f["field"] == "marital")
        row = state.md_fake_row
        if row:
            st.html(table(["조건", "판정", "판정한 곳", "근거"], [
                f'<tr class="llm"><td>{escape(row["label"])}</td>'
                f'<td>{chip(row["result"], RESULT_CHIP.get(row["result"], "neutral"))}</td>'
                f'<td>{by_tag(row["decided_by"])}</td><td>{escape(row["reason"])}</td></tr>'
            ]))

    # 4. 에이전트의 다음 행동 ---------------------------------------------
    step(4, "에이전트의 다음 행동",
         "판정 결과를 보고 다음에 할 일을 스스로 정합니다. 오케스트레이터는 이 status 값만 보고 다음 단계를 부릅니다.")
    action_box(first)

    question = first["data"].get("question_to_user")
    if first["status"] == "need_user_input" and question:
        saved = "로그인 사용자는 답을 내 조건에 저장해 다음에는 묻지 않습니다." if member else \
                "비로그인 사용자의 답은 이번 판정에만 씁니다."
        st.html('<p class="md-note">아래 질문은 에이전트가 원문을 읽고 만든 것입니다. ‘예’는 원문의 제한 조건에 '
                f'걸리는 상황이 있다는 뜻입니다. {saved}</p>')
        answers, household = {}, {}
        for i, item in enumerate(question["items"]):
            if item.get("evidence"):
                st.html(f'<p class="md-note" style="margin:10px 0 -6px">원문: {escape(item["evidence"])}</p>')
            if item["key"] == "household":
                h1, h2 = st.columns(2)
                household["size"] = h1.number_input("가구원 수", min_value=1, max_value=6, value=4, key=f"md_q_{i}_s")
                household["annual"] = h2.number_input(item["question"], min_value=0, step=100, value=4000,
                                                      key=f"md_q_{i}_a")
            else:
                answer = st.radio(item["question"], ["아니오", "예"], horizontal=True, index=None, key=f"md_q_{i}")
                answers[item["key"]] = {"question": item["question"], "answer": answer}

        unanswered = [k for k, v in answers.items() if v["answer"] is None]
        if st.button("답변하고 다시 판정", type="primary", key="md_answer"):
            if unanswered:
                st.warning("모든 질문에 답한 뒤 다시 판정해 주세요.")
                st.stop()
            answered = {**run_conditions, "extra_info": answers}
            if household:
                answered["household"] = household
            with st.spinner("답변을 반영해 다시 판정하는 중..."):
                state.md_second = m.match(answered, [target], sources, mode="precise", base_date=base)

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
                f'<td>{escape(", ".join(gone) or "없음")}</td><td>{escape(", ".join(left) or "없음")}</td></tr>'
            )
        st.html(table(["정책", "판정 변화", "해결된 항목", "남은 확인 항목"], rows))
        action_box(second)
        for result in second["data"]["results"]:
            with st.expander(f"다시 판정한 조건별 근거: {result.get('title') or result['policy_id']}"):
                st.html(trace_table(result))

    with st.expander("에이전트 응답 원본 보기 (합의안 형식 JSON)"):
        st.json(second if second is not None else first)

    st.html('<p class="md-note" style="margin-top:28px">추천 결과는 신청 자격을 확정하지 않습니다. '
            '실제 자격과 접수 상태는 공식 공고에서 확인해야 합니다.</p>')
