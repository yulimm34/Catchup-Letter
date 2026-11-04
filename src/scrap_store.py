
"""
Catch-Up Letter 스크랩 관리

로그인 상태:
    authenticated = True
    user_id 또는 user_profile["email"] 필요

현재는 Streamlit 세션에서 관리한다.
실제 계정별 영구 저장은 DB 연동이 필요하다.
"""

import streamlit as st


def get_user_id():
    """현재 로그인 사용자의 식별자."""

    if st.session_state.get("authenticated") is not True:
        return None

    profile = st.session_state.get("user_profile") or {}

    if not isinstance(profile, dict):
        profile = {}

    for value in (
        st.session_state.get("user_id"),
        profile.get("user_id"),
        profile.get("email"),
        st.session_state.get("user_email"),
    ):
        if value is not None and str(value).strip():
            return str(value).strip()

    return None


def is_logged_in():
    return get_user_id() is not None


def _get_store(name):
    """사용자별 세션 저장소."""

    if name not in st.session_state:
        st.session_state[name] = {}

    return st.session_state[name]


def get_saved_ids():
    """마이페이지에 저장된 정책 ID."""

    user = get_user_id()

    if user is None:
        return []

    store = _get_store("catchup_saved_policies")

    return list(store.get(user, []))


def get_selected_ids():
    """현재 검색 화면에서 스크랩 선택한 ID."""

    user = get_user_id()

    if user is None:
        return []

    store = _get_store("catchup_selected_policies")

    if user not in store:
        store[user] = list(get_saved_ids())

    return list(store[user])


def set_selected(policy_id, selected):
    """카드에서 정책 스크랩 선택/해제."""

    user = get_user_id()

    if user is None:
        return False

    policy_id = str(policy_id)

    store = _get_store("catchup_selected_policies")
    values = set(get_selected_ids())

    if selected:
        values.add(policy_id)
    else:
        values.discard(policy_id)

    store[user] = sorted(values)

    return True


def save_selected():
    """
    하단 모아보기 버튼 클릭 시
    선택한 정책들을 저장한다.
    """

    user = get_user_id()

    if user is None:
        return False

    selected = get_selected_ids()

    saved_store = _get_store("catchup_saved_policies")
    saved_store[user] = list(selected)

    return True


def remove_saved(policy_id):
    """마이페이지에서 스크랩 해제."""

    user = get_user_id()

    if user is None:
        return False

    policy_id = str(policy_id)

    saved_store = _get_store("catchup_saved_policies")
    selected_store = _get_store("catchup_selected_policies")

    saved = set(get_saved_ids())
    selected = set(get_selected_ids())

    saved.discard(policy_id)
    selected.discard(policy_id)

    saved_store[user] = sorted(saved)
    selected_store[user] = sorted(selected)

    return True
