import base64
import re
import streamlit as st

# 1. 기본 색상 및 SVG 변환
RED = "#F00812"
NAV_RED = "#E92825"


def svg_uri(svg):
    encoded = base64.b64encode(
        svg.encode("utf-8")
    ).decode("ascii")

    return f"data:image/svg+xml;base64,{encoded}"

# 2. 로그인 버튼 아이콘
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
<rect
x="2.5" y="5" width="19" height="14"
rx="2"
fill="none"
stroke="#888888"
stroke-width="1.8"/>
<path
d="M3.5 7L12 13.7L20.5 7"
fill="none"
stroke="#888888"
stroke-width="1.8"/>
</svg>
""")

# 3. 고양이 로고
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

    <circle
        cx="86" cy="73" r="13"
        fill="white"
        stroke="#F00812"
        stroke-width="3.5"
    />

    <path
        d="M93 6 L88 18 M107 19 L98 27"
        fill="none"
        stroke="#F00812"
        stroke-width="4"
        stroke-linecap="round"
    />
</svg>
"""

# 4. 비밀번호 찾기 잠금 편지
LOCK_SVG = """
<svg viewBox="0 0 180 175"
     xmlns="http://www.w3.org/2000/svg">

    <circle cx="90" cy="88" r="69" fill="#FFF0F2"/>

    <path
        d="M38 75 L90 111 L142 75
           L142 143 L38 143 Z"
        fill="white"
        stroke="#F00812"
        stroke-width="4"
        stroke-linejoin="round"
    />

    <path
        d="M38 143 L77 106
           M142 143 L103 106"
        fill="none"
        stroke="#F00812"
        stroke-width="4"
    />

    <rect
        x="54" y="37"
        width="72" height="68"
        rx="4"
        fill="white"
        stroke="#F00812"
        stroke-width="4"
    />

    <rect
        x="76" y="62"
        width="28" height="26"
        rx="4"
        fill="white"
        stroke="#F00812"
        stroke-width="3.5"
    />

    <path
        d="M82 62 V55 A8 8 0 0 1 98 55 V62"
        fill="none"
        stroke="#F00812"
        stroke-width="3.5"
    />

    <circle
        cx="90" cy="73" r="3"
        fill="#F00812"
    />

    <path
        d="M90 75 V81"
        stroke="#F00812"
        stroke-width="3"
    />

    <path
        d="M139 35 L134 48
           M156 52 L145 60
           M20 108 L31 113
           M23 128 L34 124"
        fill="none"
        stroke="#F00812"
        stroke-width="4"
        stroke-linecap="round"
    />
</svg>
"""

