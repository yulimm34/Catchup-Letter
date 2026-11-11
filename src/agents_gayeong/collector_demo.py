"""수집+정제 에이전트 테스트 화면 (담당: 이가영)

유림님 앱(app.py, pages/)과 별개로 실행하는 확인용 화면입니다. (서비스 화면 아님)
  탭 1. 전체 정책      — 키워드 없이 저장소의 정책 목록 (지역·분야·마감 필터)
  탭 2. 수집 갱신 실행  — 수집 트리거(refresh) 를 직접 실행
  탭 3. 키워드 검색    — 저장소에서 키워드 검색 vs 에이전트 관련성 판단 비교

실행 (프로젝트 최상위 폴더에서):
  python -m streamlit run src/agents_gayeong/collector_demo.py
종료: 터미널에서 Ctrl + C
"""

import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import streamlit as st

from src.agents_gayeong import collector_agent, policy_store, refresh, schema

st.set_page_config(page_title="수집 에이전트 테스트", page_icon="🔎", layout="wide")

STATUS_LABEL = {
    "success": ("정책을 찾았습니다", "✅"),
    "insufficient_results": ("맞는 정책을 찾지 못했습니다", "⚠️"),
    "failed": ("오류가 발생했습니다", "❌"),
}
TOOL_NAMES = {
    "search_youth_policies": "온통청년(저장소) 검색",
    "search_eunpyeong_policies": "은평구청(저장소) 추가 탐색",
}
FIELD_LABELS = {
    "title": "정책명", "source_url": "원문 링크", "region": "지역", "age_min": "최소 나이",
    "age_max": "최대 나이", "marital": "혼인 조건", "apply_type": "신청 유형", "apply_start": "신청 시작일",
    "apply_end": "신청 마감일", "income": "소득 조건", "raw_text": "원문", "employment": "취업상태",
    "education": "학력", "major": "전공요건", "special_target": "특화분야",
    "details.상세내용": "상세내용", "details.신청방법": "신청방법", "details.제출서류": "제출서류",
    "details.유의사항": "유의사항", "details.문의처": "문의처",
}


def region_text(region):
    if not region:
        return "확인 필요"
    if len(region) > 3:
        return f"{', '.join(region[:3])} 외 {len(region) - 3}곳"
    return ", ".join(region)


def age_text(policy):
    low, high = policy.get("age_min"), policy.get("age_max")
    if low is None and high is None:
        return "확인 필요"
    return f"{low if low is not None else '?'} ~ {high if high is not None else '?'}세"


def show_policy(policy):
    with st.container(border=True):
        st.markdown(f"#### {policy['title']}")
        badge = "🔴 마감" if policy.get("apply_type") == "마감" else f"🟢 {policy.get('apply_type') or '신청 유형 확인 필요'}"
        st.write(f"**출처** {policy['source']}   ·   **상태** {badge}   ·   **요약** {'있음' if policy.get('summary') else '요약 필요'}")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("나이", age_text(policy))
        c2.metric("지역", region_text(policy.get("region")))
        c3.metric("혼인 조건", policy.get("marital") or "확인 필요")
        c4.metric("분야", ", ".join(policy.get("category") or []) or "-")
        income = policy.get("income") or {}
        conditions = [
            ("취업상태", policy.get("employment")), ("학력", policy.get("education")),
            ("전공요건", policy.get("major")), ("특화분야", policy.get("special_target")),
        ]
        for name, values in conditions:
            st.write(f"**{name}** " + (" · ".join(values) if values else "확인 필요"))
        st.write(f"**소득** {income.get('text') or '확인 필요'}")
        missing = policy.get("missing_fields") or []
        if missing:
            st.warning("원문에서 확인되지 않은 항목: " + ", ".join(FIELD_LABELS.get(f, f) for f in missing))
        url = policy.get("source_url") or ""
        if url.startswith("http"):
            st.link_button("원문 페이지 열기", url)
        with st.expander("상세 내용 (신청방법·제출서류·유의사항·문의처)"):
            for name, text in (policy.get("details") or {}).items():
                st.markdown(f"**{name}**  \n{text or '-'}")
        with st.expander("원문 (raw_text)"):
            st.text(policy.get("raw_text") or "")
        with st.expander("전체 데이터 (JSON)"):
            st.json(policy)


# ---------------------------------------------------------------
# 사이드바: 사용자 프로필
# ---------------------------------------------------------------

with st.sidebar:
    st.header("사용자 프로필")
    region = st.text_input("거주 지역 (비우면 전체)", "서울특별시 은평구")
    age = st.number_input("나이", min_value=15, max_value=50, value=28)
    marital = st.selectbox("혼인 여부", ["미혼", "기혼"])
    employment = st.selectbox("취업상태", [e for e in schema.EMPLOYMENTS if e != "무관"], index=2)
    education = st.selectbox("학력", [e for e in schema.EDUCATIONS if e != "무관"], index=6)
    income = st.number_input("연소득(만원)", min_value=0, max_value=20000, value=0, step=100)
    st.caption("기본값: 대표 페르소나 이하영")
profile = {"region": region, "age": age, "marital": marital, "employment": employment,
           "education": education, "income": income}

st.title("🔎 수집+정제 에이전트 테스트")
saved = policy_store.load_store()
if saved["updated_at"]:
    info = " · ".join(f"{name} {v['count']}건{'' if v['complete'] else ' (일부)'}" for name, v in saved["sources"].items())
    st.caption(f"저장소 기준: {saved['updated_at']} · 마감 기준일 {saved['base_date']} · {info} · 전체 {len(saved['policies'])}건")
