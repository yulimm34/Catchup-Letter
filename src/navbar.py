
import base64
import re
import streamlit as st
from src.supabase_client import get_supabase

# 1. SVG 아이콘 변환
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
<rect x="2.5" y="5" width="19" height="14"
rx="2" fill="none" stroke="#888888"
stroke-width="1.8"/>
<path d="M3.5 7L12 13.7L20.5 7"
fill="none" stroke="#888888" stroke-width="1.8"/>
</svg>
""")

# 3. 고양이 / 잠금 편지 일러스트
CAT_SVG = """
<svg viewBox="0 0 115 95"
xmlns="http://www.w3.org/2000/svg">
    <path
        d="M15 42 L22 15 Q25 7 33 18
        L41 25 Q52 21 64 25
        L74 14 Q82 7 87 21
        L95 47 Q102 75 78 84
        Q47 94 26 80 Q9 68 15 42Z"
        fill="white" stroke="#F00812"
        stroke-width="3.8"
        stroke-linecap="round"
        stroke-linejoin="round"/>
    <circle cx="44" cy="52" r="3" fill="#F00812"/>
    <circle cx="68" cy="52" r="3" fill="#F00812"/>
    <path
        d="M53 63 L60 63 L56.5 66
        M56.5 66 Q50 73 45 66
        M56.5 66 Q63 73 68 66"
        fill="none" stroke="#F00812"
        stroke-width="2.5"
        stroke-linecap="round"/>
    <circle cx="86" cy="73" r="13"
        fill="white" stroke="#F00812"
        stroke-width="3.5"/>
    <path d="M93 6 L88 18 M107 19 L98 27"
        fill="none" stroke="#F00812"
        stroke-width="4"
        stroke-linecap="round"/>
</svg>
"""


LOCK_SVG = """
<svg viewBox="0 0 180 175"
xmlns="http://www.w3.org/2000/svg">
    <circle cx="90" cy="88" r="69" fill="#FFF0F2"/>
    <path d="M38 75 L90 111 L142 75
        L142 143 L38 143 Z"
        fill="white" stroke="#F00812"
        stroke-width="4" stroke-linejoin="round"/>
    <path d="M38 143 L77 106 M142 143 L103 106"
        fill="none" stroke="#F00812"
        stroke-width="4"/>
    <rect x="54" y="37" width="72" height="68"
        rx="4" fill="white"
        stroke="#F00812" stroke-width="4"/>
    <rect x="76" y="62" width="28" height="26"
        rx="4" fill="white"
        stroke="#F00812" stroke-width="3.5"/>
    <path d="M82 62 V55 A8 8 0 0 1 98 55 V62"
        fill="none" stroke="#F00812"
        stroke-width="3.5"/>
    <circle cx="90" cy="73" r="3" fill="#F00812"/>
    <path d="M90 75 V81"
        stroke="#F00812" stroke-width="3"/>
    <path d="M139 35 L134 48
        M156 52 L145 60
        M20 108 L31 113
        M23 128 L34 124"
        fill="none" stroke="#F00812"
        stroke-width="4"
        stroke-linecap="round"/>
</svg>
"""

# 4. CSS
STYLE = """
<style>

/* 상단 네비게이션 */

.st-key-cu_nav {
    background: #FFFFFF !important;
    border-bottom: 1px solid #ECEAE7 !important;
    padding: 8px 5px !important;
    margin-bottom: 18px !important;
}

.st-key-cu_nav [data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 7px !important;
}

.st-key-cu_logo button,
.st-key-cu_intro button,
.st-key-cu_policy button,
.st-key-cu_faq button {
    position: relative !important;
    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    min-height: 40px !important;
    padding: 4px !important;
}

.st-key-cu_logo button p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
    font-size: 25px !important;
    font-weight: 950 !important;
    font-style: italic !important;
    white-space: nowrap !important;
}

.st-key-cu_intro button p,
.st-key-cu_policy button p,
.st-key-cu_faq button p {
    color: #242424 !important;
    -webkit-text-fill-color: #242424 !important;
    font-size: 13px !important;
    font-weight: 750 !important;
    white-space: nowrap !important;
}

/* 상단 메뉴 빨간 밑줄 */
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
    transition: transform .2s ease !important;
}

.st-key-cu_intro button:hover,
.st-key-cu_policy button:hover,
.st-key-cu_faq button:hover {
    background: transparent !important;
    border: none !important;
}

