
import streamlit as st

# 페이지 기본 설정
st.set_page_config(
    page_title="Catch-Up Letter",
    page_icon="💌",
    layout="wide"
)

# 메인 화면
st.title("💌 Catch-Up Letter")
st.subheader("나에게 딱 맞는 청년정책을 찾아주는 AI 소식지")

st.write(
    "Catch-Up Letter는 사용자의 조건에 맞는 청년정책을 찾아 "
    "AI가 핵심 정보를 요약하고, 승인 후 이메일로 전달하는 서비스입니다."
)

st.divider()

st.subheader("주요 서비스")

st.markdown("""
**1. 맞춤형 청년정책 추천**

지역, 나이, 관심 분야를 기준으로 정책 후보를 선별합니다.

**2. AI 기반 정책 요약**

공식 정책 공고를 바탕으로 지원 대상, 혜택, 신청 기간을 요약합니다.

**3. AI 소식지 생성**

추천된 정책을 읽기 쉬운 뉴스레터 형태로 구성합니다.

**4. 이메일 발송**

사용자가 소식지를 확인하고 승인하면 이메일로 발송합니다.
""")