# 5. 전체 CSS
STYLE = """
<style>

/* 상단 네비게이션 */

.st-key-cu_nav {
    background: #FAF9F6 !important;

    border-bottom:
        1px solid #ECEAE7 !important;

    padding: 8px 5px !important;
    margin-bottom: 18px !important;
}

.st-key-cu_nav
[data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 7px !important;
}


/* 상단 로고 및 메뉴 */

.st-key-cu_logo button,
.st-key-cu_intro button,
.st-key-cu_policy button,
.st-key-cu_faq button {
    background: transparent !important;

    border: none !important;
    border-radius: 0 !important;

    box-shadow: none !important;

    min-height: 40px !important;
    padding: 4px !important;
}


/* 로고 글씨 */

.st-key-cu_logo button p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    font-size: 25px !important;
    font-weight: 950 !important;
    font-style: italic !important;

    white-space: nowrap !important;
}


/* 일반 메뉴 글씨 */

.st-key-cu_intro button p,
.st-key-cu_policy button p,
.st-key-cu_faq button p {
    color: #242424 !important;
    -webkit-text-fill-color: #242424 !important;

    font-size: 13px !important;
    font-weight: 750 !important;

    white-space: nowrap !important;
}


/* 상단 메뉴 마우스 오버 - 빨간 글씨 + 빨간 밑줄 */

.st-key-cu_intro button,
.st-key-cu_policy button,
.st-key-cu_faq button {
    position: relative !important;

    transition:
        color 0.2s ease !important;
}

/* 기본 밑줄 */

.st-key-cu_intro button::after,
.st-key-cu_policy button::after,
.st-key-cu_faq button::after {
    content: "" !important;

    position: absolute !important;

    left: 8px !important;
    right: 8px !important;
    bottom: 0 !important;

    height: 2px !important;

    background: #E92825 !important;

    transform: scaleX(0);
    transform-origin: center;

    transition:
        transform 0.2s ease !important;
}


/* 마우스 오버: 버튼 배경 유지 */

.st-key-cu_intro button:hover,
.st-key-cu_policy button:hover,
.st-key-cu_faq button:hover {
    background: transparent !important;

    border: none !important;
    box-shadow: none !important;
}


/* 마우스 오버: 글씨 */

.st-key-cu_intro button:hover p,
.st-key-cu_policy button:hover p,
.st-key-cu_faq button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}


/* 마우스 오버: 밑줄 */

.st-key-cu_intro button:hover::after,
.st-key-cu_policy button:hover::after,
.st-key-cu_faq button:hover::after {
    transform: scaleX(1) !important;
}


/* 현재 선택된 메뉴도 빨간색 유지 */

.st-key-cu_intro button[kind="primary"],
.st-key-cu_policy button[kind="primary"],
.st-key-cu_faq button[kind="primary"],
.st-key-cu_intro button[data-testid="stBaseButton-primary"],
.st-key-cu_policy button[data-testid="stBaseButton-primary"],
.st-key-cu_faq button[data-testid="stBaseButton-primary"] {
    background: transparent !important;
    border: none !important;
}

.st-key-cu_intro button[kind="primary"] p,
.st-key-cu_policy button[kind="primary"] p,
.st-key-cu_faq button[kind="primary"] p,
.st-key-cu_intro button[data-testid="stBaseButton-primary"] p,
.st-key-cu_policy button[data-testid="stBaseButton-primary"] p,
.st-key-cu_faq button[data-testid="stBaseButton-primary"] p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.st-key-cu_intro button[kind="primary"]::after,
.st-key-cu_policy button[kind="primary"]::after,
.st-key-cu_faq button[kind="primary"]::after,
.st-key-cu_intro button[data-testid="stBaseButton-primary"]::after,
.st-key-cu_policy button[data-testid="stBaseButton-primary"]::after,
.st-key-cu_faq button[data-testid="stBaseButton-primary"]::after {
    transform: scaleX(1) !important;
}


/* 상단 로그인 버튼 */

.st-key-cu_nav_login button {
    min-height: 35px !important;

    background: #FFFFFF !important;

    border: 1px solid #DDDDDD !important;
    border-radius: 99px !important;

    box-shadow: none !important;

    transition:
        background-color 0.2s ease,
        border-color 0.2s ease !important;
}

.st-key-cu_nav_login button p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    font-weight: 750 !important;
}


/* 로그인 버튼 hover */

.st-key-cu_nav_login button:hover {
    background: #FFF1F2 !important;

    border-color: #E92825 !important;
}

.st-key-cu_nav_login button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}


/* 달 아이콘 */

.cu-moon {
    color: #555555;
    font-size: 23px;
    text-align: center;
}


/* 팝업 검은색 이중 프레임 제거 / 기존 정상 작동 코드 유지 */

/* 검은색 바깥 컨테이너 */

div[data-testid="stDialog"]
> div:has(> section[role="dialog"]) {
    width: 445px !important;

    min-width: 0 !important;
    max-width: calc(100vw - 24px) !important;

    flex: 0 1 445px !important;

    background: transparent !important;
    background-color: transparent !important;

    padding: 0 !important;
    margin: 0 !important;

    border: none !important;
    border-radius: 27px !important;

    box-shadow: none !important;

    box-sizing: border-box !important;
    overflow: visible !important;
}


/* 실제 흰색 팝업 */

div[data-testid="stDialog"]
section[role="dialog"] {
    width: 100% !important;

    min-width: 0 !important;
    max-width: 100% !important;

    margin: 0 !important;
    padding: 0 !important;

    background: #FFFFFF !important;
    background-color: #FFFFFF !important;

    border: none !important;
    border-radius: 27px !important;

    color: #222222 !important;
    color-scheme: light !important;

    box-sizing: border-box !important;

    box-shadow:
        0 14px 40px rgba(61, 28, 45, .18) !important;

    overflow: hidden !important;
}


/* 아이디 / 비밀번호 찾기 크기 동일 */

div[data-testid="stDialog"]
section[role="dialog"]:has(.cu-recovery-marker) {
    height: min(730px, calc(100dvh - 28px)) !important;

    min-height: 0 !important;
    max-height: calc(100dvh - 28px) !important;
}


/* 팝업 내부 */

div[data-testid="stDialog"]
section[role="dialog"]
[data-testid="stDialogContent"] {
    width: 100% !important;

    min-width: 0 !important;
    max-width: 100% !important;

    box-sizing: border-box !important;

    background: #FFFFFF !important;

    border: none !important;
    box-shadow: none !important;
}


/* 찾기 팝업 내부 여백 */

div[data-testid="stDialog"]
section[role="dialog"]:has(.cu-recovery-marker)
[data-testid="stDialogContent"] {
    height: 100% !important;
    max-height: 100% !important;

    padding: 5px 23px 20px !important;

    overflow-y: auto !important;
    overflow-x: hidden !important;

    scrollbar-width: none !important;
    -ms-overflow-style: none !important;
}


/* 스크롤바 숨김 */

div[data-testid="stDialog"]
section[role="dialog"],
div[data-testid="stDialog"]
section[role="dialog"] * {
    scrollbar-width: none !important;
}

div[data-testid="stDialog"]
section[role="dialog"]::-webkit-scrollbar,
div[data-testid="stDialog"]
section[role="dialog"] *::-webkit-scrollbar {
    display: none !important;
    width: 0 !important;
    height: 0 !important;
}


/* 내부 레이아웃 */

div[data-testid="stDialog"]
section[role="dialog"]
[data-testid="stVerticalBlock"] {
    min-width: 0 !important;
    max-width: 100% !important;

    box-sizing: border-box !important;
}

div[data-testid="stDialog"]
section[role="dialog"]:has(.cu-recovery-marker)
[data-testid="stVerticalBlock"] {
    gap: 0.55rem !important;
}


/* 닫기 버튼 */

div[data-testid="stDialog"]
section[role="dialog"]
button[aria-label="Close"],
div[data-testid="stDialog"]
section[role="dialog"]
button[aria-label="Close dialog"] {
    background: transparent !important;

    border: none !important;
    box-shadow: none !important;

    color: #777777 !important;
}


/* 팝업 제목 공간 */

div[data-testid="stDialog"]
section[role="dialog"]
[data-testid="stDialogHeader"] {
    background: #FFFFFF !important;
}

div[data-testid="stDialog"]
section[role="dialog"]
[data-testid="stDialogHeader"] h1 {
    font-size: 0 !important;
    line-height: 0 !important;
    margin: 0 !important;
}


/* 계정 찾기 로고 */

.cu-recovery-brand {
    display: flex;
    justify-content: center;
    align-items: center;

    gap: 2px;
    margin: 0 auto 3px;
}

.cu-recovery-brand svg {
    width: 95px;
    height: 80px;

    flex-shrink: 0;
}

.cu-recovery-brand strong {
    color: #F00812 !important;
    -webkit-text-fill-color: #F00812 !important;

    font-size: 35px;
    font-weight: 950;
    font-style: italic;

    letter-spacing: -2px;
    white-space: nowrap;
}

.cu-recovery-title {
    color: #111111 !important;
    -webkit-text-fill-color: #111111 !important;

    text-align: center;

    font-size: 28px;
    font-weight: 900;

    letter-spacing: -1px;

    margin: 3px 0 5px;
}

.cu-recovery-desc {
    color: #666666 !important;
    -webkit-text-fill-color: #666666 !important;

    text-align: center;

    font-size: 14px;
    line-height: 1.6;

    margin: 0 0 15px;

    word-break: keep-all;
}


/* 아이디 / 비밀번호 찾기 탭 */

.st-key-cu_tab_id button,
.st-key-cu_tab_password button {
    width: 100% !important;
    min-height: 53px !important;

    background: #F2F2F5 !important;

    border: 1px solid #DDDDDD !important;
    border-radius: 12px !important;

    box-shadow: none !important;

    transition:
        background-color 0.2s ease,
        border-color 0.2s ease !important;
}

.st-key-cu_tab_id button p,
.st-key-cu_tab_password button p {
    color: #444444 !important;
    -webkit-text-fill-color: #444444 !important;

    font-size: 16px !important;
    font-weight: 850 !important;
}


/* 선택된 탭 */

.st-key-cu_tab_id button[kind="primary"],
.st-key-cu_tab_password button[kind="primary"],
.st-key-cu_tab_id button[data-testid="stBaseButton-primary"],
.st-key-cu_tab_password button[data-testid="stBaseButton-primary"] {
    background: #FFF1F3 !important;

    border: 1.5px solid #F00812 !important;
}

.st-key-cu_tab_id button[kind="primary"] p,
.st-key-cu_tab_password button[kind="primary"] p,
.st-key-cu_tab_id button[data-testid="stBaseButton-primary"] p,
.st-key-cu_tab_password button[data-testid="stBaseButton-primary"] p {
    color: #DE1018 !important;
    -webkit-text-fill-color: #DE1018 !important;
}


/* 탭 hover */

.st-key-cu_tab_id button:hover,
.st-key-cu_tab_password button:hover {
    border-color: #E92825 !important;
    background: #FFF1F3 !important;
}

.st-key-cu_tab_id button:hover p,
.st-key-cu_tab_password button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}


/* 방법 1 / 방법 2 */

.cu-method-heading {
    display: flex;
    align-items: center;

    gap: 9px;
    margin: 13px 0 6px;
}

.cu-method-pill {
    background: #FFE2E6;
    color: #D81722;

    padding: 6px 13px;
    border-radius: 99px;

    font-size: 13px;
    font-weight: 850;

    white-space: nowrap;
}

.cu-method-description {
    font-size: 12px;
    color: #666666;
}

.cu-separator {
    height: 1px;
    background: #E9E9E9;

    margin: 10px 0 5px;
}


/* 이메일 / 휴대폰 선택 카드 */

.st-key-cu_method_email button,
.st-key-cu_method_phone button {
    min-height: 46px !important;

    background: #F5F5F6 !important;

    border: none !important;
    border-radius: 12px !important;

    padding: 8px 14px !important;

    justify-content: flex-start !important;

    box-shadow: none !important;

    transition:
        background-color 0.2s ease !important;
}

.st-key-cu_method_email button p,
.st-key-cu_method_phone button p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    font-size: 14px !important;
    font-weight: 800 !important;
}


/* 선택된 방법 */

.st-key-cu_method_email button[kind="primary"],
.st-key-cu_method_phone button[kind="primary"],
.st-key-cu_method_email button[data-testid="stBaseButton-primary"],
.st-key-cu_method_phone button[data-testid="stBaseButton-primary"] {
    background: #FFF0F2 !important;
}


/* 선택 카드 hover */

.st-key-cu_method_email button:hover,
.st-key-cu_method_phone button:hover {
    background: #FFF0F2 !important;
}

.st-key-cu_method_email button:hover p,
.st-key-cu_method_phone button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}


/* 입력창 */

div[data-testid="stDialog"]
[data-testid="stTextInput"]
[data-baseweb="input"],

div[data-testid="stDialog"]
[data-testid="stTextInput"]
[data-baseweb="input"] > div {
    background: #FFFFFF !important;
    border-radius: 11px !important;
}

div[data-testid="stDialog"]
[data-testid="stTextInput"]
[data-baseweb="input"] {
    border: 1px solid #DDE0E4 !important;

    box-shadow: none !important;
}

div[data-testid="stDialog"]
[data-testid="stTextInput"] input {
    background: #FFFFFF !important;

    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    min-height: 45px !important;
    height: 45px !important;

    font-size: 13px !important;
    border: none !important;
}

div[data-testid="stDialog"]
[data-testid="stTextInput"] input::placeholder {
    color: #999999 !important;
    -webkit-text-fill-color: #999999 !important;
}


/* 이메일 입력창 아이콘 복구 */

[data-testid="stDialog"]
[data-testid="stTextInput"]:has(
    input[aria-label="가입한 이메일"]
)
[data-baseweb="input"],

[data-testid="stDialog"]
[data-testid="stTextInput"]:has(
    input[aria-label="비밀번호 찾기 이메일"]
)
[data-baseweb="input"] {
    position: relative !important;
}


/* 편지 아이콘 */

[data-testid="stDialog"]
[data-testid="stTextInput"]:has(
    input[aria-label="가입한 이메일"]
)
[data-baseweb="input"]::before,

[data-testid="stDialog"]
[data-testid="stTextInput"]:has(
    input[aria-label="비밀번호 찾기 이메일"]
)
[data-baseweb="input"]::before {
    content: "" !important;

    position: absolute !important;

    left: 13px !important;
    top: 50% !important;

    transform: translateY(-50%) !important;

    width: 22px !important;
    height: 22px !important;

    background-image:
        url("__EMAIL_ICON__") !important;

    background-size: contain !important;
    background-position: center !important;
    background-repeat: no-repeat !important;

    z-index: 2 !important;
    pointer-events: none !important;
}


/* 아이콘과 입력 글씨가 겹치지 않도록 */

[data-testid="stDialog"]
[data-testid="stTextInput"]:has(
    input[aria-label="가입한 이메일"]
) input,

[data-testid="stDialog"]
[data-testid="stTextInput"]:has(
    input[aria-label="비밀번호 찾기 이메일"]
) input {
    padding-left: 43px !important;
}


/* 비밀번호 찾기 일러스트 */

.cu-lock-art {
    text-align: center;
    padding: 10px 0 5px;
}

.cu-lock-art svg {
    width: 158px;
    height: 158px;
}

.cu-field-title {
    color: #191919;

    font-weight: 850;
    font-size: 15px;

    margin: 3px 0 8px;
}


/* 빨간 제출 버튼 */

.st-key-cu_recovery_submit button {
    width: 100% !important;
    min-height: 52px !important;

    background: #F00812 !important;

    border: none !important;
    border-radius: 99px !important;

    margin-top: 10px !important;

    box-shadow: none !important;

    transition:
        background-color 0.2s ease !important;
}

.st-key-cu_recovery_submit button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;

    font-size: 18px !important;
    font-weight: 900 !important;
}


/* 제출 버튼 hover */

.st-key-cu_recovery_submit button:hover {
    background: #D71920 !important;
}

.st-key-cu_recovery_submit button:hover p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}


/* 로그인으로 돌아가기 */

.st-key-cu_recovery_back button {
    width: 100% !important;
    min-height: 28px !important;

    border: none !important;
    background: transparent !important;

    box-shadow: none !important;
}

.st-key-cu_recovery_back button p {
    color: #888888 !important;
    -webkit-text-fill-color: #888888 !important;

    font-size: 12px !important;
}


/* 돌아가기 hover */

.st-key-cu_recovery_back button:hover {
    background: transparent !important;
    border: none !important;
}

.st-key-cu_recovery_back button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}


/* 로그인 메인 팝업 */

.cu-login-brand {
    text-align: center;
    padding: 12px 0 18px;
}

.cu-login-brand strong {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    font-size: 36px;
    font-weight: 950;
    font-style: italic;
}

.cu-login-brand p {
    color: #777777;
    font-size: 16px;
}


/* 소셜 로그인 버튼 */

[class*="st-key-cu_social_"] button {
    min-height: 51px !important;

    background: #FFFFFF !important;

    border: 1px solid #CCCCCC !important;
    border-radius: 11px !important;

    box-shadow: none !important;
}

[class*="st-key-cu_social_"] button p {
    color: #242424 !important;
    -webkit-text-fill-color: #242424 !important;

    font-weight: 750 !important;
}


/* 로그인 아이콘 복구 */

.st-key-cu_social_kakao button,
.st-key-cu_social_google button,
.st-key-cu_social_apple button,
.st-key-cu_social_email button {
    position: relative !important;

    transition:
        background-color 0.2s ease,
        border-color 0.2s ease !important;
}

.st-key-cu_social_kakao button::before,
.st-key-cu_social_google button::before,
.st-key-cu_social_apple button::before,
.st-key-cu_social_email button::before {
    content: "" !important;

    position: absolute !important;
    left: 16px !important;

    width: 24px !important;
    height: 24px !important;

    background-size: contain !important;
    background-position: center !important;
    background-repeat: no-repeat !important;

    pointer-events: none !important;
}


/* 개별 아이콘 */

.st-key-cu_social_kakao button::before {
    background-image:
        url("__KAKAO_ICON__") !important;
}

.st-key-cu_social_google button::before {
    background-image:
        url("__GOOGLE_ICON__") !important;
}

.st-key-cu_social_apple button::before {
    background-image:
        url("__APPLE_ICON__") !important;
}

.st-key-cu_social_email button::before {
    background-image:
        url("__EMAIL_ICON__") !important;
}


/* 로그인 버튼 hover - 빨간 배경 + 흰색 글씨 + 흰색 아이콘 */

.st-key-cu_social_kakao button:hover,
.st-key-cu_social_google button:hover,
.st-key-cu_social_apple button:hover,
.st-key-cu_social_email button:hover {
    background: #E92825 !important;

    border-color: #E92825 !important;
}


/* 글씨 흰색 */

.st-key-cu_social_kakao button:hover p,
.st-key-cu_social_google button:hover p,
.st-key-cu_social_apple button:hover p,
.st-key-cu_social_email button:hover p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}


/* 아이콘 흰색 */

.st-key-cu_social_kakao button:hover::before,
.st-key-cu_social_google button:hover::before,
.st-key-cu_social_apple button:hover::before,
.st-key-cu_social_email button:hover::before {
    filter: brightness(0) invert(1) !important;
}


/* 회원가입 / 계정 찾기 */

.st-key-cu_footer_signup button,
.st-key-cu_footer_find button {
    border: none !important;
    background: transparent !important;

    box-shadow: none !important;
}

.st-key-cu_footer_signup button p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    text-decoration: underline !important;
}

.st-key-cu_footer_find button p {
    color: #777777 !important;
    -webkit-text-fill-color: #777777 !important;

    text-decoration: underline !important;
}


/* 하단 링크 hover */

.st-key-cu_footer_signup button:hover,
.st-key-cu_footer_find button:hover {
    background: transparent !important;
    border: none !important;
}

.st-key-cu_footer_signup button:hover p,
.st-key-cu_footer_find button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    text-decoration: underline !important;
}


/* 이메일 로그인 제출 */

.st-key-cu_login_submit button {
    background: #E92825 !important;

    border: none !important;
    min-height: 47px !important;
}

.st-key-cu_login_submit button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

.st-key-cu_login_submit button:hover {
    background: #D71920 !important;
}


/* 모바일 */

@media (max-width: 480px) {

    div[data-testid="stDialog"]
    > div:has(> section[role="dialog"]) {
        width: calc(100vw - 24px) !important;
        max-width: calc(100vw - 24px) !important;

        flex-basis:
            calc(100vw - 24px) !important;
    }

    .cu-recovery-brand strong {
        font-size: 28px;
    }

    .cu-recovery-brand svg {
        width: 73px;
        height: 65px;
    }

    .cu-recovery-title {
        font-size: 25px;
    }

    .cu-lock-art svg {
        width: 140px;
        height: 140px;
    }

    div[data-testid="stDialog"]
    section[role="dialog"]:has(.cu-recovery-marker)
    [data-testid="stDialogContent"] {
        padding: 5px 14px 18px !important;
    }
}

</style>
"""

