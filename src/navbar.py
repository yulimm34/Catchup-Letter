import base64
import streamlit as st

# 1. SVG 아이콘 변환
def svg_uri(svg):
    encoded = base64.b64encode(
        svg.encode("utf-8")
    ).decode("ascii")

    return f"data:image/svg+xml;base64,{encoded}"


KAKAO_ICON = svg_uri("""
<svg xmlns="http://www.w3.org/2000/svg"
viewBox="0 0 24 24">
<path fill="#242424"
d="M12 3C6.48 3 2 6.5 2 10.82
c0 2.77 1.83 5.2 4.59 6.58L5.7 21
l4.46-2.4c.6.09 1.22.14 1.84.14
5.52 0 10-3.5 10-7.82C22 6.5 17.52 3 12 3Z"/>
</svg>
""")

GOOGLE_ICON = svg_uri("""
<svg xmlns="http://www.w3.org/2000/svg"
viewBox="0 0 48 48">
<path fill="#EA4335"
d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6
l6.85-6.85C35.9 2.38 30.47 0 24 0
14.62 0 6.51 5.38 2.56 13.22l7.98 6.19
C12.43 13.72 17.74 9.5 24 9.5Z"/>
<path fill="#4285F4"
d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55
H24v9.02h12.94c-.58 2.96-2.25 5.48-4.76
7.18l7.73 6C44.42 38.03 46.98 31.88
46.98 24.55Z"/>
<path fill="#FBBC05"
d="M10.53 28.59A14.41 14.41 0 0 1 9.75 24
c0-1.59.27-3.13.76-4.59l-7.98-6.2
A23.88 23.88 0 0 0 0 24
c0 3.87.93 7.51 2.56 10.78Z"/>
<path fill="#34A853"
d="M24 48c6.48 0 11.93-2.13 15.91-5.8
l-7.73-6c-2.15 1.45-4.92 2.3-8.18 2.3
-6.26 0-11.57-4.22-13.47-9.91l-7.98
6.19C6.51 42.62 14.62 48 24 48Z"/>
</svg>
""")

APPLE_ICON = svg_uri("""
<svg xmlns="http://www.w3.org/2000/svg"
viewBox="0 0 24 24">
<path fill="#111111"
d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47
-1.34.03-1.77-.79-3.29-.79-1.53 0-2.01
.77-3.29.82-1.32.05-2.32-1.33-3.16-2.56
-1.72-2.5-3.03-7.08-1.27-10.15.87-1.52
2.43-2.48 4.12-2.5 1.28-.03 2.49.87
3.29.87.8 0 2.3-1.08 3.88-.92.66.03
2.52.27 3.71 2.01-.1.06-2.22 1.29-2.2
3.85.03 3.06 2.68 4.08 2.71 4.09
-.02.07-.42 1.46-1.45 2.81ZM13.03
4.94c.73-.83 1.24-1.98 1.1-3.14
-1.05.04-2.33.7-3.09 1.57-.68.77
-1.28 1.94-1.12 3.07 1.17.09
2.36-.59 3.11-1.5Z"/>
</svg>
""")

EMAIL_ICON = svg_uri("""
<svg xmlns="http://www.w3.org/2000/svg"
viewBox="0 0 24 24">
<rect x="2.5" y="5" width="19" height="14"
rx="2" fill="none" stroke="#888888"
stroke-width="1.8"/>
<path d="M3.5 7L12 13.7L20.5 7"
fill="none" stroke="#888888"
stroke-width="1.8"/>
</svg>
""")


