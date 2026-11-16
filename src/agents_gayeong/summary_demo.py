"""요약 에이전트 미리보기 · 정책 카드 + AI 요약 롤다운 (담당: 이가영)

유림님 화면 구성을 따라 만든 시연용 화면 (서비스 화면 아님)
  카드: 상태 배지 · 분야 · 제목 · 한 줄 요약 · 신청기간(언제까지) · [AI 요약] [원문]
  AI 요약: 카드 칸 안에서 펼침, 한 번에 하나만 열림, 높이 고정 + 안에서 스크롤
           지원내용(대상·내용) + 지원자격(연령·혼인여부·거주지역·소득·취업상태)

실행 (프로젝트 최상위 폴더에서):
  python -m streamlit run src/agents_gayeong/summary_demo.py
"""

import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from dotenv import load_dotenv

load_dotenv()

import streamlit as st

from src.agents_gayeong import policy_store, schema, summary_agent as sa

st.set_page_config(page_title="청년정책 · AI 요약 미리보기", page_icon="📄", layout="wide")

PAGE_SIZE = 12

st.session_state.setdefault("open_id", None)
st.session_state.setdefault("shown", PAGE_SIZE)


def toggle(policy_id):
    st.session_state.open_id = None if st.session_state.open_id == policy_id else policy_id


# ---------------------------------------------------------------
# 사이드바: 검색 조건 · 한 줄 요약 만들기(시험용)
# ---------------------------------------------------------------

with st.sidebar:
    st.header("검색 조건")
    region = st.text_input("거주 지역 (비우면 전체)", "")
    keyword = st.text_input("키워드", "")
    picked = st.multiselect("분야", schema.CATEGORIES)
    panel_height = st.slider("AI 요약 높이(px)", 240, 600, 360, step=20)
    st.divider()
    st.subheader("한 줄 요약 만들기")
    st.caption("실제로는 매일 00:00 수집 직후 오케스트레이터가 전체를 실행해요. 여기서는 시험용으로 앞 N건만.")
    count = st.number_input("몇 건", min_value=1, max_value=2000, value=12)
    if st.button("한 줄 요약 실행"):
        with st.status("한 줄 요약을 만드는 중입니다...", expanded=True) as box:
            result = sa.summarize_one_liners(limit=int(count), on_progress=lambda p: box.write(p["message"]))
            box.update(label=result["message"], state="error" if result["status"] == "failed" else "complete")
    st.caption(f"저장 위치: {policy_store.location()}")

# ---------------------------------------------------------------
# 목록
# ---------------------------------------------------------------

st.title("청년정책 통합검색")
policies = policy_store.list_policies(region=region or None, categories=picked or None)
if keyword:
    policies = policy_store.search_policies(keyword, region=region or None, limit=None, policies=policies)
st.write(f"총 **{len(policies)}**개 정책정보가 있습니다.")
if not policies:
    st.stop()
visible = policies[:st.session_state.shown]


def render_detail(policy):
    with st.container(height=panel_height, border=True):
        with st.spinner("AI가 요약하는 중입니다..."):
            result = sa.summarize_detail(policy["policy_id"])
        s = result["data"]["summary"] or {}
        status = result["data"]["panel_status"]
        if status == sa.FAILED:
            st.warning(sa.FAILED_TEXT)
        elif status == sa.PARTIAL:
            st.caption("ⓘ 일부 항목은 원문에서 확인되지 않았어요.")
        st.markdown("**지원내용**")
        for name in sa.DETAIL_ITEMS:
            st.markdown(f"- **{name}** {(s.get('지원내용') or {}).get(name, '-')}")
        st.markdown("**지원자격**")
        for name in sa.QUALIFICATION_ITEMS:
            st.markdown(f"- **{name}** {(s.get('지원자격') or {}).get(name, '-')}")
        st.caption("저장된 요약" if result["data"]["reused"] else "방금 만든 요약")


for start in range(0, len(visible), 3):
    cols = st.columns(3)
    for col, policy in zip(cols, visible[start:start + 3]):
        card = sa.card_view(policy)
        with col.container(border=True):
            color = card["badge_color"]
            badge_html = (f'<span style="background:{color}1F;color:{color};border:1px solid {color};'
                          f'border-radius:999px;padding:2px 10px;font-weight:700;font-size:0.85rem">{card["badge"]}</span>')
            st.markdown(badge_html + "&nbsp; " + " ".join(f"`{c}`" for c in card["category"]),
                        unsafe_allow_html=True)
            st.markdown(f"**{card['title']}**")
            st.caption(card["한줄요약"])
            st.markdown(f"**신청기간** {card['신청기간']}")
            is_open = st.session_state.open_id == card["policy_id"]
            b1, b2 = st.columns(2)
            b1.button("AI 요약 ▲" if is_open else "AI 요약", key=f"ai_{card['policy_id']}",
                      use_container_width=True, type="primary" if is_open else "secondary",
                      on_click=toggle, args=(card["policy_id"],))
            if (card["source_url"] or "").startswith("http"):
                b2.link_button("원문", card["source_url"], use_container_width=True)
            if is_open:
                render_detail(policy)

if st.session_state.shown < len(policies):
    if st.button("더 많은 정책 보기 ↓", use_container_width=True):
        st.session_state.shown += PAGE_SIZE
        st.rerun()
st.caption(f"총 {len(policies)}건 중 {len(visible)}건 표시")