# 6. CSS 아이콘 경로 연결
STYLE = (
    STYLE
    .replace("__KAKAO_ICON__", KAKAO_ICON)
    .replace("__GOOGLE_ICON__", GOOGLE_ICON)
    .replace("__APPLE_ICON__", APPLE_ICON)
    .replace("__EMAIL_ICON__", EMAIL_ICON)
)

# 7. 세션 상태 초기화
def init_navbar_state():

    defaults = {
        "cu_login_view": "select",
        "cu_recovery_tab": "id",
        "cu_recovery_method": "email",
        "catchup_active_nav": "",
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value

# 8. 팝업 화면 전환
def change_login_view(view):

    st.session_state["cu_login_view"] = view

def open_recovery():

    st.session_state["cu_login_view"] = "find"

    st.session_state["cu_recovery_tab"] = "id"

    st.session_state["cu_recovery_method"] = "email"


def change_recovery_tab(tab):

    st.session_state["cu_recovery_tab"] = tab


def change_recovery_method(method):

    st.session_state["cu_recovery_method"] = method

# 9. 계정 찾기 상단 로고 및 제목
def render_recovery_header(tab):

    st.html(f"""
    <div class="cu-recovery-marker">

        <div class="cu-recovery-brand">

            {CAT_SVG}

            <strong>CATCH UP</strong>

        </div>

    </div>
    """)

    if tab == "id":

        st.html("""
        <div class="cu-recovery-title">
            아이디 찾기
        </div>

        <div class="cu-recovery-desc">
            가입 시 등록한 정보로<br>
            아이디를 찾을 수 있어요.
        </div>
        """)

    else:

        st.html("""
        <div class="cu-recovery-title">
            비밀번호 찾기
        </div>

        <div class="cu-recovery-desc">
            가입 시 입력한 이메일로 새로운 비밀번호를<br>
            설정할 수 있어요.
        </div>
        """)

# 10. 아이디 / 비밀번호 찾기 화면
def render_recovery_screen():

    tab = st.session_state["cu_recovery_tab"]

    # 상단 로고 및 제목
    render_recovery_header(tab)

    # 아이디 / 비밀번호 탭
    col_id, col_pw = st.columns(
        2,
        gap="small",
    )

    with col_id:

        with st.container(key="cu_tab_id"):

            st.button(
                "아이디 찾기",
                key="cu_tab_id_button",

                type=(
                    "primary"
                    if tab == "id"
                    else "secondary"
                ),

                use_container_width=True,

                on_click=change_recovery_tab,
                args=("id",),
            )

    with col_pw:

        with st.container(key="cu_tab_password"):

            st.button(
                "비밀번호 찾기",
                key="cu_tab_password_button",

                type=(
                    "primary"
                    if tab == "password"
                    else "secondary"
                ),

                use_container_width=True,

                on_click=change_recovery_tab,
                args=("password",),
            )

    # 아이디 찾기
    if tab == "id":

        method = st.session_state["cu_recovery_method"]

        # 방법 1 : 이메일
        st.html("""
        <div class="cu-method-heading">

            <span class="cu-method-pill">
                방법 1
            </span>

            <span class="cu-method-description">
                아이디를 찾을 방법을 선택해주세요.
            </span>

        </div>
        """)

        with st.container(key="cu_method_email"):

            st.button(
                (
                    "🔴 가입한 이메일로 찾기"
                    if method == "email"
                    else "◯ 가입한 이메일로 찾기"
                ),

                key="cu_method_email_button",

                type=(
                    "primary"
                    if method == "email"
                    else "secondary"
                ),

                use_container_width=True,

                on_click=change_recovery_method,
                args=("email",),
            )

        # 이메일 입력창
        if method == "email":

            st.text_input(
                "가입한 이메일",

                key="cu_find_id_email",

                placeholder=(
                    "이메일 주소를 입력해주세요."
                ),

                label_visibility="collapsed",
            )

        # 구분선
        st.html("""
        <div class="cu-separator"></div>

        <div class="cu-method-heading">

            <span class="cu-method-pill">
                방법 2
            </span>

        </div>
        """)

        # 방법 2 : 휴대폰
        with st.container(key="cu_method_phone"):

            st.button(
                (
                    "🔴 가입한 휴대폰으로 찾기"
                    if method == "phone"
                    else "◯ 가입한 휴대폰으로 찾기"
                ),

                key="cu_method_phone_button",

                type=(
                    "primary"
                    if method == "phone"
                    else "secondary"
                ),

                use_container_width=True,

                on_click=change_recovery_method,
                args=("phone",),
            )

        # 휴대폰 입력창
        if method == "phone":

            st.text_input(
                "가입한 휴대폰 번호",

                key="cu_find_id_phone",

                placeholder="01012345678",

                label_visibility="collapsed",
            )

        # 아이디 찾기 제출 버튼
        with st.container(key="cu_recovery_submit"):

            submitted = st.button(
                "아이디 찾기",

                key="cu_find_id_submit",

                use_container_width=True,
            )

        if submitted:

            if method == "email":

                email = st.session_state.get(
                    "cu_find_id_email",
                    "",
                ).strip()

                if not re.fullmatch(
                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                    email,
                ):

                    st.warning(
                        "올바른 이메일 주소를 입력해 주세요."
                    )

                else:

                    st.info(
                        "실제 아이디 조회는 회원 DB 및 "
                        "본인확인 기능 연결 후 이용할 수 있습니다."
                    )

            else:

                phone = re.sub(
                    r"\D",
                    "",
                    st.session_state.get(
                        "cu_find_id_phone",
                        "",
                    ),
                )

                if not re.fullmatch(
                    r"01[016789]\d{7,8}",
                    phone,
                ):

                    st.warning(
                        "올바른 휴대폰 번호를 입력해 주세요."
                    )

                else:

                    st.info(
                        "실제 계정 조회에는 휴대폰 "
                        "본인인증 기능 연결이 필요합니다."
                    )

    # 비밀번호 찾기
    else:

        # 잠금 편지 그림
        st.html(f"""
        <div class="cu-lock-art">

            {LOCK_SVG}

        </div>

        <div class="cu-field-title">
            이메일
        </div>
        """)

        # 이메일 입력창
        st.text_input(
            "비밀번호 찾기 이메일",

            key="cu_find_password_email",

            placeholder=(
                "가입 시 등록한 이메일 주소를 입력해주세요."
            ),

            label_visibility="collapsed",
        )

        # 비밀번호 초기화
        with st.container(key="cu_recovery_submit"):

            submitted = st.button(
                "비밀번호 초기화",

                key="cu_find_password_submit",

                use_container_width=True,
            )

        if submitted:

            email = st.session_state.get(
                "cu_find_password_email",
                "",
            ).strip()

            if not re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                email,
            ):

                st.warning(
                    "올바른 이메일 주소를 입력해 주세요."
                )

            else:

                st.info(
                    "비밀번호 재설정 메일 발송 기능은 "
                    "아직 연동되지 않았습니다."
                )

    # 로그인 화면으로 돌아가기
    with st.container(key="cu_recovery_back"):

        st.button(
            "← 로그인으로 돌아가기",

            key="cu_recovery_back_button",

            use_container_width=True,

            on_click=change_login_view,
            args=("select",),
        )

