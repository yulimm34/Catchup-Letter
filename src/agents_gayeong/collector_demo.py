"""수집+정제 에이전트 테스트 화면 (담당: 이가영)

유림님 앱(app.py, pages/)과 별개로 실행하는 확인용 화면입니다.

실행 (프로젝트 최상위 폴더에서):
  python -m streamlit run src/agents_gayeong/collector_demo.py
종료: 터미널에서 Ctrl + C
"""

import json
import os
import sys

# streamlit 으로 실행해도 'src' 를 불러올 수 있도록 프로젝트 최상위 폴더를 경로에 추가
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import streamlit as st

from src.agents_gayeong import collector_agent, youth_source

st.set_page_config(page_title="수집 에이전트 테스트", page_icon="🔎", layout="wide")

STATUS_LABEL = {
    "success": ("정책을 찾았습니다", "✅"),
    "insufficient_results": ("맞는 정책을 찾지 못했습니다", "⚠️"),
    "failed": ("오류가 발생했습니다", "❌"),
}
TOOL_NAMES = {
    "search_youth_policies": "온통청년 검색",
    "search_eunpyeong_policies": "은평구청 추가 탐색",
}
FIELD_LABELS = {
    "title": "정책명", "source_url": "원문 링크", "region": "지역",
    "age_min": "최소 나이", "age_max": "최대 나이", "marital": "혼인 조건",
    "apply_type": "신청 유형", "apply_start": "신청 시작일", "apply_end": "신청 마감일",
    "income": "소득 조건", "raw_text": "원문", "employment": "취업 상태",
    "details.상세내용": "상세내용", "details.신청방법": "신청방법", "details.제출서류": "제출서류",
    "details.유의사항": "유의사항", "details.문의처": "문의처",
}


def wrap_run_tool(original, trace):
    """에이전트가 어떤 도구를 어떤 순서로 불렀는지 기록한다. (collector_agent.py 는 수정하지 않음)"""
    def traced(name, args, store, state):
        result = original(name, args, store, state)
        info = result if isinstance(result, dict) else {}
        trace.append({
            "tool": name,
            "args": args,
            "count": info.get("count"),
            "error": info.get("error"),
            "titles": [p.get("title") for p in info.get("policies", [])],
        })
        return result
    return traced


def region_text(region):
    if not region:
        return "확인 필요"
    if len(region) > 5:
        return f"{len(region)}개 지역 (광역·전국)"
    return ", ".join(region)


def age_text(policy):
    low, high = policy.get("age_min"), policy.get("age_max")
    if low is None and high is None:
        return "확인 필요"
    return f"{low if low is not None else '?'} ~ {high if high is not None else '?'}세"


# ---------------------------------------------------------------
# 입력
# ---------------------------------------------------------------

with st.sidebar:
    st.header("사용자 프로필")
    region = st.text_input("거주 지역", "서울특별시 은평구")
    age = st.number_input("나이", min_value=15, max_value=50, value=28)
    marital = st.selectbox("혼인 여부", ["미혼", "기혼"])
    employment = st.selectbox("취업 상태", ["미취업", "재직", "자영업"])
    income = st.number_input("연소득(만원)", min_value=0, max_value=20000, value=0, step=100)
    st.caption("기본값: 대표 페르소나 이하영")

st.title("🔎 수집+정제 에이전트 테스트")
st.caption("온통청년 검색 → (관련 정책이 없으면) 은평구청 추가 탐색 → 관련 정책 선택·정제")

col_keyword, col_button = st.columns([4, 1])
keyword = col_keyword.text_input("검색 키워드", "자격증")
col_button.write("")
run = col_button.button("실행", type="primary", use_container_width=True)

if not run:
    st.info("키워드를 입력하고 **실행**을 누르세요. 예: 자격증, 이력서 사진, 월세")
    st.stop()

profile = {
    "region": region, "age": age, "marital": marital,
    "employment": employment, "income": income,
}

# ---------------------------------------------------------------
# ① 키워드 검색만 vs ② 에이전트 판단
# ---------------------------------------------------------------