# 2. 상단바 CSS
NAV_CSS = """
<style>

/* Streamlit 기본 사이드바 숨김 */
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"],
[data-testid="stHeader"],
[data-testid="stDecoration"] {
    display: none !important;
}

/* 상단바 전체 */

.st-key-catchup_unified_nav {
    position: relative !important;
    z-index: 100 !important;

    width: 100% !important;
    min-height: 66px !important;

    background: #FAF9F6 !important;
    border-bottom: 1px solid #ECEAE7 !important;

    padding: 10px 4px !important;
    margin-bottom: 22px !important;

    visibility: visible !important;
    opacity: 1 !important;
}

.st-key-catchup_unified_nav
[data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 9px !important;
}

/* 빨간 CATCH UP 로고 */

.st-key-catchup_nav_logo button {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;

    padding: 0 !important;
    min-height: 43px !important;

    justify-content: flex-start !important;
}

.st-key-catchup_nav_logo button p,
.st-key-catchup_nav_logo button span {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    font-size: 26px !important;
    font-weight: 950 !important;

    font-style: italic !important;
    letter-spacing: -1.6px !important;
    white-space: nowrap !important;
}

/* 메뉴 버튼 공통 */

.st-key-catchup_nav_intro button,
.st-key-catchup_nav_policy button,
.st-key-catchup_nav_faq button {

    position: relative !important;

    min-height: 43px !important;
    width: 100% !important;

    padding: 9px 5px !important;

    background: transparent !important;
    background-color: transparent !important;

    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;

    color: #262626 !important;
    -webkit-text-fill-color: #262626 !important;

    transition: color .16s ease !important;
}

/* 메뉴 텍스트 */
.st-key-catchup_nav_intro button p,
.st-key-catchup_nav_policy button p,
.st-key-catchup_nav_faq button p {

    color: #262626 !important;
    -webkit-text-fill-color: #262626 !important;

    font-size: 14px !important;
    font-weight: 750 !important;

    white-space: nowrap !important;
}

/* 밑줄 기본 상태: 보이지 않음 */

.st-key-catchup_nav_intro button::after,
.st-key-catchup_nav_policy button::after,
.st-key-catchup_nav_faq button::after {

    content: "" !important;

    position: absolute !important;

    left: 5px !important;
    right: 5px !important;
    bottom: 2px !important;

    height: 2px !important;

    background: #E92825 !important;

    transform: scaleX(0);
    transform-origin: center;

    transition: transform .18s ease !important;
}

/* 마우스를 올렸을 때 */

.st-key-catchup_nav_intro button:hover,
.st-key-catchup_nav_policy button:hover,
.st-key-catchup_nav_faq button:hover {

    background: transparent !important;
    border: none !important;

    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.st-key-catchup_nav_intro button:hover p,
.st-key-catchup_nav_policy button:hover p,
.st-key-catchup_nav_faq button:hover p {

    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.st-key-catchup_nav_intro button:hover::after,
.st-key-catchup_nav_policy button:hover::after,
.st-key-catchup_nav_faq button:hover::after {
    transform: scaleX(1);
}

/* 클릭한 메뉴: primary 상태로 유지 */

.st-key-catchup_nav_intro button[kind="primary"],
.st-key-catchup_nav_policy button[kind="primary"],
.st-key-catchup_nav_faq button[kind="primary"] {

    background: transparent !important;
    border: none !important;
    box-shadow: none !important;

    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.st-key-catchup_nav_intro button[kind="primary"] p,
.st-key-catchup_nav_policy button[kind="primary"] p,
.st-key-catchup_nav_faq button[kind="primary"] p {

    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.st-key-catchup_nav_intro button[kind="primary"]::after,
.st-key-catchup_nav_policy button[kind="primary"]::after,
.st-key-catchup_nav_faq button[kind="primary"]::after {
    transform: scaleX(1);
}

/* 버튼 클릭 중 효과 */
.st-key-catchup_nav_intro button:active,
.st-key-catchup_nav_policy button:active,
.st-key-catchup_nav_faq button:active {
    background: transparent !important;
}

/* 메뉴 사이 구분선 */

.catchup-nav-divider {
    color: #BDBDBD;
    font-size: 17px;
    text-align: center;
}

/* 달 모양 */

.catchup-nav-moon {
    text-align: center;
    color: #777777;
    font-size: 23px;
    line-height: 38px;
}

/* 로그인 버튼 */

.st-key-catchup_unified_login button {
    min-height: 37px !important;

    background: #FFFFFF !important;

    border: 1px solid #DCDCDC !important;
    border-radius: 99px !important;

    box-shadow: none !important;
}

.st-key-catchup_unified_login button p {
    color: #262626 !important;
    -webkit-text-fill-color: #262626 !important;

    font-size: 13px !important;
    font-weight: 700 !important;
}

.st-key-catchup_unified_login button:hover {
    background: #FFF1F1 !important;
    border-color: #E92825 !important;
}

.st-key-catchup_unified_login button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

/* 모바일 */

@media(max-width:768px) {

    .st-key-catchup_unified_nav {
        overflow-x: auto !important;
        padding: 8px 0 !important;
    }

    .st-key-catchup_nav_logo button p {
        font-size: 18px !important;
    }

    .st-key-catchup_nav_intro button p,
    .st-key-catchup_nav_policy button p,
    .st-key-catchup_nav_faq button p {
        font-size: 11px !important;
    }
}

</style>
"""

