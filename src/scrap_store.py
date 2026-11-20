"""
CATCH UP - Supabase 정책 스크랩 관리

기능
----
1. Supabase 로그인 상태 확인
2. 사용자별 스크랩 정책 조회
3. 북마크 클릭 시 즉시 DB 저장
4. 북마크 해제 시 즉시 DB 삭제
5. 마이페이지와 동일한 스크랩 데이터 사용

저장 테이블
-----------
public.saved_policies

컬럼:
    user_id
    policy_id
    saved_at

기존 UI 호환 함수:
    get_user_id()
    is_logged_in()
    get_saved_ids()
    get_selected_ids()
    set_selected()
    save_selected()
    remove_saved()
"""

import logging
import streamlit as st
from src.supabase_client import get_supabase

logger = logging.getLogger(__name__)

TABLE_NAME = "saved_policies"
CACHE_KEY = "catchup_supabase_saved_cache"
ERROR_KEY = "catchup_scrap_error"


# 1. 로그인 사용자 확인
def get_user_id():
    """
    현재 Supabase 로그인 사용자의 ID를 반환한다.

    cu_logged_in:
        로그인 성공 여부

    cu_user_id:
        Supabase auth.users의 UUID

    추가로 Supabase 클라이언트에 실제
    인증 세션이 존재하는지 확인한다.
    """

    if st.session_state.get("cu_logged_in") is not True:
        return None

    user_id = st.session_state.get("cu_user_id")

    if not user_id:
        return None

    try:
        supabase = get_supabase()

        session = supabase.auth.get_session()

        if session is None or session.user is None:
            return None

        authenticated_id = str(session.user.id)

        if authenticated_id != str(user_id):
            return None

        return authenticated_id

    except Exception:
        logger.exception(
            "Supabase 로그인 세션 확인 실패"
        )
        return None


def is_logged_in():
    """현재 사용자의 로그인 여부를 반환한다."""

    return get_user_id() is not None

# 2. 스크랩 오류 및 캐시 관리
def _set_error(message):
    """
    오류 내용을 내부에 기록한다.

    북마크 클릭 시 별도의 성공 알림이나
    팝업을 표시하지 않는다.
    """

    st.session_state[ERROR_KEY] = message

    logger.error(message)


def _clear_error():
    """이전 스크랩 오류를 초기화한다."""

    st.session_state.pop(ERROR_KEY, None)


def _get_cache():
    """현재 Streamlit 세션의 조회 캐시를 반환한다."""

    if CACHE_KEY not in st.session_state:
        st.session_state[CACHE_KEY] = {}

    return st.session_state[CACHE_KEY]


def _invalidate_cache(user_id=None):
    """DB 변경 후 캐시를 삭제한다."""

    cache = _get_cache()

    if user_id is None:
        cache.clear()
    else:
        cache.pop(str(user_id), None)

# 3. Supabase 스크랩 목록 조회
def _fetch_saved_ids(user_id):
    """
    Supabase에서 특정 사용자의 스크랩 목록 조회.

    RLS 정책에 따라 로그인한 사용자의
    데이터만 조회할 수 있다.
    """

    supabase = get_supabase()

    response = (
        supabase
        .table(TABLE_NAME)
        .select("policy_id")
        .eq("user_id", user_id)
        .order("saved_at", desc=True)
        .execute()
    )

    rows = response.data

    if rows is None:
        raise RuntimeError(
            "스크랩 목록 조회 결과가 없습니다."
        )

    return [
        str(row["policy_id"])
        for row in rows
        if row.get("policy_id") is not None
    ]


def get_saved_ids():
    """
    마이페이지에 저장된 정책 ID 목록.

    최초 조회 시 Supabase에서 가져오고
    같은 Streamlit 세션에서는 캐시를 활용한다.

    스크랩 추가·삭제 시 캐시를 갱신한다.
    """

    user_id = get_user_id()

    if user_id is None:
        return []

    cache = _get_cache()

    if user_id in cache:
        return list(cache[user_id])

    try:
        saved_ids = _fetch_saved_ids(user_id)

        cache[user_id] = list(saved_ids)

        _clear_error()

        return saved_ids

    except Exception as exc:
        logger.exception(
            "스크랩 목록 조회 실패"
        )

        _set_error(
            f"스크랩 목록 조회 실패: {exc}"
        )

        return []