.st-key-cu_intro button:hover p,
.st-key-cu_policy button:hover p,
.st-key-cu_faq button:hover p,
.st-key-cu_intro button[kind="primary"] p,
.st-key-cu_policy button[kind="primary"] p,
.st-key-cu_faq button[kind="primary"] p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.st-key-cu_intro button:hover::after,
.st-key-cu_policy button:hover::after,
.st-key-cu_faq button:hover::after,
.st-key-cu_intro button[kind="primary"]::after,
.st-key-cu_policy button[kind="primary"]::after,
.st-key-cu_faq button[kind="primary"]::after {
    transform: scaleX(1) !important;
}

/* 상단 로그인 / 로그아웃 */
.st-key-cu_nav_login button,
.st-key-cu_nav_logout button,
.st-key-cu_nav_mypage button {
    min-height: 35px !important;
    background: #FFFFFF !important;
    border: 1px solid #DDDDDD !important;
    border-radius: 99px !important;
    box-shadow: none !important;
}

.st-key-cu_nav_login button p,
.st-key-cu_nav_logout button p,
.st-key-cu_nav_mypage button p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
    font-size: 13px !important;
    font-weight: 750 !important;
}

.st-key-cu_nav_login button:hover,
.st-key-cu_nav_logout button:hover,
.st-key-cu_nav_mypage button:hover {
    background: #FFF1F2 !important;
    border-color: #E92825 !important;
}

.st-key-cu_nav_login button:hover p,
.st-key-cu_nav_logout button:hover p,
.st-key-cu_nav_mypage button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.cu-moon {
    color: #555555;
    font-size: 23px;
    text-align: center;
}

/* 검은색 이중 팝업 프레임 제거 - 기존 유지 */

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

div[data-testid="stDialog"] section[role="dialog"] {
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
    box-shadow: 0 14px 40px rgba(61,28,45,.18) !important;
    overflow: hidden !important;
}

div[data-testid="stDialog"]
section[role="dialog"]:has(.cu-recovery-marker) {
    height: min(730px, calc(100dvh - 28px)) !important;
    min-height: 0 !important;
    max-height: calc(100dvh - 28px) !important;
}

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

div[data-testid="stDialog"]
section[role="dialog"]:has(.cu-recovery-marker)
[data-testid="stDialogContent"] {
    height: 100% !important;
    max-height: 100% !important;
    padding: 5px 23px 20px !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    scrollbar-width: none !important;
}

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
    gap: .55rem !important;
}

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

/* 아이디 / 비밀번호 찾기 */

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

.st-key-cu_tab_id button,
.st-key-cu_tab_password button {
    width: 100% !important;
    min-height: 53px !important;
    background: #F2F2F5 !important;
    border: 1px solid #DDDDDD !important;
    border-radius: 12px !important;
    box-shadow: none !important;
}

.st-key-cu_tab_id button p,
.st-key-cu_tab_password button p {
    color: #444444 !important;
    -webkit-text-fill-color: #444444 !important;
    font-size: 16px !important;
    font-weight: 850 !important;
}

.st-key-cu_tab_id button[kind="primary"],
.st-key-cu_tab_password button[kind="primary"] {
    background: #FFF1F3 !important;
    border: 1.5px solid #F00812 !important;
}

.st-key-cu_tab_id button[kind="primary"] p,
.st-key-cu_tab_password button[kind="primary"] p {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
}

.st-key-cu_tab_id button:hover,
.st-key-cu_tab_password button:hover {
    background: #FFF1F3 !important;
    border-color: #E92825 !important;
}

.st-key-cu_tab_id button:hover p,
.st-key-cu_tab_password button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.cu-method-heading {
    display: flex;
    align-items: center;
    gap: 9px;
    margin: 13px 0 6px;
}

.cu-method-pill {
    background: #FFE2E6;
    color: #F4403D;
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

.st-key-cu_method_email button,
.st-key-cu_method_phone button {
    min-height: 46px !important;
    background: #F5F5F6 !important;
    border: none !important;
    border-radius: 12px !important;
    padding: 8px 14px !important;
    justify-content: flex-start !important;
    box-shadow: none !important;
}

.st-key-cu_method_email button p,
.st-key-cu_method_phone button p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
    font-size: 14px !important;
    font-weight: 800 !important;
}

.st-key-cu_method_email button[kind="primary"],
.st-key-cu_method_phone button[kind="primary"],
.st-key-cu_method_email button:hover,
.st-key-cu_method_phone button:hover {
    background: #FFF0F2 !important;
}