# 11. 로그인 팝업
@st.dialog(" ", width="small")
def login_dialog():

    init_navbar_state()

    view = st.session_state["cu_login_view"]

    # 같은 팝업에서 찾기 화면으로 전환
    if view == "find":

        render_recovery_screen()

        return

    # 로그인 로고
    st.html("""
    <div class="cu-login-brand">

        <strong>CATCH UP</strong>

        <p>가장 쉬운 뉴스 브리핑</p>

    </div>
    """)

    # 로그인 방식 선택
    if view == "select":

        social_buttons = [
            (
                "kakao",
                "카카오로 3초 만에 시작하기",
            ),
            (
                "google",
                "Google로 로그인",
            ),
            (
                "apple",
                "Apple로 로그인",
            ),
        ]

        # 카카오 / 구글 / 애플
        for name, title in social_buttons:

            with st.container(
                key=f"cu_social_{name}"
            ):

                if st.button(
                    title,

                    key=f"cu_social_{name}_button",

                    use_container_width=True,
                ):

                    st.info(
                        "소셜 로그인 연동 준비 중입니다."
                    )

        # 이메일 로그인
        with st.container(key="cu_social_email"):

            st.button(
                "이메일로 로그인",

                key="cu_social_email_button",

                use_container_width=True,

                on_click=change_login_view,
                args=("email",),
            )

        # 회원가입 / 계정 찾기
        col1, divider, col2 = st.columns(
            [1.2, 0.15, 1.8],

            vertical_alignment="center",
        )

        with col1:

            with st.container(key="cu_footer_signup"):

                if st.button(
                    "회원가입",

                    key="cu_footer_signup_button",

                    use_container_width=True,
                ):

                    st.switch_page(
                        "pages/5_회원가입.py"
                    )

        with divider:

            st.html("""
            <div style="
                text-align:center;
                color:#BBBBBB;
            ">
                |
            </div>
            """)

        with col2:

            with st.container(key="cu_footer_find"):

                st.button(
                    "계정/비밀번호 찾기",

                    key="cu_footer_find_button",

                    use_container_width=True,

                    on_click=open_recovery,
                )

    # 이메일 로그인
    elif view == "email":

        st.markdown("### 이메일로 로그인")

        st.text_input(
            "이메일",

            key="cu_login_email",

            placeholder="example@email.com",
        )

        st.text_input(
            "비밀번호",

            key="cu_login_password",

            type="password",

            placeholder="비밀번호를 입력해 주세요.",
        )

        with st.container(key="cu_login_submit"):

            if st.button(
                "로그인",

                key="cu_login_submit_button",

                use_container_width=True,
            ):

                st.info(
                    "이메일 로그인 인증은 "
                    "아직 연동되지 않았습니다."
                )

        st.button(
            "← 다른 로그인 방식",

            key="cu_login_back_button",

            use_container_width=True,

            on_click=change_login_view,
            args=("select",),
        )

