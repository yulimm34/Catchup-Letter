
import streamlit as st
from src.supabase_client import get_supabase

st.set_page_config(
    page_title="Supabase 연결 테스트",
    page_icon="🔗",
    layout="centered",
)

# 테스트 페이지에서 기존 프로젝트 사이드바 숨기기
st.html("""
<style>
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] {
    display: none !important;
}
</style>
""")

st.title("Supabase 연결 테스트")

try:
    supabase = get_supabase()

    st.success("Supabase 클라이언트 생성 성공!")

    # 앞서 생성한 profiles 테이블 조회
    response = (
        supabase.table("profiles")
        .select("user_id")
        .limit(1)
        .execute()
    )

    st.success("Supabase 서버 및 테이블 조회 성공!")
    st.write("조회 결과:", response.data)

except Exception as e:
    st.error(f"연결 오류: {e}")
