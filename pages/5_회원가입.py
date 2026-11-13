
import re
import logging
from pathlib import Path
from html import escape

import streamlit as st

from src.supabase_client import get_supabase


# ============================================================
# 1. 페이지 설정
# ============================================================

st.set_page_config(
    page_title="회원가입 | Catch-Up Letter",
    page_icon="🐱",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ROOT = Path(__file__).resolve().parents[1]
CSS_FILE = ROOT / "css" / "style.css"

if CSS_FILE.exists():
    st.html(
        f"<style>{CSS_FILE.read_text(encoding='utf-8')}</style>"
    )


# ============================================================
# 2. CATCH UP 고양이 로고
# ============================================================

CAT_SVG = """
<svg viewBox="0 0 115 95"
     xmlns="http://www.w3.org/2000/svg">

    <path
        d="M15 42 L22 15 Q25 7 33 18
           L41 25 Q52 21 64 25
           L74 14 Q82 7 87 21
           L95 47 Q102 75 78 84
           Q47 94 26 80 Q9 68 15 42Z"
        fill="white"
        stroke="#F00812"
        stroke-width="3.8"
        stroke-linecap="round"
        stroke-linejoin="round"
    />

    <circle cx="44" cy="52" r="3" fill="#F00812"/>
    <circle cx="68" cy="52" r="3" fill="#F00812"/>

    <path
        d="M53 63 L60 63 L56.5 66
           M56.5 66 Q50 73 45 66
           M56.5 66 Q63 73 68 66"
        fill="none"
        stroke="#F00812"
        stroke-width="2.5"
        stroke-linecap="round"
    />

    <circle cx="86" cy="73" r="13"
            fill="white"
            stroke="#F00812"
            stroke-width="3.5"/>

    <path
        d="M93 6 L88 18 M107 19 L98 27"
        fill="none"
        stroke="#F00812"
        stroke-width="4"
        stroke-linecap="round"
    />
</svg>
"""


# ============================================================
# 3. 전체 CSS
# ============================================================

SIGNUP_CSS = """
<style>

/* ============================================================
   A. 기본 페이지
============================================================ */

.stApp {
    background: #FFFFFF !important;
    color: #252525 !important;
}

[data-testid="stHeader"],
[data-testid="stDecoration"],
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] {
    display: none !important;
}

.block-container {
    max-width: 1200px !important;
    padding-top: 30px !important;
    padding-bottom: 40px !important;
}


/* ============================================================
   B. 회원가입 컨테이너
============================================================ */

.st-key-catchup_signup_redesign {
    max-width: 620px !important;
    margin: 0 auto !important;
    padding: 0 14px 30px !important;
}


/* ============================================================
   C. 상단 CATCH UP 로고
============================================================ */

.signup-brand {
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 12px;
    margin: 0 auto 18px;
}

.signup-cat {
    width: 86px;
    height: 86px;
    flex-shrink: 0;
}

.signup-cat svg {
    display: block;
    width: 100%;
    height: 100%;
}

.signup-brand-text {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;

    font-size: 40px;
    font-weight: 950;
    font-style: italic;
    letter-spacing: -1.5px;
    white-space: nowrap;
}


/* ============================================================
   D. 홈으로 돌아가기
============================================================ */

.st-key-signup_home_link {
    margin-bottom: 18px !important;
}

.st-key-signup_home_link a {
    color: #999999 !important;
    font-size: 12px !important;
    text-decoration: none !important;
}

.st-key-signup_home_link a:hover {
    color: #E9282D !important;
}


/* ============================================================
   E. 회원가입 제목
============================================================ */

.signup-heading {
    text-align: center;
    padding: 0 0 30px;
}

.signup-heading h1 {
    color: #202020 !important;
    -webkit-text-fill-color: #202020 !important;

    font-size: 43px;
    font-weight: 900;
    letter-spacing: -1.5px;

    margin: 0 0 15px;
}

.signup-heading p {
    color: #383838 !important;
    -webkit-text-fill-color: #383838 !important;

    font-size: 17px;
    line-height: 1.8;
    margin: 0;
    word-break: keep-all;
}

.signup-heading .signup-highlight {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;
    font-weight: 850;
}


/* ============================================================
   F. 입력창
============================================================ */

.st-key-catchup_signup_redesign
[data-testid="stTextInput"] label p {
    color: #202020 !important;
    -webkit-text-fill-color: #202020 !important;

    font-size: 16px !important;
    font-weight: 750 !important;
}

.signup-field-label {
    color: #202020;
    font-size: 16px;
    font-weight: 750;
    margin: 6px 0 10px;
}

.st-key-catchup_signup_redesign
[data-testid="stTextInput"] input {
    min-height: 51px !important;

    border: 1px solid #BFC1C2 !important;
    border-radius: 9px !important;

    background: #FFFFFF !important;
    color: #252525 !important;
    -webkit-text-fill-color: #252525 !important;

    padding: 12px 16px !important;

    font-size: 15px !important;
    box-shadow: none !important;
}

.st-key-catchup_signup_redesign
[data-testid="stTextInput"] input::placeholder {
    color: #999999 !important;
    -webkit-text-fill-color: #999999 !important;
}

.st-key-catchup_signup_redesign
[data-testid="stTextInput"] input:focus {
    border-color: #E9282D !important;
    box-shadow: 0 0 0 1px rgba(233,40,45,.15) !important;
}

.st-key-catchup_signup_redesign
[data-testid="stTextInput"] {
    margin-bottom: 10px !important;
}


/* ============================================================
   G. 휴대폰 인증 버튼
============================================================ */

.st-key-signup_phone_verify button {
    min-height: 51px !important;
    width: 100% !important;

    background: #FFFFFF !important;
    border: 1.5px solid #E9282D !important;
    border-radius: 9px !important;

    box-shadow: none !important;
}

.st-key-signup_phone_verify button p {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;

    font-size: 15px !important;
    font-weight: 750 !important;
}

.st-key-signup_phone_verify button:hover {
    background: #FFF0F0 !important;
}


/* ============================================================
   H. 약관 제목
============================================================ */

.signup-agreement-title {
    display: flex;
    align-items: center;
    gap: 10px;

    margin: 20px 0 12px;

    color: #252525;
    font-size: 21px;
    font-weight: 850;
}

.signup-agreement-title::before {
    content: "";

    width: 5px;
    height: 23px;

    background: #E9282D;
    border-radius: 10px;
}


/* ============================================================
   I. 약관 체크박스
============================================================ */

.st-key-signup_agreements {
    margin: 0 !important;
    padding: 0 !important;
}

.st-key-signup_agreements
[data-testid="stVerticalBlock"] {
    gap: .25rem !important;
}

.st-key-signup_agreements
[data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 8px !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"] {
    margin: 0 !important;
    padding: 0 !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"] label {
    min-height: 34px !important;
    margin: 0 !important;
    padding: 3px 0 !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"] label p {
    color: #282828 !important;
    -webkit-text-fill-color: #282828 !important;

    font-size: 14px !important;
    font-weight: 500 !important;
    line-height: 1.45 !important;
}

.st-key-signup_agree_all {
    padding: 2px 0 9px !important;
    margin-bottom: 5px !important;
    border-bottom: 1px solid #EAEAEA;
}

.st-key-signup_agree_all
[data-testid="stCheckbox"] label p {
    font-size: 16px !important;
    font-weight: 800 !important;
}


/* 빨간 체크 표시 */

.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]) {
    background: #FFFFFF !important;
    border: 1.5px solid #A8ADB3 !important;
    border-radius: 5px !important;
    box-shadow: none !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:checked) {
    background: #FFFFFF !important;
    border-color: #E9282D !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:checked) svg,
.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:checked) svg path {
    color: #E9282D !important;
    stroke: #E9282D !important;
    fill: none !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:not(:checked)) svg {
    opacity: 0 !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"]
label > div:first-of-type {
    background-color: #FFFFFF !important;
    border: 1.5px solid #B0B0B0 !important;
    border-radius: 5px !important;
    box-shadow: none !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div:first-of-type {
    background-color: #FFFFFF !important;
    border-color: #E9282D !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div:first-of-type svg,
.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div:first-of-type svg path {
    color: #E9282D !important;
    stroke: #E9282D !important;
    fill: none !important;
}

.st-key-signup_agreements
[data-testid="stCheckbox"]
label > div[data-testid="stWidgetLabel"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}


/* ============================================================
   J. 약관보기 버튼
============================================================ */

[class*="st-key-terms_view_"] button {
    min-height: 32px !important;
    padding: 0 4px !important;

    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
}

[class*="st-key-terms_view_"] button p {
    color: #777777 !important;
    -webkit-text-fill-color: #777777 !important;

    font-size: 12px !important;
    text-decoration: underline !important;
    text-underline-offset: 3px;
}

[class*="st-key-terms_view_"] button:hover p {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;
}


/* ============================================================
   K. 회원가입 버튼
============================================================ */

.st-key-signup_submit {
    margin-top: 24px !important;
}

.st-key-signup_submit button {
    width: 100% !important;
    min-height: 57px !important;

    background: #E9282D !important;
    border: none !important;
    border-radius: 10px !important;

    box-shadow: none !important;
}

.st-key-signup_submit button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;

    font-size: 20px !important;
    font-weight: 850 !important;
}

.st-key-signup_submit button:hover {
    background: #CF1E24 !important;
}


/* ============================================================
   L. 페이지 하단
============================================================ */

.signup-help {
    text-align: center;
    color: #777777;
    font-size: 13px;
    text-decoration: underline;
    margin: 24px 0 14px;
}

.signup-bottom-caption {
    text-align: center;
    color: #999999;
    font-size: 12px;
    line-height: 1.7;
}

.signup-footer-cat {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    margin-top: 18px;
}

.signup-footer-cat svg {
    display: block;
    width: 104px;
    height: 104px;
}


/* ============================================================
   M. 회원가입 결과 팝업
   핵심: 두 상태 모두 동일한 크기와 레이아웃 사용
============================================================ */

/* Streamlit 검은색 바깥 컨테이너 제거 */

div[data-testid="stDialog"]
> div:has(> section[role="dialog"]:has(.signup-celebrate)) {
    width: 400px !important;
    min-width: 0 !important;
    max-width: calc(100vw - 24px) !important;

    flex: 0 1 400px !important;

    padding: 0 !important;
    margin: 0 !important;

    background: transparent !important;
    background-color: transparent !important;

    border: none !important;
    box-shadow: none !important;

    overflow: visible !important;
}


/* 실제 팝업 하나 */

div[data-testid="stDialog"]
section[role="dialog"]:has(.signup-celebrate) {
    width: 100% !important;
    min-width: 0 !important;
    max-width: 100% !important;

    min-height: 0 !important;
    max-height: calc(100dvh - 24px) !important;

    padding: 0 !important;
    margin: 0 !important;

    background: #FFFFFF !important;
    background-color: #FFFFFF !important;

    border: none !important;
    border-radius: 28px !important;

    color: #171717 !important;
    color-scheme: light !important;

    box-shadow:
        0 14px 38px rgba(0,0,0,.17) !important;

    box-sizing: border-box !important;
    overflow: hidden !important;
}


/* 기본 헤더 영역 */

div[data-testid="stDialog"]
section[role="dialog"]:has(.signup-celebrate)
[data-testid="stDialogHeader"] {
    padding: 5px 10px 0 !important;
    min-height: 30px !important;
    background: #FFFFFF !important;
}

div[data-testid="stDialog"]
section[role="dialog"]:has(.signup-celebrate)
[data-testid="stDialogHeader"] h1 {
    font-size: 0 !important;
    line-height: 0 !important;
}


/* X 닫기 버튼 */

div[data-testid="stDialog"]
section[role="dialog"]:has(.signup-celebrate)
button[aria-label="Close"],
div[data-testid="stDialog"]
section[role="dialog"]:has(.signup-celebrate)
button[aria-label="Close dialog"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: #777777 !important;
}


/* 팝업 내용 */

div[data-testid="stDialog"]
section[role="dialog"]:has(.signup-celebrate)
[data-testid="stDialogContent"] {
    background: #FFFFFF !important;

    width: 100% !important;
    min-width: 0 !important;

    padding: 0 23px 22px !important;

    overflow-x: hidden !important;
    overflow-y: auto !important;

    scrollbar-width: none !important;
    box-sizing: border-box !important;
}

div[data-testid="stDialog"]
section[role="dialog"]:has(.signup-celebrate)
[data-testid="stDialogContent"]::-webkit-scrollbar {
    display: none !important;
}


/* Streamlit 내부 공백 최소화 */

div[data-testid="stDialog"]
section[role="dialog"]:has(.signup-celebrate)
[data-testid="stVerticalBlock"] {
    gap: .45rem !important;
}


/* 팝업 공통 본문 */

.signup-celebrate {
    width: 100%;
    box-sizing: border-box;
    text-align: center;

    padding: 0 0 12px;
}


/* 고양이 로고와 CATCH UP */

.signup-celebrate-logo {
    display: flex;
    justify-content: center;
    align-items: center;

    gap: 0;
    margin: 0 auto 6px;
}

.signup-celebrate-logo svg {
    width: 95px;
    height: 80px;
    flex-shrink: 0;
}

.signup-celebrate-logo strong {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;

    font-size: 35px;
    font-weight: 950;
    font-style: italic;
    letter-spacing: -2px;

    white-space: nowrap;
}


/* 맞춤형 정책보기 분홍 배너 */

.signup-celebrate-banner {
    display: inline-block;

    background: #FFDBE3;
    color: #171717;

    border-radius: 999px;

    padding: 7px 28px;
    margin: 2px auto 20px;

    font-size: 19px;
    font-weight: 900;
    line-height: 1.2;
}


/* 축하 문구 */

.signup-celebrate-title {
    color: #121212 !important;
    -webkit-text-fill-color: #121212 !important;

    font-size: 23px;
    font-weight: 900;
    line-height: 1.5;
    letter-spacing: -.6px;

    margin: 0 auto;
    word-break: keep-all;
}

.signup-celebrate-name {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;

    font-size: 26px;
    font-weight: 950;
}


/* 안내문 또는 여백 */

.signup-celebrate-note {
    color: #777777;
    font-size: 13px;
    line-height: 1.7;

    margin: 17px 0 0;
    word-break: keep-all;
}

.signup-celebrate-bottom-space {
    height: 55px;
}


/* 하단 메뉴 버튼 */

.st-key-signup_popup_left button,
.st-key-signup_popup_right button {
    width: 100% !important;
    min-height: 34px !important;

    background: transparent !important;
    border: none !important;
    box-shadow: none !important;

    padding: 0 !important;
}

.st-key-signup_popup_left button p {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;

    font-size: 15px !important;
    font-weight: 850 !important;

    text-decoration: underline !important;
    text-underline-offset: 3px;
}

.st-key-signup_popup_right button p {
    color: #777777 !important;
    -webkit-text-fill-color: #777777 !important;

    font-size: 14px !important;
    font-weight: 800 !important;

    text-decoration: underline !important;
    text-underline-offset: 3px;
}

.st-key-signup_popup_left button:hover p,
.st-key-signup_popup_right button:hover p {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;
}

.signup-popup-divider {
    color: #999999;
    text-align: center;
    font-size: 16px;
    padding-top: 5px;
}


/* ============================================================
   N. 모바일
============================================================ */

@media (max-width: 768px) {

    .block-container {
        padding-top: 18px !important;
    }

    .st-key-catchup_signup_redesign {
        padding: 0 10px 25px !important;
    }

    .signup-brand {
        gap: 9px;
        margin-bottom: 15px;
    }

    .signup-cat {
        width: 66px;
        height: 66px;
    }

    .signup-brand-text {
        font-size: 30px;
    }

    .signup-heading h1 {
        font-size: 35px;
    }

    .signup-heading p {
        font-size: 15px;
    }

    .signup-heading {
        padding-bottom: 24px;
    }

    .signup-agreement-title {
        font-size: 19px;
    }

    .st-key-signup_agreements
    [data-testid="stCheckbox"] label p {
        font-size: 12px !important;
    }

    .signup-footer-cat svg {
        width: 85px;
        height: 85px;
    }

    .signup-celebrate-logo svg {
        width: 75px;
        height: 64px;
    }

    .signup-celebrate-logo strong {
        font-size: 29px;
    }

    .signup-celebrate-banner {
        font-size: 17px;
        padding: 7px 20px;
    }

    .signup-celebrate-title {
        font-size: 20px;
    }

    .signup-celebrate-name {
        font-size: 23px;
    }
}

</style>
"""

st.html(SIGNUP_CSS)


# ============================================================
# 4. 상태 초기화
# ============================================================

DEFAULTS = {
    "signup_name": "",
    "signup_email": "",
    "signup_password": "",
    "signup_password_confirm": "",
    "signup_phone": "",

    "signup_all_agree": False,
    "signup_age_agree": False,
    "signup_terms_agree": False,
    "signup_privacy_agree": False,
    "signup_marketing_agree": False,

    "signup_result_name": "",
    "signup_result_status": "",
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ============================================================
# 5. 약관 동의 처리
# ============================================================

AGREEMENT_KEYS = [
    "signup_age_agree",
    "signup_terms_agree",
    "signup_privacy_agree",
    "signup_marketing_agree",
]

REQUIRED_KEYS = [
    "signup_age_agree",
    "signup_terms_agree",
    "signup_privacy_agree",
]


def update_all_agreements():

    checked = st.session_state["signup_all_agree"]

    for key in AGREEMENT_KEYS:
        st.session_state[key] = checked


def update_individual_agreements():

    st.session_state["signup_all_agree"] = all(
        st.session_state[key]
        for key in AGREEMENT_KEYS
    )


# ============================================================
# 6. 회원가입 유효성 검사
# ============================================================

def validate_signup():

    name = st.session_state["signup_name"].strip()
    email = st.session_state["signup_email"].strip()

    password = st.session_state["signup_password"]

    password_confirm = st.session_state[
        "signup_password_confirm"
    ]

    phone = st.session_state["signup_phone"].strip()

    # 이름 검사
    if not (2 <= len(name) <= 30):
        return "이름은 2~30자로 입력해 주세요."

    # 이메일 검사
    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email,
    ):
        return "올바른 이메일 주소를 입력해 주세요."

    # 비밀번호 검사
    if len(password) < 8:
        return "비밀번호는 8자 이상 입력해 주세요."

    # 비밀번호 확인
    if password != password_confirm:
        return "비밀번호가 서로 일치하지 않습니다."

    # 휴대폰 번호 검사
    phone_digits = re.sub(
        r"\D",
        "",
        phone,
    )

    if not re.fullmatch(
        r"01[016789]\d{7,8}",
        phone_digits,
    ):
        return "올바른 휴대폰 번호를 입력해 주세요."

    # 필수 약관 검사
    if not all(
        st.session_state[key]
        for key in REQUIRED_KEYS
    ):
        return "필수 약관에 모두 동의해 주세요."

    return None


# ============================================================
# 7. Supabase 회원가입
# ============================================================

def create_supabase_account():

    supabase = get_supabase()

    name = st.session_state["signup_name"].strip()

    email = st.session_state[
        "signup_email"
    ].strip().lower()

    password = st.session_state["signup_password"]

    phone = re.sub(
        r"\D",
        "",
        st.session_state["signup_phone"],
    )

    response = supabase.auth.sign_up({
        "email": email,
        "password": password,
        "options": {
            "data": {
                "name": name,
                "phone": phone,
            }
        },
    })

    return response


# ============================================================
# 8. 약관보기 팝업
# ============================================================

@st.dialog("약관 안내")
def show_terms_dialog(term_name):

    st.markdown(
        f"### {escape(term_name)}"
    )

    st.info(
        "정식 서비스 운영 전에 해당 약관의 "
        "확정된 전문을 등록해야 합니다."
    )

    st.caption(
        "현재 약관 동의 이력의 별도 DB 저장 기능은 "
        "연결되지 않았습니다."
    )


# ============================================================
# 9. 회원가입 결과 팝업
# ============================================================

@st.dialog(" ", width="small")
def show_signup_success_dialog():

    name = escape(
        st.session_state.get(
            "signup_result_name",
            "회원",
        )
    )

    status = st.session_state.get(
        "signup_result_status",
        "pending",
    )

    # --------------------------------------------------------
    # 회원가입 완료
    # --------------------------------------------------------

    if status == "complete":

        title_html = f"""
        <div class="signup-celebrate-title">
            축하합니다!<br>

            <span class="signup-celebrate-name">
                {name}
            </span>님,<br>

            회원가입이 완료되었습니다!
        </div>
        """

        note_html = """
        <div class="signup-celebrate-bottom-space"></div>
        """

        left_label = "로그아웃"
        right_label = "계정/비밀번호 찾기"

    # --------------------------------------------------------
    # 이메일 인증 대기
    # --------------------------------------------------------

    else:

        title_html = f"""
        <div class="signup-celebrate-title">
            축하합니다!<br>

            <span class="signup-celebrate-name">
                {name}
            </span>님,<br>

            이메일 인증을 진행해 주세요!
        </div>
        """

        note_html = """
        <div class="signup-celebrate-note">
            입력하신 이메일에서 인증 메일을 확인해 주세요.<br>
            인증을 완료하면 로그인할 수 있어요.
        </div>

        <div class="signup-celebrate-bottom-space"></div>
        """

        left_label = "홈으로"
        right_label = "로그인하러 가기"

    # --------------------------------------------------------
    # 두 상태 공통 디자인
    # --------------------------------------------------------

    st.html(f"""
    <div class="signup-celebrate">

        <div class="signup-celebrate-logo">
            {CAT_SVG}

            <strong>CATCH UP</strong>
        </div>

        <div class="signup-celebrate-banner">
            맞춤형 정책보기
        </div>

        {title_html}

        {note_html}

    </div>
    """)

    # --------------------------------------------------------
    # 하단 메뉴
    # --------------------------------------------------------

    left_col, divider_col, right_col = st.columns(
        [1, 0.12, 1.65],
        gap="small",
        vertical_alignment="center",
    )

    # 왼쪽 버튼
    with left_col:

        with st.container(key="signup_popup_left"):

            if st.button(
                left_label,
                key=f"signup_popup_left_{status}",
                use_container_width=True,
            ):

                if status == "complete":

                    try:
                        get_supabase().auth.sign_out()
                    except Exception:
                        logging.exception(
                            "회원가입 후 로그아웃 오류"
                        )

                    st.session_state["cu_logged_in"] = False
                    st.session_state["cu_user_id"] = None
                    st.session_state["cu_user_email"] = None

                    # 인증 상태가 남아 있는
                    # Supabase 클라이언트 제거
                    st.session_state.pop(
                        "supabase_client",
                        None,
                    )

                st.switch_page("app.py")

    # 가운데 구분선
    with divider_col:

        st.html("""
        <div class="signup-popup-divider">
            |
        </div>
        """)

    # 오른쪽 버튼
    with right_col:

        with st.container(key="signup_popup_right"):

            if st.button(
                right_label,
                key=f"signup_popup_right_{status}",
                use_container_width=True,
            ):

                # 홈으로 이동한 뒤 로그인 메뉴 이용
                st.session_state["cu_login_view"] = "select"

                st.switch_page("app.py")


# ============================================================
# 10. 회원가입 화면
# ============================================================

with st.container(key="catchup_signup_redesign"):

    # --------------------------------------------------------
    # 상단 로고
    # --------------------------------------------------------

    st.html(f"""
    <div class="signup-brand">

        <div class="signup-cat">
            {CAT_SVG}
        </div>

        <div class="signup-brand-text">
            CATCH UP
        </div>

    </div>
    """)

    # --------------------------------------------------------
    # 홈으로 돌아가기
    # --------------------------------------------------------

    with st.container(key="signup_home_link"):

        st.page_link(
            "app.py",
            label="← 홈으로 돌아가기",
        )

    # --------------------------------------------------------
    # 회원가입 제목
    # --------------------------------------------------------

    st.html("""
    <div class="signup-heading">

        <h1>회원가입</h1>

        <p>
            매일 새로운 청년정책 소식과 함께,<br>

            나에게
            <span class="signup-highlight">
                꼭 맞는 정보
            </span>를 받아보세요!
        </p>

    </div>
    """)

    # --------------------------------------------------------
    # 이름
    # --------------------------------------------------------

    st.text_input(
        "♙  이름",
        placeholder="이름을 입력해 주세요",
        key="signup_name",
    )

    # --------------------------------------------------------
    # 이메일
    # --------------------------------------------------------

    st.text_input(
        "✉  이메일",
        placeholder="이메일을 입력해 주세요",
        key="signup_email",
    )

    # --------------------------------------------------------
    # 비밀번호
    # --------------------------------------------------------

    st.text_input(
        "♙  비밀번호 (8자 이상)",
        type="password",
        placeholder="비밀번호를 입력해 주세요",
        key="signup_password",
    )

    # --------------------------------------------------------
    # 비밀번호 확인
    # --------------------------------------------------------

    st.text_input(
        "♙  비밀번호 확인",
        type="password",
        placeholder="비밀번호를 한 번 더 입력해 주세요",
        key="signup_password_confirm",
    )

    # --------------------------------------------------------
    # 휴대폰 번호
    # --------------------------------------------------------

    st.html("""
    <div class="signup-field-label">
        ▯ 휴대폰 번호
    </div>
    """)

    phone_col, verify_col = st.columns(
        [3.2, 1],
        gap="small",
        vertical_alignment="bottom",
    )

    with phone_col:

        st.text_input(
            "휴대폰 번호 입력",
            placeholder="01012345678",
            key="signup_phone",
            label_visibility="collapsed",
        )

    with verify_col:

        with st.container(key="signup_phone_verify"):

            verify_clicked = st.button(
                "인증하기",
                key="signup_verify_button",
                use_container_width=True,
            )

    if verify_clicked:

        phone_digits = re.sub(
            r"\D",
            "",
            st.session_state["signup_phone"],
        )

        if not re.fullmatch(
            r"01[016789]\d{7,8}",
            phone_digits,
        ):

            st.warning(
                "올바른 휴대폰 번호를 입력해 주세요."
            )

        else:

            st.info(
                "휴대폰 번호 형식이 확인되었습니다. "
                "실제 SMS 본인인증 기능은 아직 연결되지 않았습니다."
            )

    # --------------------------------------------------------
    # 약관 제목
    # --------------------------------------------------------

    st.html("""
    <div class="signup-agreement-title">
        약관 동의
    </div>
    """)

    # --------------------------------------------------------
    # 약관 체크박스
    # --------------------------------------------------------

    with st.container(key="signup_agreements"):

        # 모두 동의
        with st.container(key="signup_agree_all"):

            st.checkbox(
                "모두 동의",
                key="signup_all_agree",
                on_change=update_all_agreements,
            )

        # 만 14세 이상
        with st.container(key="signup_agree_row_age"):

            st.checkbox(
                "만 14세 이상 가입 동의 (필수)",
                key="signup_age_agree",
                on_change=update_individual_agreements,
            )

        # ----------------------------------------------------
        # 서비스 이용약관
        # ----------------------------------------------------

        with st.container(key="signup_agree_row_service"):

            term_col, view_col = st.columns(
                [4, 1],
                gap="small",
                vertical_alignment="center",
            )

            with term_col:

                st.checkbox(
                    "서비스 이용약관 동의 (필수)",
                    key="signup_terms_agree",
                    on_change=update_individual_agreements,
                )

            with view_col:

                with st.container(key="terms_view_service"):

                    if st.button(
                        "약관보기",
                        key="view_service",
                        use_container_width=True,
                    ):

                        show_terms_dialog(
                            "서비스 이용약관"
                        )

        # ----------------------------------------------------
        # 개인정보처리방침
        # ----------------------------------------------------

        with st.container(key="signup_agree_row_privacy"):

            term_col, view_col = st.columns(
                [4, 1],
                gap="small",
                vertical_alignment="center",
            )

            with term_col:

                st.checkbox(
                    "개인정보처리방침 동의 (필수)",
                    key="signup_privacy_agree",
                    on_change=update_individual_agreements,
                )

            with view_col:

                with st.container(key="terms_view_privacy"):

                    if st.button(
                        "약관보기",
                        key="view_privacy",
                        use_container_width=True,
                    ):

                        show_terms_dialog(
                            "개인정보처리방침"
                        )

        # ----------------------------------------------------
        # 마케팅 정보 수신
        # ----------------------------------------------------

        with st.container(key="signup_agree_row_marketing"):

            term_col, view_col = st.columns(
                [4, 1],
                gap="small",
                vertical_alignment="center",
            )

            with term_col:

                st.checkbox(
                    "마케팅 정보 수신 동의 (선택)",
                    key="signup_marketing_agree",
                    on_change=update_individual_agreements,
                )

            with view_col:

                with st.container(key="terms_view_marketing"):

                    if st.button(
                        "약관보기",
                        key="view_marketing",
                        use_container_width=True,
                    ):

                        show_terms_dialog(
                            "마케팅 정보 수신 동의"
                        )

    # --------------------------------------------------------
    # 회원가입 버튼
    # --------------------------------------------------------

    with st.container(key="signup_submit"):

        submit_clicked = st.button(
            "회원가입",
            key="signup_submit_button",
            use_container_width=True,
            type="primary",
        )

    # ========================================================
    # 11. Supabase 회원가입 실행
    # ========================================================

    if submit_clicked:

        error = validate_signup()

        if error:

            st.warning(error)

        else:

            try:

                with st.spinner(
                    "회원가입을 처리하고 있습니다..."
                ):

                    response = create_supabase_account()

                if response.user is None:

                    st.error(
                        "회원가입 결과를 확인하지 못했습니다. "
                        "다시 시도해 주세요."
                    )

                else:

                    # 팝업에 보여줄 이름
                    st.session_state[
                        "signup_result_name"
                    ] = st.session_state[
                        "signup_name"
                    ].strip()

                    # 이메일 인증 대기 중
                    if response.session is None:

                        st.session_state[
                            "signup_result_status"
                        ] = "pending"

                    # 인증 세션 생성됨
                    else:

                        st.session_state[
                            "signup_result_status"
                        ] = "complete"

                        # 기존 navbar 로그인 상태 연결
                        st.session_state[
                            "cu_logged_in"
                        ] = True

                        st.session_state[
                            "cu_user_id"
                        ] = response.user.id

                        st.session_state[
                            "cu_user_email"
                        ] = response.user.email

                    # 비밀번호 입력값은
                    # 다른 화면으로 이동하기 전까지
                    # 세션 상태에 남아 있을 수 있으므로
                    # 성공 후 즉시 비우는 대신
                    # 팝업 완료 처리 시 삭제
                    show_signup_success_dialog()

            except Exception as e:

                error_text = str(e).lower()

                if "rate limit" in error_text:

                    st.error(
                        "인증 이메일 발송 한도에 도달했습니다. "
                        "잠시 후 다시 시도해 주세요."
                    )

                elif "already registered" in error_text:

                    st.warning(
                        "이미 가입된 이메일입니다. "
                        "로그인을 이용해 주세요."
                    )

                else:

                    logging.exception(
                        "회원가입 처리 오류"
                    )

                    st.error(
                        "회원가입 처리 중 오류가 발생했습니다. "
                        "입력한 정보와 Supabase 설정을 확인해 주세요."
                    )

    # --------------------------------------------------------
    # 하단 안내
    # --------------------------------------------------------

    st.html("""
    <div class="signup-help">
        휴대폰 인증이 어려우신가요?
    </div>
    """)

    st.html("""
    <div class="signup-bottom-caption">
        휴대폰 인증 및 고객지원 기능은<br>
        서비스 개발 과정에서 연결될 예정입니다.
    </div>
    """)

    # --------------------------------------------------------
    # 하단 고양이 로고
    # --------------------------------------------------------

    st.html(f"""
    <div class="signup-footer-cat">
        {CAT_SVG}
    </div>
    """)
