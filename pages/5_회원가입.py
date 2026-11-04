import re
from pathlib import Path
from html import escape
import streamlit as st

# 1. 페이지 기본 설정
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

# 2. 회원가입 페이지 CSS
SIGNUP_CSS = """
<style>

/* 기본 배경 */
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

/* 회원가입 컨테이너 */
.st-key-catchup_signup_redesign {
    max-width: 620px !important;
    margin: 0 auto !important;
    padding: 0 14px 30px !important;
}

/* 상단 로고 */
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

/* 홈으로 돌아가기 */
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

/* 회원가입 제목 */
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

/* 입력 라벨 */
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

/* 입력창 */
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

/* 휴대폰 인증 버튼 */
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

/* 약관 제목 */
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

/* 약관 사이 간격 */

.st-key-signup_agreements {
    margin: 0 !important;
    padding: 0 !important;
}

.st-key-signup_agreements
[data-testid="stVerticalBlock"] {
    gap: 0.25rem !important;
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

[class*="st-key-signup_agree_row_"] {
    margin: 0 !important;
    padding: 2px 0 !important;
}


/* 체크박스 색상 수정 - 기본: 흰색 배경 + 회색 테두리 / 선택: 흰색 배경 + 빨간 체크 */

/* 체크박스를 실제로 그리는 span 요소 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]) {
    background: #FFFFFF !important;
    background-color: #FFFFFF !important;
    border: 1.5px solid #A8ADB3 !important;
    border-radius: 5px !important;
    box-shadow: none !important;
}

/* 체크 전: 흰색 유지 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:not(:checked)) {
    background: #FFFFFF !important;
    border-color: #A8ADB3 !important;
}

/* 체크 후: 흰색 배경과 빨간 테두리 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:checked) {
    background: #FFFFFF !important;
    border-color: #E9282D !important;
}

/* 체크 표시: 빨간색 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:checked) svg {
    color: #E9282D !important;
    stroke: #E9282D !important;
}

/* 체크 표시 선 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:checked) svg path {
    stroke: #E9282D !important;
    fill: none !important;
}

/* 체크 전에는 체크 표시 숨김 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
span:has(+ input[type="checkbox"]:not(:checked)) svg {
    opacity: 0 !important;
}

/* 실제 체크박스 사각형만 선택 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
label > div:first-of-type {
    background-color: #FFFFFF !important;
    border: 1.5px solid #B0B0B0 !important;
    border-radius: 5px !important;
    box-shadow: none !important;
}

/* 체크된 상태 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div:first-of-type {
    background-color: #FFFFFF !important;
    border-color: #E9282D !important;
}

/* 빨간 체크 표시 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div:first-of-type svg,
.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div:first-of-type svg path {
    stroke: #E9282D !important;
    fill: none !important;
}

/* 약관 글씨를 감싼 박스 제거 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
label > div[data-testid="stWidgetLabel"] {
    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    outline: none !important;
}


/* 체크된 상태: 흰색 배경 + 빨간 테두리 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div {
    background-color: #FFFFFF !important;
    border-color: #E9282D !important;
}

/* 체크 표시 빨간색 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div svg {
    color: #E9282D !important;
    stroke: #E9282D !important;
}

/* SVG 내부 체크 선 */
.st-key-signup_agreements
[data-testid="stCheckbox"]
label:has(input:checked) > div svg path {
    stroke: #E9282D !important;
    fill: none !important;
}


/* 약관보기 버튼 */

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

/* 회원가입 버튼 */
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

/* 하단 안내 */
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

/* 하단 고양이 */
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

/* 모바일 */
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
}

</style>
"""

st.html(SIGNUP_CSS)

# 3. 상태 초기화
DEFAULTS = {
    "signup_email": "",
    "signup_password": "",
    "signup_password_confirm": "",
    "signup_phone": "",
    "signup_all_agree": False,
    "signup_age_agree": False,
    "signup_terms_agree": False,
    "signup_privacy_agree": False,
    "signup_marketing_agree": False,
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

# 4. 약관 동의 함수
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

# 5. 입력값 검증
def validate_signup():
    email = st.session_state["signup_email"].strip()
    password = st.session_state["signup_password"]
    password_confirm = st.session_state[
        "signup_password_confirm"
    ]
    phone = st.session_state["signup_phone"].strip()

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email,
    ):
        return "올바른 이메일 주소를 입력해 주세요."

    if len(password) < 8:
        return "비밀번호는 8자 이상 입력해 주세요."

    if password != password_confirm:
        return "비밀번호가 서로 일치하지 않습니다."

    phone_digits = re.sub(r"\D", "", phone)

    if not re.fullmatch(
        r"01[016789]\d{7,8}",
        phone_digits,
    ):
        return "올바른 휴대폰 번호를 입력해 주세요."

    if not all(
        st.session_state[key]
        for key in REQUIRED_KEYS
    ):
        return "필수 약관에 모두 동의해 주세요."

    return None