.st-key-cu_method_email button:hover p,
.st-key-cu_method_phone button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

/* 팝업 입력창 */
div[data-testid="stDialog"]
[data-testid="stTextInput"] [data-baseweb="input"] {
    background: #FFFFFF !important;
    border: 1px solid #DDE0E4 !important;
    border-radius: 11px !important;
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

/* 이메일 편지 아이콘 */
[data-testid="stDialog"]
[data-testid="stTextInput"]:has(input[aria-label="가입한 이메일"])
[data-baseweb="input"],
[data-testid="stDialog"]
[data-testid="stTextInput"]:has(input[aria-label="비밀번호 찾기 이메일"])
[data-baseweb="input"] {
    position: relative !important;
}

[data-testid="stDialog"]
[data-testid="stTextInput"]:has(input[aria-label="가입한 이메일"])
[data-baseweb="input"]::before,
[data-testid="stDialog"]
[data-testid="stTextInput"]:has(input[aria-label="비밀번호 찾기 이메일"])
[data-baseweb="input"]::before {
    content: "" !important;
    position: absolute !important;
    left: 13px !important;
    top: 50% !important;
    transform: translateY(-50%) !important;
    width: 22px !important;
    height: 22px !important;
    background-image: url("__EMAIL_ICON__") !important;
    background-size: contain !important;
    background-position: center !important;
    background-repeat: no-repeat !important;
    z-index: 2 !important;
    pointer-events: none !important;
}

[data-testid="stDialog"]
[data-testid="stTextInput"]:has(input[aria-label="가입한 이메일"]) input,
[data-testid="stDialog"]
[data-testid="stTextInput"]:has(input[aria-label="비밀번호 찾기 이메일"]) input {
    padding-left: 43px !important;
}

/* 잠금 편지 그림 */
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

/* 찾기 제출 버튼 */
.st-key-cu_recovery_submit button {
    width: 100% !important;
    min-height: 52px !important;
    background: #F00812 !important;
    border: none !important;
    border-radius: 99px !important;
    margin-top: 10px !important;
    box-shadow: none !important;
}

.st-key-cu_recovery_submit button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-size: 18px !important;
    font-weight: 900 !important;
}

.st-key-cu_recovery_submit button:hover {
    background: #F4403D !important;
}

.st-key-cu_recovery_back button {
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
    min-height: 28px !important;
}

.st-key-cu_recovery_back button p {
    color: #888888 !important;
    -webkit-text-fill-color: #888888 !important;
    font-size: 12px !important;
}

.st-key-cu_recovery_back button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

/* 로그인 메인 */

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