# 3. 로그인 팝업 스타일
LOGIN_CSS = """
<style>

/* 팝업 배경 */
[data-testid="stDialog"] [role="dialog"] {
    background: #FFFFFF !important;
    border-radius: 18px !important;
}

/* 팝업 상단 */
.catchup-login-brand {
    text-align: center;
    padding: 18px 0 28px;
}

.catchup-login-title {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    font-size: 42px !important;
    font-weight: 900 !important;

    letter-spacing: -1.5px;
    margin-bottom: 15px;
}

.catchup-login-subtitle {
    color: #777777 !important;
    -webkit-text-fill-color: #777777 !important;

    font-size: 21px;
    text-align: center;
}

/* 로그인 버튼 기본 흰색 */
.st-key-cl_login_kakao button,
.st-key-cl_login_google button,
.st-key-cl_login_apple button,
.st-key-cl_login_email button {

    position: relative !important;

    width: 100% !important;
    min-height: 58px !important;

    background: #FFFFFF !important;
    background-color: #FFFFFF !important;

    border: 1px solid #B7B7B7 !important;
    border-radius: 12px !important;

    box-shadow: none !important;
}

/* 버튼 글자 */
.st-key-cl_login_kakao button p,
.st-key-cl_login_google button p,
.st-key-cl_login_apple button p,
.st-key-cl_login_email button p {

    color: #262626 !important;
    -webkit-text-fill-color: #262626 !important;

    font-size: 16px !important;
    font-weight: 750 !important;
}

/* 마우스 hover 시 빨간색 */
.st-key-cl_login_kakao button:hover,
.st-key-cl_login_google button:hover,
.st-key-cl_login_apple button:hover,
.st-key-cl_login_email button:hover {

    background: #E92825 !important;
    background-color: #E92825 !important;

    border-color: #E92825 !important;
}

.st-key-cl_login_kakao button:hover p,
.st-key-cl_login_google button:hover p,
.st-key-cl_login_apple button:hover p,
.st-key-cl_login_email button:hover p {

    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* 로그인 버튼 아이콘 */
.st-key-cl_login_kakao button::before,
.st-key-cl_login_google button::before,
.st-key-cl_login_apple button::before,
.st-key-cl_login_email button::before {

    content: "" !important;

    position: absolute !important;
    left: 12% !important;

    width: 25px !important;
    height: 25px !important;

    background-repeat: no-repeat !important;
    background-position: center !important;
    background-size: contain !important;
}

.st-key-cl_login_kakao button::before {
    background-image: url("__KAKAO__") !important;
}

.st-key-cl_login_google button::before {
    background-image: url("__GOOGLE__") !important;
}

.st-key-cl_login_apple button::before {
    background-image: url("__APPLE__") !important;
}

.st-key-cl_login_email button::before {
    background-image: url("__EMAIL__") !important;
}

.st-key-cl_login_kakao button:hover::before,
.st-key-cl_login_google button:hover::before,
.st-key-cl_login_apple button:hover::before,
.st-key-cl_login_email button:hover::before {
    filter: brightness(0) invert(1);
}

/* 회원가입 / 계정 찾기 */
.st-key-cl_footer_signup button,
.st-key-cl_footer_find button {

    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;

    box-shadow: none !important;
    min-height: 34px !important;
    padding: 0 !important;
}

.st-key-cl_footer_signup button:hover,
.st-key-cl_footer_find button:hover {
    background: transparent !important;
    border: none !important;
}

.st-key-cl_footer_signup button p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    text-decoration: underline !important;
    text-underline-offset: 4px;

    font-size: 15px !important;
    font-weight: 700 !important;
}

.st-key-cl_footer_find button p {
    color: #777777 !important;
    -webkit-text-fill-color: #777777 !important;

    text-decoration: underline !important;
    text-underline-offset: 4px;

    font-size: 15px !important;
}

.catchup-login-divider {
    color: #AAAAAA;
    text-align: center;
}

/* 이메일 로그인 제출 */
.st-key-cl_email_submit button {
    min-height: 48px !important;

    background: #E92825 !important;
    border: 1px solid #E92825 !important;
    border-radius: 9px !important;
}

.st-key-cl_email_submit button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

</style>
"""