# 12. 상단 메뉴 이동
def render_nav_button(
    label,
    menu_name,
    destination,
    container_key,
    button_key,
):

    active = (
        st.session_state.get("catchup_active_nav")
        == menu_name
    )

    with st.container(key=container_key):

        if st.button(
            label,

            key=button_key,

            type=(
                "primary"
                if active
                else "secondary"
            ),

            use_container_width=True,
        ):

            st.session_state[
                "catchup_active_nav"
            ] = menu_name

            st.switch_page(destination)

# 13. 공통 상단바
def render_navbar(
    show_login=True,
    login_callback=None,
):

    init_navbar_state()

    # 전체 CSS 적용
    st.html(STYLE)

    # 네비게이션 구성
    with st.container(key="cu_nav"):

        (
            logo_col,
            intro_col,
            policy_col,
            faq_col,
            spacer_col,
            moon_col,
            login_col,
        ) = st.columns(
            [
                2.15,
                1.8,
                1.85,
                1.4,
                1.3,
                0.42,
                1.1,
            ],

            gap="small",

            vertical_alignment="center",
        )

        # CATCH UP 로고
        with logo_col:

            with st.container(key="cu_logo"):

                if st.button(
                    "CATCH UP",

                    key="cu_logo_button",

                    use_container_width=True,
                ):

                    st.session_state[
                        "catchup_active_nav"
                    ] = ""

                    st.switch_page("app.py")

        # 케찹레터 소개
        with intro_col:

            render_nav_button(
                label="케찹레터 소개",

                menu_name="intro",

                destination=(
                    "pages/7_소개글페이지.py"
                ),

                container_key="cu_intro",

                button_key="cu_intro_button",
            )

        # 맞춤정책 안내
        with policy_col:

            render_nav_button(
                label="맞춤정책 안내",

                menu_name="policy",

                destination=(
                    "pages/2_맞춤정책추천.py"
                ),

                container_key="cu_policy",

                button_key="cu_policy_button",
            )

        # Q&A 챗봇
        with faq_col:

            render_nav_button(
                label="Q&A(챗봇)",

                menu_name="faq",

                destination="app.py",

                container_key="cu_faq",

                button_key="cu_faq_button",
            )

        # 달 아이콘
        with moon_col:

            st.html("""
            <div class="cu-moon">
                ☾
            </div>
            """)

        # 로그인
        with login_col:

            if show_login:

                with st.container(key="cu_nav_login"):

                    if st.button(
                        "로그인",

                        key="cu_nav_login_button",

                        use_container_width=True,
                    ):

                        st.session_state[
                            "cu_login_view"
                        ] = "select"

                        if login_callback is not None:

                            login_callback()

                        else:

                            login_dialog()