/* 로그인 버튼 아이콘 */
.st-key-cu_social_kakao button,
.st-key-cu_social_google button,
.st-key-cu_social_apple button,
.st-key-cu_social_email button {
    position: relative !important;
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

.st-key-cu_social_kakao button::before {
    background-image: url("__KAKAO_ICON__") !important;
}

.st-key-cu_social_google button::before {
    background-image: url("__GOOGLE_ICON__") !important;
}

.st-key-cu_social_apple button::before {
    background-image: url("__APPLE_ICON__") !important;
}

.st-key-cu_social_email button::before {
    background-image: url("__EMAIL_ICON__") !important;
}

/* 로그인 버튼 빨간 hover */
.st-key-cu_social_kakao button:hover,
.st-key-cu_social_google button:hover,
.st-key-cu_social_apple button:hover,
.st-key-cu_social_email button:hover {
    background: #E92825 !important;
    border-color: #E92825 !important;
}

.st-key-cu_social_kakao button:hover p,
.st-key-cu_social_google button:hover p,
.st-key-cu_social_apple button:hover p,
.st-key-cu_social_email button:hover p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

.st-key-cu_social_kakao button:hover::before,
.st-key-cu_social_google button:hover::before,
.st-key-cu_social_apple button:hover::before,
.st-key-cu_social_email button:hover::before {
    filter: brightness(0) invert(1) !important;
}

/* 회원가입 및 계정 찾기 */
.st-key-cu_footer_signup button,
.st-key-cu_footer_find button {
    background: transparent !important;
    border: none !important;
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

.st-key-cu_footer_signup button:hover p,
.st-key-cu_footer_find button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

/* 이메일 로그인 제출 */
.st-key-cu_login_submit button {
    background: #E92825 !important;
    border: none !important;
    border-radius: 10px !important;
    min-height: 47px !important;
    box-shadow: none !important;
}

.st-key-cu_login_submit button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 850 !important;
}

.st-key-cu_login_submit button:hover {
    background: #F4403D !important;
}

/* 모바일 */
@media (max-width: 480px) {
    div[data-testid="stDialog"]
    > div:has(> section[role="dialog"]) {
        width: calc(100vw - 24px) !important;
        max-width: calc(100vw - 24px) !important;
        flex-basis: calc(100vw - 24px) !important;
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


/* 이메일 로그인 제목 */
div[data-testid="stDialog"] h3 {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
    opacity: 1 !important;
}

/* 이메일, 비밀번호 라벨 */
div[data-testid="stDialog"]
[data-testid="stWidgetLabel"],
div[data-testid="stDialog"]
[data-testid="stWidgetLabel"] p,
div[data-testid="stDialog"]
[data-testid="stTextInput"] label,
div[data-testid="stDialog"]
[data-testid="stTextInput"] label p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
    opacity: 1 !important;
}

/* 다른 로그인 방식 버튼 - 기본 상태 */
div[data-testid="stDialog"]
.st-key-cu_login_back_button button {
    background-color: #151820 !important;
    border: 1px solid #343741 !important;
    box-shadow: none !important;
}

/* 다른 로그인 방식 버튼 - 마우스 올렸을 때 */
div[data-testid="stDialog"]
.st-key-cu_login_back_button button:hover,
div[data-testid="stDialog"]
.st-key-cu_login_back_button button:focus,
div[data-testid="stDialog"]
.st-key-cu_login_back_button button:active {
    background-color: #151820 !important;
    border-color: #343741 !important;
    box-shadow: none !important;
}

/* 버튼 글씨 색상 고정 */
div[data-testid="stDialog"]
.st-key-cu_login_back_button button p,
div[data-testid="stDialog"]
.st-key-cu_login_back_button button:hover p,
div[data-testid="stDialog"]
.st-key-cu_login_back_button button:focus p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    opacity: 1 !important;
}


</style>
"""

# 5. CSS 내부 이미지 주소 연결
STYLE = (
    STYLE
    .replace("__KAKAO_ICON__", KAKAO_ICON)
    .replace("__GOOGLE_ICON__", GOOGLE_ICON)
    .replace("__APPLE_ICON__", APPLE_ICON)
    .replace("__EMAIL_ICON__", EMAIL_ICON)
)

# 6. 세션 상태 초기화
def init_navbar_state():

    defaults = {
        "cu_login_view": "select",
        "cu_recovery_tab": "id",
        "cu_recovery_method": "email",
        "catchup_active_nav": "",
        "cu_logged_in": False,
        "cu_user_id": None,
        "cu_user_email": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

# 7. Supabase 인증 함수
def sign_in_with_email(email, password):
    """
    Supabase Auth 이메일 로그인.
    비밀번호를 직접 DB에 저장하지 않는다.
    """

    supabase = get_supabase()

    response = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password,
    })

    if response.user is None or response.session is None:
        raise ValueError("로그인 인증에 실패했습니다.")

    # 인증된 Supabase 사용자 정보만 저장
    st.session_state["cu_logged_in"] = True
    st.session_state["cu_user_id"] = response.user.id
    st.session_state["cu_user_email"] = response.user.email

    return response


def get_current_user():
    """
    로그인된 사용자를 Supabase Auth로 확인한다.
    단순 session_state의 ID만으로 인증하지 않는다.
    """

    init_navbar_state()

    if not st.session_state["cu_logged_in"]:
        return None

    try:
        supabase = get_supabase()
        response = supabase.auth.get_user()
        user = response.user

        if user is None:
            return None

        # 현재 검증된 사용자와 세션 정보 비교
        if user.id != st.session_state["cu_user_id"]:
            return None

        return user

    except Exception:
        return None


def sign_out_user():
    """
    현재 Streamlit 세션에서 로그아웃.
    다른 기기의 세션은 유지한다.
    """

    try:
        supabase = get_supabase()

        # local: 현재 세션만 로그아웃
        supabase.auth.sign_out({
            "scope": "local"
        })

    except Exception:
        # 서버 로그에 상세 오류를 남기되
        # 화면에는 개인정보를 노출하지 않음
        import logging
        logging.exception("Supabase 로그아웃 오류")

    finally:
        # 화면의 로그인 상태를 비운다
        st.session_state["cu_logged_in"] = False
        st.session_state["cu_user_id"] = None
        st.session_state["cu_user_email"] = None
        st.session_state["cu_login_view"] = "select"

        # 사용자 인증 정보를 가진 클라이언트를 폐기
        st.session_state.pop("supabase_client", None)

        # 기존 입력한 비밀번호도 제거
        st.session_state.pop("cu_login_password", None)

# 8. 팝업 전환 함수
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

# 9. 아이디 / 비밀번호 찾기 헤더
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

    render_recovery_header(tab)

    # 동일한 팝업 안의 두 탭
    col_id, col_pw = st.columns(2, gap="small")

    with col_id:
        with st.container(key="cu_tab_id"):
            st.button(
                "아이디 찾기",
                key="cu_tab_id_button",
                type=(
                    "primary" if tab == "id"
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
                    "primary" if tab == "password"
                    else "secondary"
                ),
                use_container_width=True,
                on_click=change_recovery_tab,
                args=("password",),
            )
    
    # 아이디 찾기
    if tab == "id":

        method = st.session_state["cu_recovery_method"]

        st.html("""
        <div class="cu-method-heading">
            <span class="cu-method-pill">방법 1</span>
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
                    "primary" if method == "email"
                    else "secondary"
                ),
                use_container_width=True,
                on_click=change_recovery_method,
                args=("email",),
            )

        if method == "email":
            st.text_input(
                "가입한 이메일",
                key="cu_find_id_email",
                placeholder="이메일 주소를 입력해주세요.",
                label_visibility="collapsed",
            )

        st.html("""
        <div class="cu-separator"></div>
        <div class="cu-method-heading">
            <span class="cu-method-pill">방법 2</span>
        </div>
        """)

        with st.container(key="cu_method_phone"):
            st.button(
                (
                    "🔴 가입한 휴대폰으로 찾기"
                    if method == "phone"
                    else "◯ 가입한 휴대폰으로 찾기"
                ),
                key="cu_method_phone_button",
                type=(
                    "primary" if method == "phone"
                    else "secondary"
                ),
                use_container_width=True,
                on_click=change_recovery_method,
                args=("phone",),
            )

        if method == "phone":
            st.text_input(
                "가입한 휴대폰 번호",
                key="cu_find_id_phone",
                placeholder="01012345678",
                label_visibility="collapsed",
            )

        with st.container(key="cu_recovery_submit"):
            submitted = st.button(
                "아이디 찾기",
                key="cu_find_id_submit",
                use_container_width=True,
            )

        if submitted:
            if method == "email":
                email = st.session_state.get(
                    "cu_find_id_email", ""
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
                        "이메일 형식이 확인되었습니다. "
                        "계정 조회 및 본인확인 기능은 "
                        "추후 연결됩니다."
                    )

            else:
                phone = re.sub(
                    r"\D", "",
                    st.session_state.get(
                        "cu_find_id_phone", ""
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
                        "휴대폰 본인인증 기능은 "
                        "아직 연결되지 않았습니다."
                    )

    # 비밀번호 찾기
    else:
        st.html(f"""
        <div class="cu-lock-art">
            {LOCK_SVG}
        </div>
        <div class="cu-field-title">
            이메일
        </div>
        """)

        st.text_input(
            "비밀번호 찾기 이메일",
            key="cu_find_password_email",
            placeholder=(
                "가입 시 등록한 이메일 주소를 입력해주세요."
            ),
            label_visibility="collapsed",
        )

        with st.container(key="cu_recovery_submit"):
            submitted = st.button(
                "비밀번호 초기화",
                key="cu_find_password_submit",
                use_container_width=True,
            )

        if submitted:
            email = st.session_state.get(
                "cu_find_password_email", ""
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
                    "이메일 주소 형식이 확인되었습니다. "
                    "비밀번호 재설정 메일 기능은 "
                    "추후 연결됩니다."
                )

    with st.container(key="cu_recovery_back"):
        st.button(
            "← 로그인으로 돌아가기",
            key="cu_recovery_back_button",
            use_container_width=True,
            on_click=change_login_view,
            args=("select",),
        )

# 11. 실제 로그인 팝업
@st.dialog(" ", width="small")
def login_dialog():

    init_navbar_state()

    view = st.session_state["cu_login_view"]

    # 같은 팝업에서 계정 찾기 표시
    if view == "find":
        render_recovery_screen()
        return

    st.html("""
    <div class="cu-login-brand">
        <strong>CATCH UP</strong>
        <p>가장 쉬운 뉴스 브리핑</p>
    </div>
    """)

    # 로그인 방식 선택
    if view == "select":

        social_buttons = [
            ("kakao", "카카오로 3초 만에 시작하기"),
            ("google", "Google로 로그인"),
            ("apple", "Apple로 로그인"),
        ]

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
                        "소셜 로그인은 아직 준비 중입니다. "
                        "이메일 로그인은 이용할 수 있어요."
                    )

        with st.container(key="cu_social_email"):
            st.button(
                "이메일로 로그인",
                key="cu_social_email_button",
                use_container_width=True,
                on_click=change_login_view,
                args=("email",),
            )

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
            ">|</div>
            """)

        with col2:
            with st.container(key="cu_footer_find"):
                st.button(
                    "계정/비밀번호 찾기",
                    key="cu_footer_find_button",
                    use_container_width=True,
                    on_click=open_recovery,
                )

    # 이메일 로그인 - Supabase Auth 연결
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
            submitted = st.button(
                "로그인",
                key="cu_login_submit_button",
                use_container_width=True,
            )

        if submitted:

            email = st.session_state.get(
                "cu_login_email", ""
            ).strip().lower()

            password = st.session_state.get(
                "cu_login_password", ""
            )

            if not re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                email,
            ):
                st.warning(
                    "올바른 이메일 주소를 입력해 주세요."
                )

            elif not password:
                st.warning(
                    "비밀번호를 입력해 주세요."
                )

            else:
                try:
                    with st.spinner("로그인 중입니다..."):
                        sign_in_with_email(
                            email,
                            password,
                        )

                    # 비밀번호를 세션 상태에서 제거
                    st.session_state.pop(
                        "cu_login_password", None
                    )

                    # 전체 화면을 갱신하고 팝업 종료
                    st.rerun()

                except Exception:
                    st.error(
                        "로그인하지 못했습니다. "
                        "이메일과 비밀번호를 확인하고, "
                        "이메일 인증을 완료했는지 확인해 주세요."
                    )

        st.button(
            "← 다른 로그인 방식",
            key="cu_login_back_button",
            use_container_width=True,
            on_click=change_login_view,
            args=("select",),
        )

# 12. 메뉴 이동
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
                "primary" if active
                else "secondary"
            ),
            use_container_width=True,
        ):
            st.session_state[
                "catchup_active_nav"
            ] = menu_name

            st.switch_page(destination)

# 13. 상단바
def render_navbar(
    show_login=True,
    login_callback=None,
):

    init_navbar_state()
    st.html(STYLE)

    # 현재 사용자 인증 확인
    user = get_current_user()

    if st.session_state["cu_logged_in"] and user is None:
        # 더 이상 유효하지 않은 세션이라면
        # 화면에서 로그인 상태를 제거
        sign_out_user()

    logged_in = user is not None

    with st.container(key="cu_nav"):

        if logged_in:
            widths = [
                1.3, 1.2, 1.2,
                5.1, 1.0, 1.0,
            ]
        else:
            widths = [
                1.3, 1.2, 1.2,
                6.1, 1.0,
            ]

        cols = st.columns(
            widths,
            gap="small",
            vertical_alignment="center",
        )

        logo_col = cols[0]
        intro_col = cols[1]
        policy_col = cols[2]

        # 로고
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

        # 소개
        with intro_col:
            render_nav_button(
                label="케찹레터 소개",
                menu_name="intro",
                destination="pages/7_소개글페이지.py",
                container_key="cu_intro",
                button_key="cu_intro_button",
            )

        # 맞춤정책
        with policy_col:
            render_nav_button(
                label="맞춤정책 안내",
                menu_name="policy",
                destination="pages/2_맞춤정책추천.py",
                container_key="cu_policy",
                button_key="cu_policy_button",
            )


        # 로그인 전
        if not logged_in:

            with cols[4]:

                if show_login:
                    with st.container(
                        key="cu_nav_login"
                    ):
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

        # 로그인 후
        else:

            # 마이페이지
            with cols[4]:

                with st.container(
                    key="cu_nav_mypage"
                ):
                    if st.button(
                        "마이페이지",
                        key="cu_nav_mypage_button",
                        use_container_width=True,
                    ):
                        st.session_state[
                            "catchup_active_nav"
                        ] = "mypage"

                        st.switch_page("pages/6_마이페이지.py")

            # 로그아웃
            with cols[5]:

                with st.container(
                    key="cu_nav_logout"
                ):
                    if st.button(
                        "로그아웃",
                        key="cu_nav_logout_button",
                        use_container_width=True,
                    ):
                        sign_out_user()
                        st.rerun()
