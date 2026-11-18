# JavaScript - 화면 전환과 등장 애니메이션을 제어
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
import base64

from src.navbar import render_navbar


# 1. 페이지 설정
st.set_page_config(
    page_title="케찹레터 소개 | CATCH UP",
    page_icon="💌",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ROOT = Path(__file__).resolve().parents[1]
CSS_FILE = ROOT / "css" / "style.css"

if CSS_FILE.exists():
    st.html(
        "<style>"
        + CSS_FILE.read_text(encoding="utf-8")
        + "</style>"
    )


# 2. Streamlit 페이지 레이아웃
st.html("""
<style>

/* 소개 페이지 */
.stApp {
    background: #FFFFFF !important;
}

/* 메인 화면과 같은 너비·여백 */
.block-container {
    max-width: 100% !important;
    padding-left: 8vw !important;
    padding-right: 8vw !important;
    padding-top: 0px !important;
    padding-bottom: 0 !important;
}

/* CSS 를 불러오는 보이지 않는 칸이 공간을 차지하지 않게 */
[data-testid="stElementContainer"]:has(style),
.element-container:has(style) {
    display: none !important;
}

/* 기본 사이드바 숨김 */
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"] {
    display: none !important;
}

/* 소개 컴포넌트 영역 */
.st-key-intro_animation_frame {
    margin-top: 0 !important;
    padding: 0 !important;
}

/* 컴포넌트 높이를 화면 높이에 맞춤 */
.st-key-intro_animation_frame iframe {
    height: calc(100svh - 115px) !important;
    min-height: 500px !important;
    border: none !important;
}

/* 페이지 바깥쪽 스크롤바 숨김 */
html,
body {
    scrollbar-width: none;
}

html::-webkit-scrollbar,
body::-webkit-scrollbar {
    display: none;
}

</style>
""")

# 3. 기존 공통 상단바
render_navbar()

# 4. 고양이 이미지
# 소개 화면은 iframe 안에서 그려져서 파일 경로로 불러올 수 없음 → base64로 변환해 직접 삽입
IMG_DIR = ROOT / "assets" 


def cat_img(filename, alt):
    path = IMG_DIR / filename
    if not path.exists():
        return ""
    encoded = base64.b64encode(path.read_bytes()).decode()
    return (
        f'<img class="cat-img" '
        f'src="data:image/png;base64,{encoded}" alt="{alt}">'
    )


CAT_IMAGES = {
    "__CAT_HERO__": cat_img("cat_hello.png", "인사하는 케찹레터 고양이"),
    "__CAT_1__": cat_img("cat_saying.png", "웃는 케찹레터 고양이"),
    "__CAT_2__": cat_img("cat_o0o.png", "궁금한 케찹레터 고양이"),
    "__CAT_3__": cat_img("cat_^w^.png", "축하하는 케찹레터 고양이"),
}

# 5. 움직이는 키워드 (정책 분류 + 세부 키워드)
KEYWORDS = [
    ("💼", "일자리"),
    ("🏠", "주거"),
    ("📚", "교육·직업훈련"),
    ("💰", "금융·복지·문화"),
    ("🙋", "참여·기타"),
    ("📝", "취업 준비"),
    ("🔑", "월세·전세"),
    ("🎓", "자격증"),
    ("🐷", "청년 자산 형성"),
    ("🚀", "창업"),
]


def build_ticker():

    pills = "".join(
        f"""
        <span class="ticker-pill">
            <span class="ticker-icon">{symbol}</span>
            {name}
        </span>
        """
        for symbol, name in KEYWORDS
    )

    return f"""
    <div class="banner-ticker">

        <div class="ticker-track">

            <div class="ticker-group">
                {pills}
            </div>

            <div class="ticker-group" aria-hidden="true">
                {pills}
            </div>

        </div>

    </div>
    """


# 6. 소개 페이지 HTML

# 아래 HTML은 독립적인 컴포넌트 내부에서 실행, JavaScript로 실제 스크롤 이벤트를 감지
INTRO_HTML = """
<!DOCTYPE html>
<html lang="ko">

<head>
<meta charset="UTF-8">

<meta name="viewport"
      content="width=device-width, initial-scale=1.0">

<style>


/* 기본 설정 */

* {
    box-sizing: border-box;
}

html,
body {
    margin: 0;
    padding: 0;

    width: 100%;
    height: 100%;

    overflow: hidden;

    background: #FFFFFF;

    font-family:
        "Pretendard",
        "Noto Sans KR",
        "Malgun Gothic",
        sans-serif;

    scrollbar-width: none;
}

::-webkit-scrollbar {
    display: none !important;
}

body {
    color: #292929;
}

/* 전체 화면 */

#story-stage {
    position: relative;

    width: 100%;
    height: 100vh;
    height: 100dvh;

    overflow: hidden;

    background: #FFFFFF;

    touch-action: pan-y;
}

/* 각각의 컷 */

.story-slide {
    position: absolute;

    top: 0;
    left: 0;

    width: 100%;
    height: 100%;

    display: flex;
    align-items: center;
    justify-content: center;

    padding: 24px;

    background: #FFFFFF;

    opacity: 0;
    visibility: hidden;

    transform: translateY(100%);

    transition:
        transform .68s cubic-bezier(.22,1,.36,1),
        opacity .42s ease,
        visibility 0s linear .68s;

    overflow: hidden;
}

.story-slide.active {
    opacity: 1;
    visibility: visible;

    transform: translateY(0);

    z-index: 3;

    transition:
        transform .68s cubic-bezier(.22,1,.36,1),
        opacity .42s ease,
        visibility 0s;
}

.story-slide.past {
    opacity: 1;
    visibility: visible;

    transform: translateY(-100%);

    z-index: 1;
}

/* 컷별 배경 */
.story-slide:nth-child(2) {
    background: #FFFFFF;
}

.story-slide:nth-child(3) {
    background: #FFFFFF;
}

.story-slide:nth-child(4) {
    background: #FFFFFF;
}

/* 1컷 배너 */

.hero-slide {
    padding: 10px;
}

.red-banner {
    position: relative;

    width: 100%;
    height: 100%;

    overflow: hidden;

    border-radius: 26px;

    background: linear-gradient(
        125deg,
        #FF5753 0%,
        #F4403D 45%,
        #D91D20 100%
    );

    display: flex;
    flex-direction: column;
}

.red-banner::before {
    content: "";

    position: absolute;

    width: 65%;
    height: 95%;

    right: -20%;
    top: -40%;

    border-radius: 50%;
    background: rgba(255,255,255,.07);
}

.banner-main {
    position: relative;
    z-index: 2;

    flex: 1;

    display: grid;
    grid-template-columns: 1.12fr .88fr;

    align-items: center;

    gap: 20px;

    min-height: 0;

    padding: 25px 7%;
}

.banner-copy {
    color: #FFFFFF;
}


.banner-badge {
    display: inline-block;

    padding: 9px 16px;
    margin-bottom: 23px;

    border-radius: 100px;

    background: #FFFFFF;
    color: #D82424;

    font-size: 18px;
    font-weight: 800;
}

.banner-copy h1 {
    color: #FFFFFF;

    font-size: clamp(30px,4.2vw,57px);
    font-weight: 800;

    letter-spacing: -2px;
    line-height: 1.36;

    margin: 0;
    word-break: keep-all;
}

.banner-copy h1 em {
    display: inline-block;

    margin-top: 8px;

    font-style: normal;

    font-size: 1.5em;
    font-weight: 900;
    color: #FFFFFF;

    background: linear-gradient(transparent 60%, rgba(255, 255, 255, .25) 60%, rgba(255, 255, 255, .25) 88%, transparent 88%);
    line-height: 1.1;
    padding: 0 4px;
}

.banner-copy p {
    margin: 80px 0 0;
    font-weight: 500;
    color: #FFFFFF;

    font-size: clamp(24px,2.5vw,32px);
    line-height: 1.65;
}

.banner-cat {
    position: relative;

    display: flex;
    align-items: center;
    justify-content: center;
}

.banner-cat .cat-img {
    width: min(100%,750px);

    animation: cat-float 4s ease-in-out infinite;
}

@keyframes cat-float {
    0%,100% {
        transform: translateY(0);
    }

    50% {
        transform: translateY(-12px);
    }
}

.hero-lead {
    font-size: .8em;
    font-weight: 700;
    opacity: .9;
}

/* 배너 하단 키워드 */

.banner-ticker {
    position: relative;
    z-index: 5;

    flex: 0 0 82px;

    display: flex;
    align-items: center;

    width: 100%;

    overflow: hidden;

    background: rgba(115,0,0,.15);

    border-top: 1px solid rgba(255,255,255,.25);
}

.ticker-track {
    display: flex;
    align-items: center;

    width: max-content;

    animation: ticker-move 28s linear infinite;
}

.ticker-group {
    display: flex;
    align-items: center;

    flex-shrink: 0;

    gap: 12px;
    padding-right: 12px;
}

.ticker-pill {
    display: inline-flex;
    align-items: center;

    gap: 8px;

    flex-shrink: 0;

    padding: 11px 18px;

    border-radius: 100px;

    background: #FFFFFF;

    color: #303030;

    font-size: 13px;
    font-weight: 750;

    white-space: nowrap;
}

.ticker-icon {
    color: #F4403D;
    font-size: 16px;
}

.banner-ticker:hover .ticker-track {
    animation-play-state: paused;
}

@keyframes ticker-move {
    from {
        transform: translateX(0);
    }

    to {
        transform: translateX(-50%);
    }
}

/* 2~4컷 공통 */

.story-content {
    width: 100%;
    max-width: 950px;

    margin: 0 auto;

    text-align: center;
}

.step-number {
    display: inline-block;

    padding: 7px 19px;

    margin-bottom: 18px;

    border-radius: 100px;

    background: #F4403D;
    color: #FFFFFF;

    font-size: 13px;
    font-weight: 850;
}

.story-title {
    margin: 0 0 20px;

    color: #252525;

    font-size: clamp(25px,3vw,48px);
    line-height: 1.45;

    letter-spacing: -1.5px;
    font-weight: 900;

    word-break: keep-all;
}

.story-title strong,
.final-title strong {
    color: #F4403D;
}

.story-cat {
    width: clamp(140px,18vw,200px);

    margin: 0 auto 18px;
}

.cat-img {
    display: block;

    width: 100%;
    height: auto;
}

/* 말풍선 공통 */
.question,
.answer {
    position: relative;

    width: min(100%, 720px);

    text-align: center;
    word-break: keep-all;

    color: #252525;
}

/* 질문 말풍선 (오른쪽, 사용자) */
.question {
        margin: 0 auto 18px;
    padding: 15px 26px;

    background: #DFE9F1;
    border-radius: 26px 26px 0 26px;

    font-size: clamp(20px, 2vw, 25px);
    font-weight: 700;
}

.question::after {
    content: "";
    position: absolute;
    right: -16px;
    bottom: 0;

    border-left: 18px solid #DFE9F1;
    border-top: 14px solid transparent;
}

/* 답변 말풍선 (왼쪽, 고양이) */
.answer {
    margin: 0 auto;
    padding: 22px 28px;

    background: #FDECEB;
    border-radius: 30px 30px 30px 0;

    font-size: clamp(20px, 2vw, 25px);
    font-weight: 700;
    line-height: 1.6;
}

.answer::after {
    content: "";
    position: absolute;
    left: -16px;
    bottom: 0;

    border-right: 18px solid #FDECEB;
    border-top: 14px solid transparent;
}

.answer strong {
    color: #F4403D;
}

/* 실제 순차 등장 애니메이션 */

.reveal-item {
    opacity: 0;

    transform: translateY(115px) scale(.96);

    filter: blur(6px);

    transition:
        opacity .55s ease,
        transform .72s cubic-bezier(.2,.85,.25,1),
        filter .55s ease;

    will-change: transform, opacity;
}

.story-slide.show-content .reveal-item {
    opacity: 1;

    transform: translateY(0) scale(1);

    filter: blur(0);
}

/* 순서별 등장 시간 */
.story-slide.show-content .reveal-1 {
    transition-delay: .08s;
}

.story-slide.show-content .reveal-2 {
    transition-delay: .23s;
}

.story-slide.show-content .reveal-3 {
    transition-delay: .39s;
}

.story-slide.show-content .reveal-4 {
    transition-delay: .55s;
}

.story-slide.show-content .reveal-5 {
    transition-delay: .72s;
}

/* 글자 위 강조점 (직접 그리기) */
.dot {
    position: relative;
}

.dot::before {
    content: "";
    position: absolute;
    left: 50%;
    top: -0.12em;

    width: 0.12em;
    height: 0.12em;

    border-radius: 50%;
    background: currentColor;
    transform: translateX(-50%);
}

/* 고양이 발밑 그림자 */
.banner-cat,
.story-cat {
    position: relative;
}

.banner-cat::after,
.story-cat::after {
    content: "";

    position: absolute;
    left: 50%;
    bottom: 14%;

    width: 60%;
    height: 8%;

    transform: translateX(-50%);

    border-radius: 50%;
    background: rgba(244, 64, 61, .16);
    filter: blur(5px);

    z-index: -1;
}

/* 빨간 배너 위에서는 어두운 그림자 */
.banner-cat::after {
    width: 45%;
    background: rgba(90, 0, 0, .28);
}

/* 마지막 컷 */

.final-title {
    margin: 15px 0 28px;

    color: #252525;

    font-size: clamp(27px,3.4vw,45px);
    font-weight: 900;

    line-height: 1.5;
    letter-spacing: -1.4px;
}

.final-button {
    display: inline-flex;

    align-items: center;
    justify-content: center;

    min-height: 68px;

    width: min(100%,650px);

    padding: 15px 22px;

    background: #F4403D;

    border-radius: 100px;

    color: #FFFFFF;

    text-decoration: none;

    font-size: clamp(16px,2vw,22px);
    font-weight: 850;

    box-shadow: 0 12px 26px rgba(244, 64, 61, .2);

    transition:
        background .2s ease,
        transform .2s ease;
}

.final-button:hover {
    background: #D91D20;
    color: #FFFFFF;

    transform: translateY(-3px);
}

/* 모바일 */

@media(max-width:768px) {

    .story-slide {
        padding: 12px;
    }

    .hero-slide {
        padding: 5px;
    }

    .red-banner {
        border-radius: 18px;
    }

    .banner-main {
        grid-template-columns: 1fr;
        gap: 8px;

        padding: 18px 16px 10px;

        text-align: center;
    }

    .banner-copy h1 {
        font-size: clamp(23px,6vw,35px);
    }

    .banner-copy p {
        font-size: 12px;
        margin-top: 12px;
    }

    .banner-badge {
        margin-bottom: 12px;
        font-size: 11px;
    }

    .banner-cat .cat-img {
        width: min(45vw,165px);
    }

    .banner-ticker {
        flex-basis: 65px;
    }

    .ticker-pill {
        font-size: 12px;
        padding: 9px 14px;
    }

    .story-title {
        font-size: 25px;
        margin-bottom: 12px;
    }

    .story-cat {
        width: clamp(120px,30vw,165px);
        margin-bottom: 10px;
    }

    .question {
        font-size: 18px;
        padding: 11px 13px;
    }

    .answer {
        font-size: 16px;
        padding: 16px;
        border-radius: 22px 22px 22px 0;
    }

    .final-title {
        font-size: 27px;
    }

    .final-button {
        min-height: 57px;
        font-size: 15px;
    }
}

/* 낮은 화면에서 내용이 잘리지 않도록 크기 축소 */
@media(max-height:650px) {

    .story-cat {
        width: 125px;
        margin-bottom: 7px;
    }

    .story-title {
        margin-bottom: 9px;
    }

    .question {
        padding: 9px 15px;
        margin-bottom: 9px;
    }

    .answer {
        padding: 12px 16px;
    }
}

/* 접근성: 애니메이션 감소 설정 */
@media(prefers-reduced-motion:reduce) {

    .story-slide {
        transition: none !important;
    }

    .reveal-item {
        transition: none !important;
        filter: none !important;
    }

    .banner-cat .cat-img,
    .ticker-track {
        animation: none !important;
    }
}

</style>
</head>

<body>

<div id="story-stage">

    <!-- 1컷 : 빨간 배너 -->

    <section class="story-slide hero-slide active"
             data-index="0">

        <div class="red-banner">

            <div class="banner-main">

                <div class="banner-copy">

                    <span class="banner-badge">
                        💌 청년정책 뉴스레터 플랫폼
                    </span>

                    <h1>
                        <span class="hero-lead">청년정책, 아직도 찾아 헤매?</span><br>
                        나에게 __DOT_TEXT__,<br>
                        <em>케찹레터!</em>
                    </h1>

                    <p>
                        복잡한 조건도, 어려운 정책도<br>
                        쉽고 간편하게 확인하고<br>
                        관심 있는 소식만 모아보세요.
                    </p>

                </div>

                <div class="banner-cat">
                    __CAT_HERO__
                </div>

            </div>

            __TICKER__

        </div>

    </section>


    <!-- 2컷 : 어떤 내용을 다루나요? -->

    <section class="story-slide" data-index="1">

        <div class="story-content">

            <div class="step-number reveal-item reveal-1">
                01
            </div>

            <h2 class="story-title reveal-item reveal-2">

                케찹레터는
                <strong>청년정책을 한눈에 보는</strong><br>
                플랫폼이에요!

            </h2>

            <div class="story-cat reveal-item reveal-3">
                __CAT_1__
            </div>

            <div class="question reveal-item reveal-4">
                어떤 내용을 다루나요?
            </div>

            <div class="answer reveal-item reveal-5">

                한 번의 설정으로
                <strong>
                    일자리부터 주거, 교육까지
                </strong><br>

                나에게 맞는 청년정책을 전해드려요!

            </div>

        </div>

    </section>


    <!-- 3컷 : 왜 케찹레터라고 하나요? -->

    <section class="story-slide" data-index="2">

        <div class="story-content">

            <div class="step-number reveal-item reveal-1">
                02
            </div>

            <h2 class="story-title reveal-item reveal-2">
                필요한 정책을 놓치지 않도록
            </h2>

            <div class="story-cat reveal-item reveal-3">
                __CAT_2__
            </div>

            <div class="question reveal-item reveal-4">
                왜 케찹레터라고 하나요?
            </div>

            <div class="answer reveal-item reveal-5">

                <strong>Your chance to catch up!</strong>
                <br>

                 놓치지 않도록 케찹레터가 챙겨드려요!

            </div>

        </div>

    </section>


    <!-- 4컷 : 마지막 화면 -->

    <section class="story-slide" data-index="3">

        <div class="story-content">

            <div class="step-number reveal-item reveal-1">
                03
            </div>

            <h2 class="story-title reveal-item reveal-2">
                놓치지 말고, Catch Up!
            </h2>

            <div class="story-cat cat-sign reveal-item reveal-3">
                __CAT_3__
             
            </div>

            <h2 class="final-title reveal-item reveal-4">

                지금, 케찹레터에서<br>

                <strong>
                    나만의 맞춤형 정책
                </strong>을 만나보세요!

            </h2>

            <div class="reveal-item reveal-5">

                <a
                    class="final-button"
                    href="#"
                    onclick="goToPolicy(event)"
                >
                    내가 선택한 정책들 모아보기 →
                </a>

            </div>

        </div>

    </section>

</div>


<script>

/* 7. JavaScript 화면 전환 */

const slides = Array.from(
    document.querySelectorAll(".story-slide")
);

const stage = document.getElementById("story-stage");

let currentIndex = 0;
let isAnimating = false;

let touchStartY = 0;
let touchStartX = 0;

/*
다음 화면으로 전환하는 함수로 이전 화면은 위로 올라가고, 다음 화면은 아래에서 올라옴 - 화면 전환 직후 순차 등장 클래스를 적용 */

function moveToSlide(nextIndex) {

    if (isAnimating) return;

    if (
        nextIndex < 0 ||
        nextIndex >= slides.length ||
        nextIndex === currentIndex
    ) {
        return;
    }

    isAnimating = true;

    const previousSlide = slides[currentIndex];
    const nextSlide = slides[nextIndex];

    const movingForward = nextIndex > currentIndex;

    /* 다음에 보여줄 화면을 준비 - 앞으로 내려갈 때는 아래에서 시작하고 위로 돌아갈 때는 위에서 시작함 */

    nextSlide.style.transition = "none";

    nextSlide.classList.remove(
        "active",
        "past",
        "show-content"
    );

    nextSlide.style.transform = movingForward
        ? "translateY(100%)"
        : "translateY(-100%)";

    nextSlide.style.opacity = "1";
    nextSlide.style.visibility = "visible";
    nextSlide.style.zIndex = "4";

    void nextSlide.offsetHeight;

    nextSlide.style.transition = "";

    /* 이전 화면은 위로/아래로 떠나고 다음 화면은 제자리로 이동 */

    previousSlide.classList.remove("active");

    previousSlide.classList.toggle(
        "past",
        movingForward
    );

    previousSlide.style.transform = movingForward
        ? "translateY(-100%)"
        : "translateY(100%)";

    nextSlide.classList.add("active");

    nextSlide.style.transform = "translateY(0)";

    currentIndex = nextIndex;

    setTimeout(() => {
        nextSlide.classList.add("show-content");
    }, 230);

    setTimeout(() => {

        slides.forEach((slide, index) => {

            if (index !== currentIndex) {

                slide.classList.remove(
                    "active",
                    "show-content"
                );

                slide.classList.toggle(
                    "past",
                    index < currentIndex
                );

                slide.style.transform = "";
                slide.style.opacity = "";
                slide.style.visibility = "";
                slide.style.zIndex = "";

            }

        });

        isAnimating = false;

    }, 1250);
}

/* 8. 마우스 휠로 컷 이동 */

stage.addEventListener(
    "wheel",
    function(event) {

        event.preventDefault();

        if (isAnimating) return;

        if (Math.abs(event.deltaY) < 8) return;

        if (event.deltaY > 0) {
            moveToSlide(currentIndex + 1);
        } else {
            moveToSlide(currentIndex - 1);
        }
    },
    { passive: false }
);


/* 9. 모바일 터치 스와이프 */

stage.addEventListener(
    "touchstart",
    function(event) {

        if (!event.touches.length) return;

        touchStartY = event.touches[0].clientY;
        touchStartX = event.touches[0].clientX;

    },
    { passive: true }
);

stage.addEventListener(
    "touchend",
    function(event) {

        if (!event.changedTouches.length) return;

        const deltaY =
            touchStartY - event.changedTouches[0].clientY;

        const deltaX =
            touchStartX - event.changedTouches[0].clientX;

        if (
            Math.abs(deltaY) < 45 ||
            Math.abs(deltaY) < Math.abs(deltaX)
        ) {
            return;
        }

        if (deltaY > 0) {
            moveToSlide(currentIndex + 1);
        } else {
            moveToSlide(currentIndex - 1);
        }
    },
    { passive: true }
);


/* 10. 키보드 방향키 지원 */

window.addEventListener(
    "keydown",
    function(event) {

        if (
            event.key === "ArrowDown" ||
            event.key === "PageDown"
        ) {

            event.preventDefault();

            moveToSlide(currentIndex + 1);
        }

        if (
            event.key === "ArrowUp" ||
            event.key === "PageUp"
        ) {

            event.preventDefault();

            moveToSlide(currentIndex - 1);
        }
    }
);

/* 마지막 버튼 → Streamlit 2번 페이지 이동 */

function goToPolicy(event) {

    event.preventDefault();

    try {

        // iframe 바깥에 있는 실제 Streamlit 버튼 찾기
        const parentDocument = window.parent.document;

        const streamlitButton = parentDocument.querySelector(
            ".st-key-intro_navigation_bridge button"
        );

        if (streamlitButton) {

            // Streamlit 버튼 실행
            streamlitButton.click();

        } else {

            alert(
                "페이지 이동 버튼을 찾지 못했습니다. " +
                "페이지를 새로고침한 후 다시 시도해 주세요."
            );

        }

    } catch (error) {

        console.error(
            "페이지 이동 오류:",
            error
        );

        alert(
            "페이지 이동에 실패했습니다. " +
            "브라우저 콘솔을 확인해 주세요."
        );

    }

}


/* 11. 첫 화면 초기화 */

slides[0].classList.add("active");

</script>

</body>
</html>
"""

# 12. 실제 HTML 삽입
for placeholder, img_html in CAT_IMAGES.items():
    INTRO_HTML = INTRO_HTML.replace(placeholder, img_html)

INTRO_HTML = INTRO_HTML.replace(
    "__TICKER__",
    build_ticker(),
)


def add_dots(text):
    # 띄어쓰기를 제외한 글자마다 강조점 span으로 감싸기
    return "".join(
        f'<span class="dot">{ch}</span>' if ch.strip() else ch
        for ch in text
    )


INTRO_HTML = INTRO_HTML.replace(
    "__DOT_TEXT__",
    add_dots("딱 맞는 청년정책"),
)


# 13. Streamlit 페이지 이동 버튼

# iframe 내부 HTML 버튼에서 클릭할 실제 Streamlit 버튼 - 사용자에게는 표시하지 않음

st.html("""
<style>
.st-key-intro_navigation_bridge {
    position: absolute !important;
    left: -9999px !important;
    top: 0 !important;

    width: 1px !important;
    height: 1px !important;

    overflow: hidden !important;
    opacity: 0 !important;
}
</style>
""")


with st.container(key="intro_navigation_bridge"):

    if st.button(
        "맞춤정책 페이지 이동",
        key="intro_policy_navigation_button",
    ):

        st.switch_page(
            "pages/2_맞춤정책추천.py"
        )

# 14. 소개 페이지 애니메이션 표시
with st.container(key="intro_animation_frame"):

    components.html(
        INTRO_HTML,
        height=700,
        scrolling=False,
    )