LOGIN_CSS = (
    LOGIN_CSS
    .replace("__KAKAO__", KAKAO_ICON)
    .replace("__GOOGLE__", GOOGLE_ICON)
    .replace("__APPLE__", APPLE_ICON)
    .replace("__EMAIL__", EMAIL_ICON)
)

# 4. 로그인 팝업
@st.dialog(" ", width="small")
def login_dialog():

    st.html("""
    <div class="catchup-login-brand">
        <div class="catchup-login-title">
            CATCH UP
        </div>

        <div class="catchup-login-subtitle">
            가장 쉬운 뉴스 브리핑
        </div>
    </div>
    """)

    if "login_view" not in st.session_state:
        st.session_state["login_view"] = "select"

    if st.session_state["login_view"] == "select":

        with st.container(key="cl_login_kakao"):

            if st.button(
                "카카오로 3초 만에 시작하기",
                key="cl_btn_kakao",
                use_container_width=True,
            ):
                st.info(
                    "카카오 로그인은 연동 준비 중입니다."
                )

        with st.container(key="cl_login_google"):

            if st.button(
                "Google로 로그인",
                key="cl_btn_google",
                use_container_width=True,
            ):
                st.info(
                    "Google 로그인은 연동 준비 중입니다."
                )

        with st.container(key="cl_login_apple"):

            if st.button(
                "Apple로 로그인",
                key="cl_btn_apple",
                use_container_width=True,
            ):
                st.info(
                    "Apple 로그인은 연동 준비 중입니다."
                )

        with st.container(key="cl_login_email"):

            if st.button(
                "이메일로 로그인",
                key="cl_btn_email",
                use_container_width=True,
            ):
                st.session_state["login_view"] = "email"
                st.rerun(scope="fragment")

        st.markdown("")

        (
            space1,
            signup_col,
            divider_col,
            find_col,
            space2,
        ) = st.columns(
            [0.35, 1.3, 0.18, 1.8, 0.35],
            gap="small",
            vertical_alignment="center",
        )

        with signup_col:

            with st.container(
                key="cl_footer_signup"
            ):

                if st.button(
                    "회원가입",
                    key="cl_signup",
                    use_container_width=True,
                ):
                    st.switch_page(
                        "pages/5_회원가입.py"
                    )

        with divider_col:

            st.html(
                '<div class="catchup-login-divider">|</div>'
            )

        with find_col:

            with st.container(
                key="cl_footer_find"
            ):

                if st.button(
                    "계정/비밀번호 찾기",
                    key="cl_find",
                    use_container_width=True,
                ):
                    st.info(
                        "계정/비밀번호 찾기 기능은 준비 중입니다."
                    )

    else:

        st.markdown("### 이메일로 로그인")

        st.text_input(
            "이메일",
            key="cl_email_input",
            placeholder="example@email.com",
        )

        st.text_input(
            "비밀번호",
            key="cl_password_input",
            type="password",
            placeholder="비밀번호를 입력해 주세요.",
        )

        with st.container(key="cl_email_submit"):

            if st.button(
                "로그인",
                key="cl_email_submit_btn",
                use_container_width=True,
            ):
                st.warning(
                    "실제 이메일 로그인 인증은 "
                    "아직 연결되지 않았습니다."
                )

        if st.button(
            "← 다른 로그인 방식",
            key="cl_back",
            use_container_width=True,
        ):
            st.session_state["login_view"] = "select"
            st.rerun(scope="fragment")