# 4. 검색 페이지의 북마크 선택 상태
def get_selected_ids():
    """
    검색 화면에서 선택된 스크랩 ID.

    기존에는 세션의 임시 선택 목록과
    실제 저장 목록을 분리했지만,
    이제 Supabase 저장 목록을 사용한다.

    즉, 검색 화면과 마이페이지가
    같은 스크랩 상태를 공유한다.
    """

    return get_saved_ids()

# 5. 정책 스크랩 추가
def _insert_saved_policy(user_id, policy_id):
    """Supabase에 스크랩 정책 1건을 저장한다."""

    supabase = get_supabase()

    response = (
        supabase
        .table(TABLE_NAME)
        .insert({
            "user_id": user_id,
            "policy_id": policy_id,
        })
        .execute()
    )

    if not response.data:
        raise RuntimeError(
            "스크랩 저장 결과를 확인하지 못했습니다."
        )

    return True

# 6. 정책 스크랩 삭제
def _delete_saved_policy(user_id, policy_id):
    """Supabase에서 스크랩 정책 1건을 삭제한다."""

    supabase = get_supabase()

    (
        supabase
        .table(TABLE_NAME)
        .delete()
        .eq("user_id", user_id)
        .eq("policy_id", policy_id)
        .execute()
    )

    return True

# 7. 검색 페이지 스크랩 클릭
def set_selected(policy_id, selected):
    """
    기존 정책 카드에서 호출하는 함수.

    selected=True:
        Supabase에 즉시 스크랩 저장

    selected=False:
        Supabase에서 즉시 스크랩 삭제

    성공 시 True, 실패 시 False 반환.
    """

    user_id = get_user_id()

    if user_id is None:
        return False

    if policy_id is None:
        return False

    policy_id = str(policy_id).strip()

    if not policy_id:
        return False

    try:
        # 이미 스크랩된 항목인지 확인
        saved_ids = set(get_saved_ids())

        if ERROR_KEY in st.session_state:
            return False

        if selected:
            if policy_id not in saved_ids:
                _insert_saved_policy(
                    user_id,
                    policy_id,
                )

        else:
            if policy_id in saved_ids:
                _delete_saved_policy(
                    user_id,
                    policy_id,
                )

        # DB 변경 후 목록 다시 조회
        _invalidate_cache(user_id)

        _clear_error()

        return True

    except Exception as exc:
        logger.exception(
            "정책 스크랩 변경 실패"
        )

        _set_error(
            f"정책 스크랩 변경 실패: {exc}"
        )

        _invalidate_cache(user_id)

        return False

# 8. 기존 하단 저장 버튼 호환
def save_selected():
    """
    기존 UI의 '모아보기' 및 저장 버튼 호환 함수.

    이제 스크랩은 set_selected() 호출 즉시
    Supabase에 저장되므로 중복 저장하지 않는다.

    기존 페이지에서 이 함수를 호출해도
    오류가 발생하지 않도록 유지한다.
    """

    user_id = get_user_id()

    if user_id is None:
        return False

    if ERROR_KEY in st.session_state:
        return False

    return True

# 9. 마이페이지에서 스크랩 해제
def remove_saved(policy_id):
    """
    마이페이지에서 스크랩을 삭제한다.

    검색 페이지와 마이페이지가 같은 DB를
    사용하므로 두 화면에 모두 반영된다.
    """

    return set_selected(
        policy_id,
        selected=False,
    )

# 10. 스크랩 개수 조회
def get_saved_count():
    """현재 로그인 사용자의 스크랩 개수."""

    return len(get_saved_ids())

# 11. 최신 DB 내용으로 다시 조회
def refresh_saved_ids():
    """
    현재 사용자 스크랩 캐시를 초기화하고
    Supabase에서 다시 조회한다.

    다른 브라우저에서 스크랩을 변경했을 때
    최신 상태를 불러오는 데 사용할 수 있다.
    """

    user_id = get_user_id()

    if user_id is None:
        return []

    _invalidate_cache(user_id)

    return get_saved_ids()
