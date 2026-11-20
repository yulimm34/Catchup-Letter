
import streamlit as st
from supabase import create_client, Client


def get_supabase() -> Client:
    # 사용자별 세션에 별도의 클라이언트를 보관
    if "supabase_client" not in st.session_state:
        url = st.secrets["supabase"]["url"]
        key = st.secrets["supabase"]["key"]

        st.session_state["supabase_client"] = create_client(
            url,
            key
        )

    return st.session_state["supabase_client"]