# 5. 상단 메뉴 클릭 함수
def set_nav_active(menu_name):
    """
    사용자가 마지막으로 클릭한 메뉴 저장.
    """

    st.session_state["catchup_active_nav"] = menu_name


def render_nav_button(
    label,
    menu_name,
    destination,
    container_key,
    button_key,
):
    """
    메뉴를 클릭하면 선택 상태를 저장하고
    지정한 페이지로 이동한다.

    선택한 메뉴는 primary 스타일로 표시한다.
    """

    is_active = (
        st.session_state.get("catchup_active_nav")
        == menu_name
    )

    with st.container(key=container_key):

        if st.button(
            label,
            key=button_key,
            type="primary" if is_active else "secondary",
            use_container_width=True,
        ):

            set_nav_active(menu_name)

            st.switch_page(destination)


# 6. 공통 상단바
def render_navbar(
    show_login=True,
    login_callback=None,
):

    st.html(NAV_CSS)
    st.html(LOGIN_CSS)

    if "catchup_active_nav" not in st.session_state:
        st.session_state["catchup_active_nav"] = ""

    with st.container(key="catchup_unified_nav"):

        (
            logo_col,
            divider1_col,
            intro_col,
            divider2_col,
            policy_col,
            divider3_col,
            faq_col,
            spacer_col,
            moon_col,
            login_col,
        ) = st.columns(
            [2.8, 0.15, 2.0, 0.15, 2.1, 0.15, 1.5, 1.9, 0.4, 1.1],
            gap="small",
            vertical_alignment="center",
        )

        # CATCH UP 로고
        with logo_col:

            with st.container(
                key="catchup_nav_logo"
            ):

                if st.button(
                    "CATCH UP",
                    key="catchup_nav_home",
                    use_container_width=True,
                ):

                    set_nav_active("")
                    st.switch_page("app.py")

        # 첫 번째 구분선
        with divider1_col:

            st.html(
                '<div class="catchup-nav-divider">|</div>'
            )

        # 케찹레터 소개
        with intro_col:

            render_nav_button(
                label="케찹레터 소개",
                menu_name="intro",
                destination="pages/7_소개글페이지.py",
                container_key="catchup_nav_intro",
                button_key="catchup_intro_btn",
            )

        # 두 번째 구분선
        with divider2_col:

            st.html(
                '<div class="catchup-nav-divider">|</div>'
            )

        # 맞춤정책 안내
        with policy_col:

            render_nav_button(
                label="맞춤정책 안내",
                menu_name="policy",
                destination="pages/2_맞춤정책추천.py",
                container_key="catchup_nav_policy",
                button_key="catchup_policy_btn",
            )

        # 세 번째 구분선
        with divider3_col:

            st.html(
                '<div class="catchup-nav-divider">|</div>'
            )

        # Q&A(챗봇)
        with faq_col:

            render_nav_button(
                label="Q&A(챗봇)",
                menu_name="faq",
                destination="app.py",
                container_key="catchup_nav_faq",
                button_key="catchup_faq_btn",
            )

        # 달 표시
        with moon_col:

            st.html(
                '<div class="catchup-nav-moon">☾</div>'
            )

        # 로그인
        with login_col:

            if show_login:

                with st.container(
                    key="catchup_unified_login"
                ):

                    if st.button(
                        "로그인",
                        key="catchup_unified_login_button",
                        use_container_width=True,
                    ):

                        st.session_state["login_view"] = "select"

                        if login_callback is not None:
                            login_callback()
                        else:
                            login_dialog()