else:
    st.warning("저장된 정책이 없습니다. '수집 갱신 실행' 탭에서 먼저 실행하세요.")

tab_list, tab_refresh, tab_search = st.tabs(["전체 정책 (키워드 없이)", "수집 갱신 실행", "키워드 검색 (에이전트)"])

# ---------------------------------------------------------------
# 탭 1. 전체 정책
# ---------------------------------------------------------------

with tab_list:
    st.subheader("키워드 없이 저장된 정책 보기")
    f1, f2, f3 = st.columns([2, 1, 1])
    picked = f1.multiselect("분야", schema.CATEGORIES)
    source = f2.selectbox("출처", ["전체"] + list(saved["sources"]))
    hide_closed = f3.checkbox("마감 제외", value=False)

    listed = policy_store.list_policies(
        region=region or None, categories=picked or None, include_closed=not hide_closed,
        source=None if source == "전체" else source, policies=saved["policies"],
    )
    st.write(f"**{len(listed)}건** (사이드바 거주 지역 '{region or '전체'}' 기준)")
    rows = [{
        "정책번호": p["policy_id"], "정책명": p["title"], "출처": p["source"],
        "분야": ", ".join(p.get("category") or []), "지역": region_text(p.get("region")),
        "상태": p.get("apply_type") or "-", "요약": "있음" if p.get("summary") else "필요",
    } for p in listed]
    st.dataframe(rows, use_container_width=True, hide_index=True)

    if listed:
        chosen = st.selectbox("자세히 볼 정책", [f"{p['policy_id']} | {p['title']}" for p in listed[:500]])
        show_policy(next(p for p in listed if p["policy_id"] == chosen.split(" | ")[0]))

# ---------------------------------------------------------------
# 탭 2. 수집 갱신 실행 (수집 트리거)
# ---------------------------------------------------------------

with tab_refresh:
    st.subheader("수집 트리거 직접 실행")
    st.caption("실제 서비스에서는 매일 밤 12시(한국 시간)에 자동 실행됩니다. 여기서는 확인을 위해 직접 실행합니다.")
    fetch_youth = st.checkbox("온통청년 새로 받기 (몇 분 걸리고 API 요청이 많음 · 끄면 기존 캐시 사용)", value=False)
    if st.button("수집 갱신 실행", type="primary"):
        with st.status("수집 갱신 중입니다...", expanded=True) as box:
            result = refresh.refresh(fetch_youth=fetch_youth, on_progress=lambda p: box.write(p["message"]))
            box.update(label="갱신 완료", state="error" if result["status"] == "failed" else "complete")
        d = result["data"]
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("전체", d["saved"])
        m2.metric("새 정책", d["new"])
        m3.metric("변경", d["changed"])
        m4.metric("사라짐", d["removed"])
        m5.metric("요약 필요", d["needs_summary"])
        for name, info in d["sources"].items():
            st.write(f"- **{name}**: {info['count']}건 · 끝까지 수집 {info['complete']} · {info['note']}")
        st.info("새로 고침(F5)하면 다른 탭에 갱신된 저장소가 반영됩니다.")

# ---------------------------------------------------------------
# 탭 3. 키워드 검색 (검색 트리거 쪽 에이전트)
# ---------------------------------------------------------------

def wrap_run_tool(original, trace):
    def traced(name, args, store, state):
        result = original(name, args, store, state)
        info = result if isinstance(result, dict) else {}
        trace.append({"tool": name, "args": args, "count": info.get("count"), "error": info.get("error"),
                      "titles": [p.get("title") for p in info.get("policies", [])]})
        return result
    return traced


with tab_search:
    st.subheader("저장소에서 키워드 검색")
    col_keyword, col_button = st.columns([4, 1])
    keyword = col_keyword.text_input("검색 키워드", "자격증")
    col_button.write("")
    run = col_button.button("실행", type="primary", use_container_width=True)

    if run and keyword.strip():
        left, right = st.columns(2)
        with left:
            st.markdown("**① 키워드 검색만 (코드)**")
            plain = policy_store.search_policies(keyword, region=region or None, policies=saved["policies"])
            st.write(f"키워드 일치: **{len(plain)}건** (최대 10건)")
            for p in plain:
                st.markdown(f"- {p['title']} ({p['source']})")
        with right:
            st.markdown("**② 에이전트 관련성 판단**")
            trace, original = [], collector_agent.run_tool
            collector_agent.run_tool = wrap_run_tool(original, trace)
            try:
                with st.status("에이전트가 확인하는 중입니다...", expanded=True) as box:
                    result = collector_agent.collect(keyword, profile, on_progress=lambda p: box.write(p["message"]))
                    box.update(label="확인 완료", state="error" if result["status"] == "failed" else "complete", expanded=False)
            finally:
                collector_agent.run_tool = original
            label, icon = STATUS_LABEL.get(result["status"], (result["status"], "•"))
            st.markdown(f"### {icon} {label}")
            st.write("확인한 출처: " + (", ".join(result["searched_sources"]) or "없음"))
            st.info(result["message"] or "-")
            with st.expander("판단 과정 (도구 호출 순서)"):
                for step, item in enumerate(trace, start=1):
                    st.markdown(f"**{step}. {TOOL_NAMES.get(item['tool'], item['tool'])}** · `{json.dumps(item['args'], ensure_ascii=False)}`")
                    st.write(item["error"] or f"→ {item['count']}건")
        st.divider()
        for p in result["data"]["policies"]:
            show_policy(p)
    elif run:
        st.info("키워드 없이 보려면 '전체 정책' 탭을 이용하세요.")
