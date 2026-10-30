# SQLite에 저장된 정책 데이터를 확인하는 Streamlit 화면
import pandas as pd
import streamlit as st

from src.database import count_policies, get_policies

# 페이지 제목
st.title("📚 청년정책 데이터 관리")

st.caption(
    "Catch-Up Letter에서 사용할 청년지원정책 "
    "데이터의 저장 상태를 확인합니다."
)

# 데이터베이스 조회
total = count_policies()
policies = get_policies()

# 등록 현황 표시
st.metric(
    label="등록된 청년정책",
    value=f"{total}건"
)

st.divider()

st.subheader("정책 데이터 목록")

# 등록된 데이터가 없는 경우
if not policies:

    st.info(
        "현재 등록된 정책이 없습니다. "
        "다음 단계에서 공식 청년정책 데이터를 수집합니다."
    )

# 데이터가 있는 경우
else:

    # 리스트를 DataFrame으로 변환
    df = pd.DataFrame(policies)

    # 정책 목록 표시
    st.dataframe(
        df,
        hide_index=True,
        width="stretch"
    )

st.divider()

st.caption(
    "정책의 실제 신청 자격은 공식 모집공고를 "
    "기준으로 추가 검증해야 합니다."
)
