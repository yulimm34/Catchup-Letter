# 첫 화면
from pathlib import Path
from textwrap import dedent
from html import escape
import base64 

import streamlit as st
import streamlit.components.v1 as components

from src.navbar import render_navbar


# 1. 페이지 기본 설정
st.set_page_config(
    page_title="CATCH-UP | 청년정책 뉴스레터",
    page_icon="💌",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ROOT = Path(__file__).resolve().parent
CSS_FILE = ROOT / "css" / "style.css"

# 이미지 폴더 (cat_welcome.png 위치에 맞게 폴더명 수정)
IMG_DIR = ROOT / "images"


def img_base64(filename):
    """로컬 이미지를 HTML에 넣을 수 있게 base64로 변환"""
    path = IMG_DIR / filename
    if not path.exists():
        return ""
    return base64.b64encode(path.read_bytes()).decode()


# 2. HTML 출력 함수
def html(content):
    
    # HTML 들여쓰기로 인해 코드 블록이 생기는 문제 방지.
    content = dedent(content).strip()

    content = " ".join(
        line.strip()
        for line in content.splitlines()
        if line.strip()
    )

    st.markdown(
        content,
        unsafe_allow_html=True,
    )

# 3. 기존 CSS 불러오기
if CSS_FILE.exists():

    css_content = CSS_FILE.read_text(
        encoding="utf-8"
    )

    st.markdown(
        f"<style>{css_content}</style>",
        unsafe_allow_html=True,
    )

# 4. 홈페이지 전용 CSS
st.markdown("""
<style>

/* 공통 색상 */

:root {
    --catchup-red: #E92825;
    --catchup-red-dark: #F4403D;
    --catchup-black: #292929;
    --catchup-gray: #707070;
    --catchup-background: #FFFFFF;
    --catchup-pink: #FFF0F0;
}

.stApp {
    background: #FFFFFF !important;
    color: #292929 !important;
}

/* 본문 너비 */
.block-container {
    max-width: 100% !important;
    padding-left: 8vw !important;
    padding-right: 8vw !important;
    padding-top: 0px !important;
    padding-bottom: 24px !important;
}

/* CSS 를 불러오는 보이지 않는 칸이 공간을 차지하지 않게 */
[data-testid="stElementContainer"]:has(style),
.element-container:has(style) {
    display: none !important;
}

/* 제목 옆에 자동으로 붙는 링크 아이콘 숨기기 */
[data-testid="stHeaderActionElements"],
.stMarkdown h1 a[href^="#"],
.stMarkdown h2 a[href^="#"],
.stMarkdown h3 a[href^="#"] {
    display: none !important;
}

/* 기본 Streamlit 사이드바 숨김 */
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"],
[data-testid="stHeader"],
[data-testid="stDecoration"] {
    display: none !important;
}


/* 1. 히어로 섹션 */

.catchup-new-hero {
    width: 100%;
    padding: 32px 16px 16px;
    text-align: center;
}

.catchup-new-hero h1 {
    margin: 0;

    color: #292929;

    font-size: clamp(35px, 4.6vw, 59px);
    font-weight: 900;

    letter-spacing: -2.5px;
    line-height: 1.28;

    word-break: keep-all;
}

.catchup-new-hero .red-text {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    font-weight: 950;
}

.catchup-new-hero p {
    margin: 22px 0 0;

    font-size: 17px;
    font-weight: 450;

    color: #555555;
    line-height: 1.85;

    word-break: keep-all;
}


/* 2. 관심 분야 버튼 */

.catchup-category-heading {
    text-align: center;
    color: #8A8581;

    font-size: 13px;
    font-weight: 650;

    margin: 15px 0 12px;
}

.st-key-home_categories {
    max-width: 930px;
    margin: 0 auto;
}

.st-key-home_categories
[data-testid="stHorizontalBlock"] {
    gap: 9px !important;
}

[class*="st-key-home_category_"] button {
    background: #FFFFFF !important;

    border: 1px solid #E1DEDC !important;
    border-radius: 100px !important;

    min-height: 45px !important;

    padding: 5px 10px !important;

    box-shadow: none !important;

    transition:
        background-color .18s ease,
        border-color .18s ease,
        transform .18s ease !important;
}

[class*="st-key-home_category_"] button p {
    color: #343434 !important;
    -webkit-text-fill-color: #343434 !important;

    font-size: 12px !important;
    font-weight: 700 !important;

    white-space: nowrap !important;
}

[class*="st-key-home_category_"] button:hover {
    background: #FFF0F0 !important;
    border-color: #E92825 !important;

    transform: translateY(-2px);
}

[class*="st-key-home_category_"] button:hover p {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}


/* 3. 메인 정책 추천 버튼 */

.st-key-home-cta {
    max-width: 350px;
    margin: 28px auto 18px;
}

.st-key-home-cta button,
.st-key-home-cta button[kind="primary"] {
    width: 100% !important;
    min-height: 58px !important;

    background: #F4403D !important;
    border: 1px solid #F4403D !important;

    border-radius: 13px !important;
    box-shadow: none !important;

    transition:
        background-color .18s ease,
        transform .18s ease !important;
}

.st-key-home-cta button p,
.st-key-home-cta button span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;

    font-size: 17px !important;
    font-weight: 800 !important;
}

.st-key-home-cta button:hover {
    background: #D73836 !important;
    border-color: #D73836 !important;

    transform: translateY(-2px);
}


/* 4. 기존 움직이는 정책 키워드 */

.catchup-ticker-section {
    margin: 45px 0 60px;
    padding: 23px 0;

    background: transparent;
    border-radius: 13px;

    overflow: hidden;
}

.catchup-ticker-title {
    display: flex;
    align-items: center;
    justify-content: center;

    gap: 9px;

    color: #292929;
    font-size: 15px;
    font-weight: 800;

    margin-bottom: 16px;
}

.catchup-ticker-title span {
    color: #E92825;
    font-size: 20px;
}

/* 기존 애니메이션 구조 유지 */
.catchup-ticker {
    overflow: hidden;
    width: 100%;
}

.ticker-row {
    display: flex;

    width: max-content;
    gap: 0px;

    margin: 12px 0;

    animation: ticker-scroll 60s linear infinite;
}

.ticker-row.reverse {
    animation-direction: reverse;
}

.ticker-group {
    display: flex;
    flex-shrink: 0;
    gap: 12px;
    padding-right: 12px;
}

.ticker-tag {
    display: inline-flex;
    align-items: center;

    white-space: nowrap;

    background: #FFFFFF;

    color: #454545;
    border: 1px solid #9A9A9A;

    border-radius: 100px;

    padding: 7px 19px;

    font-size: 13px;
    font-weight: 650;

    box-shadow: 0 2px 7px rgba(0,0,0,.035);
}

.ticker-tag .ticker-check {
    color: #E92825;
    margin-right: 6px;
}

@keyframes ticker-scroll {
    from {
        transform: translateX(0);
    }

    to {
        transform: translateX(-50%);
    }
}

/* 마우스를 올리면 잠시 정지 */
.catchup-ticker:hover .ticker-row {
    animation-play-state: paused;
}


/* 5. CATCH UP 뉴스레터 소개 */

.catchup-intro-section {
    padding: 27px 0 65px;
}

.catchup-section-title {
    text-align: center;

    color: #292929;

    font-size: clamp(25px, 3vw, 37px);
    font-weight: 900;

    letter-spacing: -1.5px;
    line-height: 1.4;

    word-break: keep-all;
}

.catchup-section-title .red-text {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.catchup-feature-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;

    max-width: 820px;
    margin: 38px auto 0;

    align-items: stretch;
}

.catchup-feature {
    text-align: center;
    padding: 10px 30px 16px;
}

.catchup-feature + .catchup-feature {
    border-left: 1px solid #E0DADA;
}

.catchup-feature-icon {
    display: flex;
    justify-content: center;
    align-items: center;

    width: 66px;
    height: 66px;

    margin: 0 auto 16px;

    border-radius: 50%;

    color: #E92825;
    background: #FFECEC;
}

.catchup-feature-icon svg {
    width: 32px;
    height: 32px;

    fill: none;

    stroke: currentColor;
    stroke-width: 1.8;

    stroke-linecap: round;
    stroke-linejoin: round;
}

.catchup-feature-title {
    color: #292929;

    font-size: 20px;
    font-weight: 850;

    margin-bottom: 12px;
}

.catchup-feature-desc {
    color: #666666;

    font-size: 15px;
    line-height: 1.75;

    word-break: keep-all;
}


/* 6. 관심 정책 발견 카드 */

.catchup-discovery {
    display: grid;
    grid-template-columns: 1fr 1fr;

    gap: 30px;
    align-items: center;

    background: #FFF0F0;

    border-radius: 20px;

    padding: 40px 42px;
    margin: 20px 0 72px;
}

.catchup-discovery-copy {
    padding-right: 25px;
}

.catchup-discovery-copy h2 {
    color: #292929;

    font-size: clamp(23px, 2.3vw, 29px);
    font-weight: 850;

    letter-spacing: -1px;
    line-height: 1.45;

    margin: 0 0 17px;

    word-break: keep-all;
}

.catchup-discovery-copy p {
    color: #666666;

    font-size: 15px;
    line-height: 1.8;

    margin: 0;
    word-break: keep-all;
}

.catchup-discovery-preview {
    border-left: 1px solid #E6CDCD;

    padding-left: 33px;
    min-width: 0;
}

.catchup-preview-search {
    display: flex;
    align-items: center;
    justify-content: space-between;

    background: #FFFFFF;

    border: 1px solid #E2DEDE;
    border-radius: 100px;

    padding: 12px 17px;
    margin-bottom: 14px;

    color: #777777;
    font-size: 13px;
}

.catchup-preview-search svg {
    width: 20px;
    height: 20px;

    stroke: #353535;
    fill: none;
    stroke-width: 2;
}

.catchup-policy-preview {
    overflow: hidden;

    border: 1px solid #8D8D8D;
    border-radius: 14px;

    background: #FFFFFF;
}

.catchup-policy-preview-head {
    display: flex;
    align-items: center;
    gap: 10px;

    background: #333333;
    color: #FFFFFF;

    padding: 12px 16px;

    font-size: 15px;
    font-weight: 750;
}

.catchup-policy-preview-head svg {
    width: 20px;
    height: 20px;

    stroke: #FFFFFF;
    fill: none;
    stroke-width: 1.8;
}

.catchup-policy-preview-body {
    padding: 17px 18px;
}

.catchup-policy-preview-body strong {
    display: block;

    color: #292929;

    font-size: 15px;
    font-weight: 800;

    margin-bottom: 7px;
}

.catchup-policy-preview-body p {
    color: #777777;
    font-size: 13px;
    margin: 0;
}


/* 실제 검색 입력 영역 */
.st-key-home-search-area {
    margin: -43px 0 58px;
}

.st-key-home-search-area
[data-testid="stTextInput"] input {
    background: #FFFFFF !important;
    color: #292929 !important;
    -webkit-text-fill-color: #292929 !important;

    border-radius: 10px !important;
}

.st-key-home-search-button button {
    background: #E92825 !important;

    border: 1px solid #E92825 !important;
    border-radius: 9px !important;

    min-height: 42px !important;
}

.st-key-home-search-button button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}


/* 7. 데이터와 AI 소개 */

.catchup-ai-section {
    padding: 26px 12px 74px;
    text-align: center;
}

.catchup-ai-section h2 {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    font-size: 44px;
    font-weight: 900;
    line-height: 1.4;
    text-align: center;
    margin: 0 0 22px;
}

.catchup-ai-section h2 span.ai-title-red {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;
}

.catchup-ai-section p {
    color: #666666;
    font-size: 15px;
    line-height: 1.9;
    text-align: center;
    margin: 0 0 22px;
}


/* 7-1. 하단 CTA */

.st-key-home-bottom-cta {
    width: 100%;
    max-width: 1040px;
    margin: 40px auto 8px;   /* 위쪽 40px: 설명 글과 박스 사이 여백 */
    box-sizing: border-box;

    background: #FFFFFF;
    border: 1px solid #D9D9D9;
    border-radius: 20px;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.06);
    padding: 26px 48px;
}

.bottom-cta-cat {
    position: relative;
    width: 150px;
    height: 150px;
    margin: 0 auto;
}

.bottom-cta-cat img {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: contain;
    mix-blend-mode: multiply;   /* 이미지 흰 배경을 분홍 배경에 녹여줌 */
}

/* 고양이가 든 팻말 안 문구 */
.bottom-cta-sign {
    position: absolute;
    left: 12.5%;
    width: 70%;
    top: 64%;
    height: 28%;

    display: flex;
    align-items: center;
    justify-content: center;

    color: #E92825;
    font-size: 16px;
    font-weight: 900;
    letter-spacing: 0.5px;
}

.bottom-cta-title {
    margin: 0 0 8px;

    color: #292929;
    font-size: clamp(22px, 2.2vw, 28px);
    font-weight: 900;
    letter-spacing: -0.8px;
    line-height: 1.4;

    word-break: keep-all;
}

.bottom-cta-desc {
    margin: 0;

    color: #666666;
    font-size: 15px;
    line-height: 1.75;

    word-break: keep-all;
}

.st-key-home-bottom-cta-btn button {
    width: 100% !important;
    min-height: 56px !important;

    background: #F4403D !important;
    border: 1px solid #F4403D !important;
    border-radius: 13px !important;
    box-shadow: none !important;

    transition:
        background-color .18s ease,
        transform .18s ease !important;
}

.st-key-home-bottom-cta-btn button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-size: 16px !important;
    font-weight: 800 !important;
    white-space: nowrap !important;
}

.st-key-home-bottom-cta-btn button:hover {
    background: #D73836 !important;
    border-color: #D73836 !important;
    transform: translateY(-2px);
}

@media (max-width: 768px) {
    .st-key-home-bottom-cta {
        padding: 28px 20px;
    }
    .bottom-cta-copy {
        text-align: center;
    }
}

/* 세 번째 화면이 나타날 때 CTA도 아래에서 올라오게 (기존 효과와 동일) */
@media (prefers-reduced-motion: no-preference) {
    html.catchup-motion-ready .st-key-home-screen-three .st-key-home-bottom-cta {
        opacity: 0;
        transform: translate3d(0, 75px, 0);
        transition: opacity .75s ease .15s,
                    transform .9s cubic-bezier(.20,.82,.24,1) .15s;
    }
    html.catchup-motion-ready .catchup-visible .st-key-home-bottom-cta {
        opacity: 1;
        transform: translate3d(0, 0, 0);
    }
}


/* 8. 기존 푸터 */

.home-footer {
    color: #8D988F;

    font-size: 12px;
    text-align: center;

    padding: 60px 0 20px;
}


/* 9. 모바일 대응 */

@media(max-width: 768px) {

    .block-container {
        padding-top: 20px !important;
    }

    .catchup-new-hero {
        padding: 34px 10px 12px;
    }

    .catchup-new-hero h1 {
        font-size: 35px;
        letter-spacing: -1.4px;
    }

    .catchup-new-hero p {
        font-size: 14px;
    }

    [class*="st-key-home_category_"] button {
        min-height: 39px !important;
        padding: 4px !important;
    }

    [class*="st-key-home_category_"] button p {
        font-size: 10px !important;
    }

    .catchup-ticker-section {
        margin: 30px 0 40px;
    }

    .ticker-tag {
        font-size: 12px;
        padding: 10px 15px;
    }

    .catchup-feature-grid {
        grid-template-columns: 1fr;
        gap: 18px;
    }

    .catchup-feature + .catchup-feature {
        border-left: none;
        border-top: 1px solid #E0DADA;
        padding-top: 28px;
    }

    .catchup-discovery {
        grid-template-columns: 1fr;

        padding: 28px 20px;
        gap: 25px;
    }

    .catchup-discovery-preview {
        border-left: none;
        border-top: 1px solid #E6CDCD;

        padding-left: 0;
        padding-top: 24px;
    }

    .catchup-discovery-copy {
        padding-right: 0;
    }

    .catchup-ai-section {
        padding-bottom: 45px;
    }
}


/* 화면별 구간 분리: 1화면(추천 버튼), 2화면(서비스 소개), 3화면(AI 소개) */
.st-key-home-screen-one,
.st-key-home-screen-two,
.st-key-home-screen-three {
    width: 100%;
    box-sizing: border-box;
}

/* 상단 내비게이션을 고려하여 첫 화면만 높이를 조금 줄임 */
.st-key-home-screen-one {
    min-height: calc(100dvh - 82px);
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 12px 0 24px;
}

.st-key-home-screen-two {
    min-height: 100dvh;
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 30px 0;
}

.st-key-home-screen-three {
    min-height: 100dvh;
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 32px 0;
}

/* 소개 화면 내부의 과도한 세로 여백 축소 */
.st-key-home-screen-two .catchup-intro-section {
    padding: 12px 0 30px;
}
.st-key-home-screen-two .catchup-feature-grid {
    margin-top: 24px;
}
.st-key-home-screen-two .catchup-discovery {
    margin: 12px 0 0;
    padding: 30px 38px;
}
.st-key-home-screen-one .catchup-new-hero {
    padding-top: 12px;
}
.st-key-home-screen-one .catchup-ticker-section {
    margin: 24px 0 18px;
    padding: 12px 0;
}
.st-key-home-screen-one .st-key-home-cta {
    margin-top: 18px;
    margin-bottom: 8px;
}
.st-key-home-screen-three .catchup-ai-section {
    padding: 24px 12px 16px;
}
.st-key-home-screen-three .home-footer {
    padding: 26px 0 10px;
}

/* 높이가 낮은 화면에서도 CTA가 잘리지 않도록 여백과 크기 자동 조정 */
@media (max-height: 760px) and (min-width: 769px) {
    .st-key-home-screen-one .catchup-new-hero h1 { font-size: clamp(32px, 4vw, 48px); }
    .st-key-home-screen-one .catchup-new-hero p { margin-top: 12px; }
    .st-key-home-screen-one .catchup-ticker-section { margin: 14px 0 8px; padding: 5px 0; }
    .st-key-home-screen-one .ticker-row { margin: 7px 0; }
    .st-key-home-screen-two .catchup-feature-grid { margin-top: 16px; }
    .st-key-home-screen-two .catchup-discovery { padding: 22px 32px; }
}
@media (max-width: 768px) {
    .st-key-home-screen-one,
    .st-key-home-screen-two,
    .st-key-home-screen-three {
        min-height: auto;
        padding: 32px 0;
    }
    .st-key-home-screen-two .catchup-discovery { padding: 24px 20px; }
    .st-key-home-screen-three .catchup-ai-section h2 { font-size: clamp(26px, 7vw, 38px); }
}


/* 기존 navbar의 색상/높이/메뉴/버튼은 변경하지 않습니다.
   위치 고정은 아래 JS에서 navbar 외부 래퍼에만 적용합니다. */
:root { --catchup-nav-height: 82px; }

/* 상단바를 제외한 나머지 세 구간은 한 화면 단위로 정렬 */
.st-key-home-screen-one,
.st-key-home-screen-two,
.st-key-home-screen-three {
    min-height: max(560px, calc(100svh - var(--catchup-nav-height))) !important;
    scroll-margin-top: var(--catchup-nav-height);
}

/* 두 번째/세 번째 구간이 화면에 나타날 때 아래에서 위로 올라옴.
   motion-ready는 JS가 실제 DOM과 IntersectionObserver 연결에 성공한 뒤만 적용. */
@media (prefers-reduced-motion: no-preference) {
    html.catchup-motion-ready .st-key-home-screen-two .catchup-intro-section,
    html.catchup-motion-ready .st-key-home-screen-two .catchup-discovery,
    html.catchup-motion-ready .st-key-home-screen-three .catchup-ai-section {
        opacity: 0;
        transform: translate3d(0, 75px, 0);
        filter: blur(3px);
        transition: opacity .75s ease,
                    transform .9s cubic-bezier(.20,.82,.24,1),
                    filter .75s ease;
        will-change: transform, opacity;
    }
    html.catchup-motion-ready .catchup-visible .catchup-intro-section,
    html.catchup-motion-ready .catchup-visible .catchup-discovery,
    html.catchup-motion-ready .catchup-visible .catchup-ai-section {
        opacity: 1;
        transform: translate3d(0, 0, 0);
        filter: blur(0);
    }
    html.catchup-motion-ready .st-key-home-screen-two .catchup-discovery {
        transition-delay: .12s;
    }
}

/* JS 접근이 제한된 환경을 위한 CSS-only 대체 애니메이션 */
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    html:not(.catchup-motion-ready) .st-key-home-screen-two .catchup-intro-section,
    html:not(.catchup-motion-ready) .st-key-home-screen-two .catchup-discovery,
    html:not(.catchup-motion-ready) .st-key-home-screen-three .catchup-ai-section {
        animation: catchup-fallback-reveal linear both;
        animation-timeline: view();
        animation-range: entry 0% entry 75%;
    }
  }
}
@keyframes catchup-fallback-reveal {
    from { opacity: .45; transform: translateY(45px); }
    to   { opacity: 1; transform: translateY(0); }
}

html { scroll-behavior: smooth; }
@media (min-width: 769px) {
    html { scroll-snap-type: y proximity; }
    .st-key-home-screen-one,
    .st-key-home-screen-two,
    .st-key-home-screen-three { scroll-snap-align: start; }
}
@media (max-width: 768px), (max-height: 620px) {
    html { scroll-snap-type: none; }
    .st-key-home-screen-one,
    .st-key-home-screen-two,
    .st-key-home-screen-three {
        min-height: auto !important;
    }
}
@media (prefers-reduced-motion: reduce) {
    html { scroll-behavior: auto; scroll-snap-type: none; }
}


/* 10. 하단 CTA 고양이 위치 + 푸터 맨 아래 고정 */

/* 고양이 아이콘을 위로 살짝 올림 (START! 문구도 같이 이동) */
.bottom-cta-cat {
    transform: translateY(-14px);
}

/* 세 번째 화면 아래쪽 여백 줄이기 */
.st-key-home-screen-three {
    padding-bottom: 6px !important;
}

/* 남는 세로 공간을 'AI 소개 위'와 '푸터 위'로 나눠서
   본문은 가운데쯤, 푸터는 화면 맨 아래로 */
.st-key-home-screen-three > [data-testid="stElementContainer"]:has(.catchup-ai-section),
.st-key-home-screen-three > [data-testid="stElementContainer"]:has(.home-footer) {
    margin-top: auto;
}

.st-key-home-screen-three .home-footer {
    padding: 0 0 70px !important;
}


</style>
""", unsafe_allow_html=True)


# 5. 홈페이지 정책 검색 이동 함수
def go_to_policy_search(
    search_text="",
    selected_interest=None,
):
    st.session_state["policy_search_text"] = (
        search_text
    )

    if selected_interest:
        st.session_state["policy_interest"] = [
            selected_interest
        ]
    else:
        st.session_state["policy_interest"] = [
            "전체"
        ]

    # 이전 검색 조건은 재사용하지 않도록 초기화
    st.session_state.pop(
        "policy_submitted_filters",
        None,
    )

    st.switch_page(
        "pages/2_맞춤정책추천.py"
    )

# 6. 공통 상단바 - 기존 함수, 메뉴/로그인/이동 동작은 그대로 유지
with st.container(key="home-original-navbar"):
    render_navbar()

with st.container(key="home-screen-one"):
    # 7. 메인 히어로
    html("""
    <section class="catchup-new-hero">

        <h1>
            청년정책을 쉽게,<br>
            <span class="red-text">CATCH UP</span>로 시작하세요
        </h1>

        <p>
            나에게 맞는 청년 지원 정보를 AI가 찾아 정리하고,<br>
            뉴스레터로 한눈에 전달해드려요.
        </p>

    </section>
    """)

    # 10. 움직이는 정책 키워드
    first_tags = [
        "청년 월세 지원",
        "취업 지원",
        "창업 지원",
        "장학금",
        "자산 형성",
        "주거 지원",
        "직업 훈련",
    ]

    second_tags = [
        "맞춤 정책 추천",
        "모집 일정 확인",
        "AI 정책 요약",
        "정책 검증",
        "관심 정책 저장",
        "나만의 소식지",
        "청년정책 한눈에",
    ]

    def build_tags(values):
        """
        움직이는 키워드 HTML 생성.
        기존과 같이 목록을 두 번 반복해
        끊기지 않는 움직임을 표현한다.
        """

        return "".join(
            (
                '<span class="ticker-tag">'
                '<span class="ticker-check">✓</span>'
                f'{escape(item)}'
                '</span>'
            )
            for item in values
        )


    first = build_tags(first_tags * 3)
    second = build_tags(second_tags * 3)


    html(f"""
    <section class="catchup-ticker-section">

        <div class="catchup-ticker-title">
            <span>◉</span>
            지금 주목받는 청년정책
        </div>

        <div class="catchup-ticker">

            <div class="ticker-row">

                <div class="ticker-group">
                    {first}
                </div>

                <div class="ticker-group">
                    {first}
                </div>

            </div>

            <div class="ticker-row reverse">

                <div class="ticker-group">
                    {second}
                </div>

                <div class="ticker-group">
                    {second}
                </div>

            </div>

        </div>

    </section>
    """)
    # 9. 메인 CTA 버튼
    with st.container(key="home-cta"):

        if st.button(
            "맞춤 정책 추천받기 →",
            key="home_recommend_button",
            type="primary",
            use_container_width=True,
        ):

            go_to_policy_search()


with st.container(key="home-screen-two"):
    # 11. CATCH UP는 이런 뉴스레터에요
    html("""
    <section class="catchup-intro-section" id="about">

        <div class="catchup-section-title">
            <span class="red-text">CATCH UP</span>는
            이런 뉴스레터에요
        </div>

        <div class="catchup-feature-grid">

            <!-- 첫 번째 특징 -->
            <div class="catchup-feature">

                <div class="catchup-feature-icon">

                    <svg viewBox="0 0 32 32">

                        <rect
                            x="3"
                            y="7"
                            width="26"
                            height="18"
                            rx="2"
                        />

                        <path
                            d="M4 9 L16 18 L28 9"
                        />

                    </svg>

                </div>

                <div class="catchup-feature-title">
                    맞춤형 정보 제공
                </div>

                <div class="catchup-feature-desc">
                    내 조건과 관심사에 맞는<br>
                    청년정책을 선별해 알려드려요.
                </div>

            </div>

            <!-- 두 번째 특징 -->
            <div class="catchup-feature">

                <div class="catchup-feature-icon">

                    <svg viewBox="0 0 32 32">

                        <path
                            d="M16 3 L29 10 L16 17 L3 10 Z"
                        />

                        <path
                            d="M3 16 L16 23 L29 16"
                        />

                        <path
                            d="M3 22 L16 29 L29 22"
                        />

                    </svg>

                </div>

                <div class="catchup-feature-title">
                    한눈에 정리
                </div>

                <div class="catchup-feature-desc">
                    복잡한 정책도 핵심만 모아<br>
                    뉴스레터로 간편하게 받아봐요.
                </div>

            </div>

        </div>

    </section>
    """)

    # 12. 관심 있는 정책을 더 쉽게 발견해요
    html("""
    <section class="catchup-discovery">

        <div class="catchup-discovery-copy">

            <h2>
                관심 있는 정책을<br>
                더 쉽게 발견해요
            </h2>

            <p>
                키워드를 입력하면 관련 청년정책을 찾아<br>
                핵심 정보만 정리해드려요.
            </p>

        </div>

        <div class="catchup-discovery-preview">

            <!-- 참고 이미지의 검색창 미리보기 -->
            <div class="catchup-preview-search">

                <span>
                    찾고 싶은 정책을 입력해보세요
                </span>

                <svg viewBox="0 0 24 24">

                    <circle
                        cx="10.5"
                        cy="10.5"
                        r="6.5"
                    />

                    <path d="M16 16 L22 22"/>

                </svg>

            </div>

            <!-- 정책 미리보기 예시 -->
            <div class="catchup-policy-preview">

                <div class="catchup-policy-preview-head">

                    <svg viewBox="0 0 24 24">

                        <rect
                            x="2"
                            y="7"
                            width="20"
                            height="14"
                            rx="2"
                        />

                        <path
                            d="M8 7 V5
                            a2 2 0 0 1 2-2
                            h4
                            a2 2 0 0 1 2 2
                            v2"
                        />

                        <path d="M2 13 H22"/>

                    </svg>

                    취업 지원

                </div>

                <div class="catchup-policy-preview-body">

                    <strong>
                        청년 취업역량 강화 지원사업
                    </strong>

                    <p>
                        교육비 지원, 취업 컨설팅 등
                    </p>

                </div>

            </div>

        </div>

    </section>
    """)


with st.container(key="home-screen-three"):
    # 14. 데이터와 AI 소개
    html("""
    <section class="catchup-ai-section">

        <h2 class="ai-section-title">
            <span class="ai-title-red">데이터와 AI</span><span class="ai-title-black">로 더 정확한 정보를 제공해요</span>
        </h2>

        <p>
            다양한 청년정책 데이터를 수집·분석하고,<br>
            AI가 개인 조건에 맞는 정보를 추천해<br>
            이해하기 쉬운 뉴스레터로 정리해드려요.
        </p>

    </section>
    """)


    # 14-1. 하단 CTA  ← 여기부터 추가
    cat_welcome = img_base64("cat_welcome.png")

    with st.container(key="home-bottom-cta"):
        cta_cat, cta_copy, cta_btn = st.columns(
            [1.1, 3, 1.5],
            gap="large",
            vertical_alignment="center",
        )

        with cta_cat:
            html(f"""
            <div class="bottom-cta-cat">
                <img src="data:image/png;base64,{cat_welcome}"
                     alt="START 팻말을 든 케첩레터 고양이">
                <span class="bottom-cta-sign">START !</span>
            </div>
            """)

        with cta_copy:
            html("""
            <div class="bottom-cta-copy">
                <div class="bottom-cta-title">
                    나에게 맞는 청년정책, 지금 받아보세요
                </div>
                <p class="bottom-cta-desc">
                    조건만 입력하면 케첩레터가 맞춤 정책을 찾아 정리해드려요.
                </p>
            </div>
            """)

        with cta_btn:
            with st.container(key="home-bottom-cta-btn"):
                if st.button(
                    "맞춤 정책 추천받기 →",
                    key="home_bottom_recommend_button",
                    type="primary",
                    use_container_width=True,
                ):
                    go_to_policy_search()


    # 15. 기존 푸터 유지
    html("""
    <div class="home-footer">
        © Catch-Up Letter. 청년정책을 더 쉽고 가까이.
    </div>
    """)



# 16. 화면 전환/스크롤 등장 효과 전용 JS 브리지.
# 기존 메뉴·인증·st.button을 iframe으로 옮기지 않으므로 Streamlit 기능 유지.
# 참고 소개 페이지처럼 JavaScript는 components.html에서 실행하고 부모 문서를 조작.
_SCROLL_BRIDGE = r"""
<!doctype html><html lang="ko"><head><meta charset="utf-8"></head><body>
<script>
(function () {
  let doc, win;
  try {
    doc = window.parent.document;
    win = window.parent;
  } catch (err) {
    // 접근이 차단된 배포 환경에서는 CSS scroll-driven fallback만 사용.
    return;
  }

  // 재실행 시 기존 리스너/Observer를 먼저 제거 (Streamlit rerun 대응).
  if (typeof win.__catchupHomeCleanup === 'function') {
    win.__catchupHomeCleanup();
  }

  const keys = ['home-screen-one', 'home-screen-two', 'home-screen-three'];
  let attempts = 0;
  let timer;

  function start() {
    const navbar = doc.querySelector('.st-key-home-original-navbar');
    const sections = keys.map(k => doc.querySelector('.st-key-' + k));
    if (!navbar || sections.some(el => !el)) {
      if (++attempts < 45) timer = setTimeout(start, 180);
      return;
    }

    // Streamlit 컨테이너 자체는 디자인과 기능을 그대로 둡니다.
    // wrapper 중 상단바만 담는 element-container를 실제 뷰포트에 고정합니다.
    const navOuter = navbar.closest('[data-testid="stElementContainer"]') || navbar;
    const parent = navOuter.parentElement;
    const placeholder = doc.createElement('div');
    placeholder.setAttribute('data-catchup-nav-placeholder', '');
    placeholder.setAttribute('aria-hidden', 'true');
    placeholder.style.cssText = 'display:block;flex:none;pointer-events:none;';

    // 기존 위치에 같은 높이의 빈 공간을 두어 본문이 위로 당겨지지 않도록 합니다.
    const originalStyles = {
      position: navOuter.style.getPropertyValue('position'),
      top: navOuter.style.getPropertyValue('top'),
      left: navOuter.style.getPropertyValue('left'),
      width: navOuter.style.getPropertyValue('width'),
      zIndex: navOuter.style.getPropertyValue('z-index'),
      margin: navOuter.style.getPropertyValue('margin'),
    };
    const navRect = navOuter.getBoundingClientRect();
    parent.insertBefore(placeholder, navOuter);

    function positionNavbar() {
      // navbar의 내부 CSS·이벤트·배경색은 수정하지 않습니다.
      const rect = placeholder.getBoundingClientRect();
      const h = Math.ceil(navOuter.getBoundingClientRect().height || navRect.height || 82);
      placeholder.style.height = h + 'px';
      placeholder.style.width = '100%';
      doc.documentElement.style.setProperty('--catchup-nav-height', h + 'px');
      navOuter.style.setProperty('position', 'fixed', 'important');
      navOuter.style.setProperty('top', '0px', 'important');
      navOuter.style.setProperty('left', rect.left + 'px', 'important');
      navOuter.style.setProperty('width', rect.width + 'px', 'important');
      navOuter.style.setProperty('z-index', '100000', 'important');
    }
    positionNavbar();
    win.addEventListener('resize', positionNavbar);
    const navHeight = Math.ceil(navOuter.getBoundingClientRect().height) || 82;

    const reduce = win.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const observer = new win.IntersectionObserver(entries => {
      entries.forEach(e => {
        if (e.isIntersecting) e.target.classList.add('catchup-visible');
      });
    }, { root: null, threshold: 0.12 });
    sections.slice(1).forEach(s => observer.observe(s));
    if (!reduce) doc.documentElement.classList.add('catchup-motion-ready');

    // 마우스 한 번 스크롤 시 다음 한 구간으로 부드럽게 이동.
    // 작은 창/모바일/입력 요소 안에서는 일반 스크롤을 유지한다.
    let lockedUntil = 0;
    function onWheel(e) {
      if (reduce || win.innerWidth <= 768 || win.innerHeight <= 620) return;
      if (e.ctrlKey || Math.abs(e.deltaY) < 7) return;
      if (e.target.closest('input,textarea,select,[role="dialog"],[data-testid="stDialog"]')) return;
      const navH = Math.ceil(navbar.getBoundingClientRect().height) || navHeight;
      // 화면보다 긴 구간에서는 내용을 자르지 않고 자연스럽게 스크롤한다.
      if (sections.some(s => s.getBoundingClientRect().height > win.innerHeight - navH + 65)) return;
      e.preventDefault();
      const now = Date.now();
      if (now < lockedUntil) return;
      let nearest = 0;
      let best = Infinity;
      sections.forEach((s, i) => {
        const d = Math.abs(s.getBoundingClientRect().top - navH);
        if (d < best) { best = d; nearest = i; }
      });
      const next = Math.max(0, Math.min(sections.length - 1, nearest + (e.deltaY > 0 ? 1 : -1)));
      if (next === nearest) return;
      lockedUntil = now + 900;
      sections[next].scrollIntoView({behavior:'smooth', block:'start'});
    }
    win.addEventListener('wheel', onWheel, {passive:false});
    win.__catchupHomeCleanup = function () {
      win.removeEventListener('wheel', onWheel);
      observer.disconnect();
      win.removeEventListener('resize', positionNavbar);
      // Streamlit의 페이지 rerun 시 중복 고정/빈 공간이 생기지 않도록 원복합니다.
      Object.entries({position:'position',top:'top',left:'left',width:'width',zIndex:'z-index',margin:'margin'}).forEach(([key, css]) => {
        if (originalStyles[key]) navOuter.style.setProperty(css, originalStyles[key]);
        else navOuter.style.removeProperty(css);
      });
      placeholder.remove();
      doc.documentElement.classList.remove('catchup-motion-ready');
      clearTimeout(timer);
    };
  }
  start();
})();
</script></body></html>
"""

# 화면 본문은 Streamlit DOM 그대로. 보이지 않는 브리지만 JS 실행.
components.html(_SCROLL_BRIDGE, height=0, scrolling=False)