left, right = st.columns(2)

with left:
    st.subheader("① 키워드 검색만 (코드)")
    st.caption("온통청년 데이터에서 키워드가 들어간 정책을 그대로 나열")
    try:
        plain = youth_source.search(keyword, region)
        st.write(f"키워드 일치: **{len(plain)}건** (최대 10건 표시)")
        if plain:
            for policy in plain:
                st.markdown(f"- {policy['title']}")
        else:
            st.info("일치하는 정책 없음")
    except Exception as error:
        st.error(f"검색 오류: {error}")

with right:
    st.subheader("② 수집 에이전트 판단")
    st.caption("관련성을 판단하고, 부족하면 다른 출처를 스스로 탐색")
    trace = []
    original_run_tool = collector_agent.run_tool
    collector_agent.run_tool = wrap_run_tool(original_run_tool, trace)
    try:
        with st.status("에이전트가 출처를 확인하는 중입니다...", expanded=True) as progress_box:
            def show_progress(progress):
                progress_box.write(progress["message"])   # 에이전트가 보낸 진행 문구를 그대로 표시
            result = collector_agent.collect(keyword, profile, on_progress=show_progress)
            done_state = "error" if result["status"] == "failed" else "complete"
            progress_box.update(label="확인 완료", state=done_state, expanded=False)
    finally:
        collector_agent.run_tool = original_run_tool

    label, icon = STATUS_LABEL.get(result["status"], (result["status"], "•"))
    st.markdown(f"### {icon} {label}")
    st.write("확인한 출처: " + (", ".join(result["searched_sources"]) or "없음"))
    if result["data"]["not_found_sources"]:
        st.caption("정책을 찾지 못한 출처: " + ", ".join(result["data"]["not_found_sources"]))
    st.info(result["message"] or "-")

    with st.expander("에이전트 판단 과정 (도구 호출 순서)", expanded=True):
        if not trace:
            st.write("도구 호출 없음")
        for step, item in enumerate(trace, start=1):
            name = TOOL_NAMES.get(item["tool"], item["tool"])
            st.markdown(f"**{step}. {name}** · 입력 `{json.dumps(item['args'], ensure_ascii=False)}`")
            if item["error"]:
                st.warning(item["error"])
            else:
                st.write(f"→ {item['count']}건 가져옴")
                for title in item["titles"]:
                    st.markdown(f"  - {title}")

# ---------------------------------------------------------------
# ③ 정제 결과
# ---------------------------------------------------------------

st.divider()
policies = result["data"]["policies"]
st.subheader(f"③ 정제 결과 · 에이전트가 고른 정책 {len(policies)}건")
st.caption("합의한 20개 컬럼 형식 그대로의 최종 출력입니다.")

if not policies:
    st.write("고른 정책이 없습니다.")

for policy in policies:
    with st.container(border=True):
        st.markdown(f"#### {policy['title']}")
        status_badge = "🔴 마감" if policy.get("apply_type") == "마감" else f"🟢 {policy.get('apply_type') or '신청 유형 확인 필요'}"
        st.write(f"**출처** {policy['source']}   ·   **상태** {status_badge}")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("나이", age_text(policy))
        c2.metric("지역", region_text(policy.get("region")))
        c3.metric("혼인 조건", policy.get("marital") or "확인 필요")
        c4.metric("분야", ", ".join(policy.get("category") or []) or "-")

        st.write("**취업 상태** " + (" / ".join(policy["employment"]) if policy.get("employment") else "확인 필요"))
        if policy.get("apply_start") or policy.get("apply_end"):
            st.write(f"**신청 기간** {policy.get('apply_start') or '?'} ~ {policy.get('apply_end') or '?'}")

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

st.download_button(
    "결과 JSON 저장",
    data=json.dumps({"keyword": keyword, "profile": profile, "trace": trace, "result": result},
                    ensure_ascii=False, indent=2),
    file_name=f"collector_demo_{keyword}.json",
    mime="application/json",
)