# 6. 고양이 로고 SVG
CAT_SVG = """
<svg viewBox="0 0 110 110"
     xmlns="http://www.w3.org/2000/svg"
     role="img"
     aria-label="케찹레터 고양이">

    <path
        d="M20 50 L25 14 Q28 8 35 18
           L43 29 Q55 26 67 29
           L78 16 Q85 8 88 20
           L92 51 Q101 86 71 91
           Q40 99 21 80 Q10 68 20 50Z"
        fill="#FFFFFF"
        stroke="#E9282D"
        stroke-width="3.5"
        stroke-linejoin="round"
    />

    <circle cx="43" cy="57" r="3.8"
            fill="#E9282D"/>

    <circle cx="68" cy="57" r="3.8"
            fill="#E9282D"/>

    <path d="M52 67 L59 67 L55.5 71Z"
          fill="#E9282D"/>

    <path
        d="M55.5 71 Q49 78 45 71
           M55.5 71 Q62 78 66 71"
        fill="none"
        stroke="#E9282D"
        stroke-width="2.5"
        stroke-linecap="round"
    />

    <circle cx="88" cy="79" r="14"
            fill="#FFFFFF"
            stroke="#E9282D"
            stroke-width="3.5"/>

</svg>
"""

# 7. 약관 안내 팝업
@st.dialog("약관 안내")
def show_terms_dialog(term_name):
    st.markdown(f"### {escape(term_name)}")

    st.info(
        "현재는 회원가입 화면 구현 단계입니다. "
        "정식 서비스 운영 전에 해당 약관의 "
        "확정된 전문을 등록해야 합니다."
    )

    st.caption(
        "현재 화면의 동의 체크는 UI 상태만 관리하며 "
        "서버에 동의 이력을 저장하지 않습니다."
    )

# 8. 회원가입 화면
with st.container(key="catchup_signup_redesign"):

    # 상단 로고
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

    # 홈으로 돌아가기
    with st.container(key="signup_home_link"):
        st.page_link(
            "app.py",
            label="← 홈으로 돌아가기",
        )

    # 회원가입 제목
    st.html("""
    <div class="signup-heading">
        <h1>회원가입</h1>

        <p>
            매일 새로운 청년정책 소식과 함께,<br>
            나에게
            <span class="signup-highlight">꼭 맞는 정보</span>를
            받아보세요!
        </p>
    </div>
    """)

    # 이메일
    st.text_input(
        "✉  이메일",
        placeholder="이메일을 입력해 주세요",
        key="signup_email",
    )

    # 비밀번호
    st.text_input(
        "♙  비밀번호 (8자 이상)",
        type="password",
        placeholder="비밀번호를 입력해 주세요",
        key="signup_password",
    )

    # 비밀번호 확인
    st.text_input(
        "♙  비밀번호 확인",
        type="password",
        placeholder="비밀번호를 한 번 더 입력해 주세요",
        key="signup_password_confirm",
    )

    # 휴대폰 번호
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
                "휴대폰 인증 기능은 준비 중입니다. "
                "SMS 발송 및 인증번호 검증은 "
                "아직 연결되지 않았습니다."
            )

    # 약관 제목
    st.html("""
    <div class="signup-agreement-title">
        약관 동의
    </div>
    """)

    # 약관 동의 전체 그룹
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

        # 서비스 이용약관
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

        # 개인정보처리방침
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

        # 마케팅 정보 수신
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

    # 회원가입 버튼
    with st.container(key="signup_submit"):
        submit_clicked = st.button(
            "회원가입",
            key="signup_submit_button",
            use_container_width=True,
            type="primary",
        )

    if submit_clicked:
        error = validate_signup()

        if error:
            st.warning(error)
        else:
            st.info(
                "이메일, 비밀번호, 휴대폰 번호 형식과 "
                "필수 약관 동의가 확인되었습니다.\n\n"
                "실제 계정 생성에는 휴대폰 인증과 "
                "DB 저장 기능이 추가로 필요합니다."
            )

    # 하단 안내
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

    # 하단 고양이
    st.html(f"""
    <div class="signup-footer-cat">
        {CAT_SVG}
    </div>
    """)
