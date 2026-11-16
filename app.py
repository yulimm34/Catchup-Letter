# 첫 화면
from pathlib import Path
from textwrap import dedent
from html import escape

import streamlit as st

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
    --catchup-red-dark: #D51E1A;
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

    background: #E92825 !important;
    border: 1px solid #E92825 !important;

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
    background: #C91D19 !important;
    border-color: #C91D19 !important;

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
    border: 1px solid #EADDDD;

    border-radius: 100px;

    padding: 11px 19px;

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

.catchup-ai-link {
    color: #E92825 !important;
    -webkit-text-fill-color: #E92825 !important;

    text-decoration: none !important;

    font-size: 16px;
    font-weight: 850;
}

.catchup-ai-link:hover {
    color: #BE1916 !important;
    text-decoration: underline !important;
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

# 6. 공통 상단바
render_navbar()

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

# 15. 기존 푸터 유지
html("""
<div class="home-footer">
    © Catch-Up Letter. 청년정책을 더 쉽고 가까이.
</div>
""")
