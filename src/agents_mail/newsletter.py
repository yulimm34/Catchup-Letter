"""케첩레터 소식지: 이미지 만들기 · 메일 조립 · 발송 (담당: 김예원)

팀 결정
  - 소식지 본문은 '한 장의 이미지'로 만든다 (메일 앱마다 깨지는 문제를 피함)
  - 정책 카드 안에는 버튼이 없다
  - 맨 아래 '홈페이지에서 상세내용 확인하기' 버튼만 청년정책 통합검색(맞춤정책추천) 페이지로 연결한다
    (이미지 안의 글자는 누를 수 없으므로, 버튼은 이미지 아래에 실제 HTML 버튼으로 넣는다.
     이미지 전체도 같은 페이지로 연결해 둔다)

레이아웃 (마이페이지 소식지 유형, 디자인 시안 기준)
  - 맨 위 큰 칸: items[0] (가장 잘 맞는 정책, 일치율 원형 그래프)
  - 3개: 큰 칸 1 + 2열 카드 1줄
  - 4개: 큰 칸 1 + 2열 카드 1줄 + 가로로 긴 카드 1
  - 5개: 큰 칸 1 + 2열 카드 2줄
  레이아웃은 실제 정책 개수(len(items))로 정한다. 남은 카드가 홀수면 마지막 카드가 가로로 길어진다.

이미지 만들기에는 Playwright(크롬)를 쓴다. 처음 한 번 설치:
  pip install playwright
  python -m playwright install chromium
"""

import base64
import os
import smtplib
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from html import escape
from pathlib import Path

ASSET_DIR = Path(__file__).resolve().parent / "assets"
BASE_DIR = Path(__file__).resolve().parents[2]

# 고양이 이미지 (팀 제작): 위에서부터 찾은 첫 파일을 그대로 쓴다
CAT_FILES = [
    BASE_DIR / "images" / "cat_hello.png",
    BASE_DIR / "assets" / "cat_hello.png",
]

# 팀 컬러칩
RED = "#F4403D"          # 로고·아이콘, 상시·D-Day
RED_SOFT = "#FDECEB"     # 선택 배경
SLATE = "#536B85"        # 예정·확인필요
GRAY = "#9A9A9A"         # 종료·마감, 낮은 일치율
TEAL = "#3F6B73"         # 상시 배지 (시안)
DARK, SUB, LINE = "#222222", "#8A8A8A", "#F2E4E4"
PAPER = "#FDEEEE"        # 이미지 아래 배경 (연분홍)

FONT = ("'Pretendard','Pretendard Variable','Malgun Gothic','Apple SD Gothic Neo',"
        "'Noto Sans CJK KR','Noto Sans KR',sans-serif")
FONT_CSS = "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css"

WIDTH = 600              # 메일 본문 너비 (이미지는 2배 해상도로 만들어 선명하게)
HIGH_SCORE = 60          # 이 이상이면 일치율을 진하게, 미만이면 회색으로


def site_url():
    """하단 버튼과 이미지가 여는 주소 = 청년정책 통합검색(맞춤정책추천) 페이지.
    .env 의 POLICY_PAGE_URL 에 주소를 넣으면 그 주소를 그대로 쓴다.
    없으면 SITE_URL(기본 http://localhost:8501) 뒤에 /맞춤정책추천 을 붙인다.
    (배포 주소가 생기면 .env 의 SITE_URL 만 바꾸면 된다)"""
    page = (os.getenv("POLICY_PAGE_URL") or "").strip()
    if page:
        return page
    base = (os.getenv("SITE_URL") or "http://localhost:8501").strip().rstrip("/")
    return f"{base}/맞춤정책추천"


# ---------------------------------------------------------------
# 0. 이미지 재료
# ---------------------------------------------------------------

def _cat_uri():
    """팀이 만든 고양이 이미지(images/cat_hello.png)를 그대로 넣는다. 가공하지 않는다."""
    path = next((f for f in CAT_FILES if f.exists()), None)
    if path is None:
        return ""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def _icon(name, color=RED, size=12):
    paths = {
        "calendar": (f'<rect x="2" y="3.5" width="12" height="10.5" rx="2" fill="none" stroke="{color}" stroke-width="1.6"/>'
                     f'<path d="M2 7h12M5.5 2v3M10.5 2v3" stroke="{color}" stroke-width="1.6" stroke-linecap="round"/>'),
        "bookmark": f'<path d="M4 2h8a1 1 0 0 1 1 1v11l-5-3.2L3 14V3a1 1 0 0 1 1-1z" fill="{color}"/>',
        "sparkle": f'<path d="M8 1l1.6 5.4L15 8l-5.4 1.6L8 15l-1.6-5.4L1 8l5.4-1.6z" fill="{color}"/>',
        "check": f'<path d="M3 8.5l3.2 3L13 4.5" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    }
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 16 16" style="vertical-align:-1px;flex:none;">'
            f'{paths[name]}</svg>')


# ---------------------------------------------------------------
# 1. 카드 부품
# ---------------------------------------------------------------

def _status_chip(item):
    status = item.get("status") or ""
    d = item.get("d_day")
    if status == "마감임박":
        label = "D-Day" if d == 0 else (f"D-{d}" if isinstance(d, int) else "마감임박")
        return f'<span class="chip" style="background:{RED};color:#fff;">{escape(label)}</span>'
    if status == "상시":
        return f'<span class="chip" style="background:{TEAL};color:#fff;">상시</span>'
    if status in ("공고 확인", "확인 필요"):
        return f'<span class="chip" style="background:{SLATE};color:#fff;">확인 필요</span>'
    if status in ("진행중", "매월 접수"):
        return f'<span class="chip line" style="border-color:{RED};color:{RED};">{escape(status)}</span>'
    if status == "모집 예정":
        return f'<span class="chip line" style="border-color:{SLATE};color:{SLATE};">모집 예정</span>'
    if status in ("마감", "모집 종료"):
        return f'<span class="chip" style="background:{GRAY};color:#fff;">{escape(status)}</span>'
    return f'<span class="chip line" style="border-color:{GRAY};color:{GRAY};">{escape(status)}</span>' if status else ""


def _period_text(item):
    period = item.get("period") or "공고 확인"
    return {"공고 확인": "공고에서 확인 필요", "상시": "상시 모집"}.get(period, period)


def _meta(item):
    if item.get("origin") == "스크랩":
        origin = f'{_icon("bookmark")}<span>내가 스크랩한 정책</span>'
    else:
        origin = f'{_icon("sparkle")}<span>AI가 고른 맞춤 정책</span>'
    return (f'<div class="meta">{_icon("calendar")}<b class="red">신청기간</b>'
            f'<b>{escape(_period_text(item))}</b></div>'
            f'<div class="meta sub">{origin}</div>')


def _score_block(item):
    score = item.get("score")
    strong = score is not None and score >= HIGH_SCORE
    color = DARK if strong else GRAY
    bar = SLATE if strong else GRAY
    number = f"{score}%" if score is not None else "–"
    width = max(0, min(100, score or 0))
    return (f'<div class="score">'
            f'<div class="score-row"><span class="score-label">AI 조건 일치율</span>'
            f'<span class="score-num" style="color:{color};">{number}</span></div>'
            f'<div class="bar"><i style="width:{width}%;background:{bar};"></i></div>'
            f'<div class="note">{escape(item.get("score_note") or "")}</div></div>')


def _card(item, wide=False):
    head = (f'<div class="chips"><span class="chip" style="background:{RED_SOFT};color:{RED};">'
            f'{escape(item.get("category") or "")}</span>{_status_chip(item)}</div>'
            f'<div class="ptitle">{escape(item.get("title") or "")}</div>'
            f'<div class="teaser">{escape(item.get("teaser") or "")}</div>{_meta(item)}')
    if wide:
        return f'<div class="card wide"><div class="left">{head}</div>{_score_block(item)}</div>'
    return f'<div class="card"><div class="body">{head}</div>{_score_block(item)}</div>'


def _ring(score):
    r = 50
    circumference = 2 * 3.14159 * r
    filled = circumference * max(0, min(100, score or 0)) / 100
    return (f'<svg width="132" height="132" viewBox="0 0 120 120">'
            f'<circle cx="60" cy="60" r="58" fill="none" stroke="{RED}" stroke-width="1" opacity="0.55"/>'
            f'<circle cx="60" cy="60" r="{r}" fill="none" stroke="{RED_SOFT}" stroke-width="7"/>'
            f'<circle cx="60" cy="60" r="{r}" fill="none" stroke="{RED}" stroke-width="7" stroke-linecap="round" '
            f'stroke-dasharray="{filled:.1f} {circumference:.1f}" transform="rotate(-90 60 60)"/></svg>')


def _given_name(name):
    """'이하영' → '하영' (세 글자 한글 이름일 때만). 그 외는 그대로."""
    if len(name) == 3 and all("가" <= ch <= "힣" for ch in name):
        return name[1:]
    return name


def _hero(item, letter):
    score = item.get("score")
    number = f'{score}<small>%</small>' if score is not None else "–"
    label = f'{letter.get("period_label") or "이번 주"} {_given_name(letter["user_name"])}님께 가장 잘 맞는 정책'
    conditions = item.get("conditions") or []
    cond_html = ""
    if conditions:
        chips = "".join(f'<span class="cond">{_icon("check", SLATE, 11)}{escape(c)}</span>' for c in conditions)
        cond_html = f'<div class="conds">{chips}</div>'
    return f"""
  <div class="hero">
    <span class="hero-label">{escape(label)}</span>
    <div class="hero-body">
      <div class="hero-main">
        <div class="chips"><span class="chip" style="background:#E8EEF4;color:{SLATE};">{escape(item.get("category") or "")}</span>{_status_chip(item)}</div>
        <div class="ptitle">{escape(item.get("title") or "")}</div>
        <div class="teaser">{escape(item.get("teaser") or "")}</div>
        {_meta(item)}
      </div>
      <div class="ring">
        <div class="ring-box">{_ring(score)}
          <div class="ring-text"><div class="ring-num">{number}</div><div class="ring-label">AI 조건 일치율</div></div>
        </div>
        <div class="note center">{escape(item.get("score_note") or "")}</div>
      </div>
    </div>{cond_html}
  </div>"""


def _rest(items):
    """큰 칸을 뺀 나머지: 2열로 놓고, 개수가 홀수면 마지막 카드를 가로로 길게."""
    cards = []
    for n, item in enumerate(items):
        wide = len(items) % 2 == 1 and n == len(items) - 1
        cards.append(_card(item, wide=wide))
    return "".join(cards)


# ---------------------------------------------------------------
# 2. 소식지 이미지용 HTML (디자인 시안과 같은 구성)
# ---------------------------------------------------------------

CSS = f"""
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ background: {PAPER}; font-family: {FONT}; color: {DARK}; -webkit-font-smoothing: antialiased; }}
#letter {{ width: {WIDTH}px; background: linear-gradient(180deg, #FDE7E7 0%, {PAPER} 40%, #FFF4F4 100%); padding-bottom: 16px; }}
.red {{ color: {RED}; }}
.head {{ position: relative; overflow: hidden; color: #fff; padding: 24px 26px 118px;
  background: linear-gradient(135deg, #F7615C 0%, {RED} 50%, #E8302D 100%); border-radius: 0 0 36px 36px; }}
.head .circle {{ position: absolute; right: -150px; top: -40px; width: 440px; height: 440px; border-radius: 50%;
  background: rgba(255,255,255,0.08); }}
.top {{ position: relative; display: flex; justify-content: space-between; align-items: center; }}
.logo {{ font-size: 15px; font-weight: 900; font-style: italic; letter-spacing: -0.2px; }}
.issue {{ font-size: 12px; font-weight: 600; }}
.head-body {{ position: relative; display: flex; justify-content: space-between; }}
.kicker {{ display: inline-block; margin-top: 20px; background: #fff; color: {RED}; font-size: 12px; font-weight: 800;
  padding: 5px 12px; border-radius: 999px; }}
.title {{ margin-top: 12px; font-size: 25px; line-height: 1.38; letter-spacing: -0.7px; font-weight: 500; }}
.title b {{ font-weight: 900; }}
.title .num {{ font-size: 34px; font-weight: 900; line-height: 1; }}
.sub {{ margin-top: 14px; font-size: 13px; line-height: 1.7; }}
.head-right {{ width: 190px; display: flex; flex-direction: column; align-items: flex-end; justify-content: flex-end; }}
.cat {{ width: 165px; height: auto; margin: 6px 0 8px; }}
.legend {{ display: flex; gap: 10px; font-size: 11px; font-weight: 600; white-space: nowrap; opacity: 0.55; }}
.legend span {{ display: inline-flex; align-items: center; gap: 4px; }}

.hero {{ position: relative; margin: -100px 26px 0; background: #fff; border-radius: 22px; padding: 20px 22px 18px;
  box-shadow: 0 10px 26px rgba(200,60,60,0.12); }}
.hero-label {{ display: inline-block; border: 1.5px solid {RED}; color: {RED}; font-size: 11.5px; font-weight: 800;
  padding: 4px 11px; border-radius: 999px; }}
.hero-body {{ display: flex; gap: 14px; align-items: center; margin-top: 12px; }}
.hero-main {{ flex: 1; min-width: 0; }}
.hero .ptitle {{ font-size: 19px; margin: 9px 0 5px; }}
.hero .teaser {{ font-size: 12.5px; }}
.ring {{ width: 140px; flex: none; text-align: center; }}
.ring-box {{ position: relative; width: 132px; height: 132px; margin: 0 auto; }}
.ring-text {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; }}
.ring-num {{ font-size: 34px; font-weight: 900; letter-spacing: -1px; line-height: 1; }}
.ring-num small {{ font-size: 15px; font-weight: 800; margin-left: 1px; }}
.ring-label {{ font-size: 10.5px; color: #666; font-weight: 600; margin-top: 4px; }}
.conds {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 14px; padding-top: 14px; border-top: 1.5px dashed #E6DADA; }}
.cond {{ display: inline-flex; align-items: center; gap: 3px; font-size: 11px; font-weight: 600; color: {SLATE};
  border: 1px solid #DDE4EC; background: #F7F9FB; padding: 3px 9px; border-radius: 999px; }}

.grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 12px 26px 0; }}
.card {{ background: #fff; border-radius: 18px; padding: 16px 16px 14px; display: flex; flex-direction: column;
  box-shadow: 0 4px 14px rgba(200,60,60,0.06); }}
.card .body {{ flex: 1; }}
.card.wide {{ grid-column: 1 / -1; flex-direction: row; align-items: center; gap: 16px; }}
.card.wide .left {{ flex: 1; min-width: 0; }}
.card.wide .score {{ width: 175px; flex: none; margin: 0; padding: 0 0 0 16px; border-top: 0; border-left: 1px solid {LINE}; }}
.chips {{ display: flex; gap: 5px; white-space: nowrap; overflow: hidden; }}
.chip {{ display: inline-block; font-size: 11px; font-weight: 800; padding: 3px 9px; border-radius: 7px; line-height: 1.3; }}
.chip.line {{ background: #fff; border: 1.3px solid; padding: 2px 8px; }}
.ptitle {{ font-size: 15px; font-weight: 900; line-height: 1.4; letter-spacing: -0.3px; margin: 9px 0 4px;
  display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }}
.teaser {{ font-size: 12px; color: #666; line-height: 1.55;
  display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }}
.meta {{ display: flex; align-items: center; gap: 5px; font-size: 11.5px; margin-top: 8px; white-space: nowrap; overflow: hidden; }}
.meta.sub {{ margin-top: 4px; color: #666; }}
.meta b {{ font-weight: 800; }}
.score {{ margin-top: 12px; padding-top: 10px; border-top: 1px solid {LINE}; }}
.score-row {{ display: flex; justify-content: space-between; align-items: baseline; }}
.score-label {{ font-size: 11.5px; color: #666; font-weight: 600; }}
.score-num {{ font-size: 26px; font-weight: 900; letter-spacing: -0.8px; }}
.bar {{ height: 5px; border-radius: 9px; background: #FBE7E7; margin-top: 6px; overflow: hidden; }}
.bar i {{ display: block; height: 100%; border-radius: 9px; }}
.note {{ font-size: 10.5px; color: {GRAY}; margin-top: 6px; }}
.note.center {{ text-align: center; }}
"""


def letter_html(letter):
    """letter = {"user_name", "interest", "period_label", "issue", "layout", "items": [...]} → 이미지로 찍을 HTML.
    items[0] 이 맨 위 큰 칸. 각 item 은 category, status, title, teaser, period, origin, score, score_note
    (선택: d_day → 'D-7' 표시, conditions → 큰 칸 아래 조건 칩)."""
    items = letter["items"]
    name = escape(letter["user_name"])
    interest = escape(letter.get("interest") or "청년정책")
    period = escape(letter.get("period_label") or "이번 주")
    cat = _cat_uri()
    cat_html = f'<img class="cat" src="{cat}" alt="">' if cat else ""
    rest = items[1:]
    grid = f'<div class="grid">{_rest(rest)}</div>' if rest else ""
    hero = _hero(items[0], letter) if items else ""
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<link rel="stylesheet" href="{FONT_CSS}">
<style>{CSS}</style></head>
<body><div id="letter">
  <div class="head">
    <div class="circle"></div>
    <div class="top"><span class="logo">CATCH UP</span><span class="issue">{escape(letter.get("issue") or "")}</span></div>
    <div class="head-body">
      <div>
        <span class="kicker">{period} 청년 정책 추천 소식</span>
        <div class="title"><b>{name}님</b>만을 위한<br><b>맞춤정책</b> <span class="num">{len(items)}</span><b>건</b>이 도착했어요</div>
        <div class="sub"><b>{interest}</b>에 관심이 많은 {name}님께<br>꼭 맞는 정책만 골라 소개해드려요.</div>
      </div>
      <div class="head-right">
        {cat_html}
        <div class="legend"><span>{_icon("bookmark", "rgba(255,255,255,0.9)")}스크랩한 정책</span>
          <span>{_icon("sparkle", "rgba(255,255,255,0.9)")}AI 맞춤 추천</span></div>
      </div>
    </div>
  </div>
  {hero}
  {grid}
</div></body></html>"""


def render_png(letter, path):
    """소식지 HTML 을 크롬으로 열어 이미지(PNG)로 저장. 2배 해상도."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": 1000}, device_scale_factor=2)
        page.set_content(letter_html(letter), wait_until="domcontentloaded")
        try:  # 웹 글꼴(Pretendard)을 받을 수 있으면 기다림. 인터넷이 안 되면 기본 글꼴로 진행
            page.wait_for_load_state("load", timeout=5000)
            page.evaluate("document.fonts.ready.then(() => true)")
        except Exception:
            pass
        page.wait_for_timeout(200)
        page.locator("#letter").screenshot(path=str(path))
        browser.close()
    return Path(path)


# ---------------------------------------------------------------
# 3. 메일 HTML: [소식지 이미지] + [홈페이지 버튼] + 안내 문구
# ---------------------------------------------------------------

def email_html(letter, image_src, cat_src=None):
    """cat_src 는 예전 버전과 호출 모양을 맞추려고 남겨 둔 인자 (지금은 쓰지 않음)."""
    url = escape(site_url())
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#F2EFEB;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F2EFEB;"><tr><td align="center" style="padding:16px 8px;">
<table role="presentation" width="{WIDTH}" cellpadding="0" cellspacing="0" style="width:100%;max-width:{WIDTH}px;background:#FFF4F4;">
  <tr><td><a href="{url}" target="_blank"><img src="{image_src}" width="{WIDTH}" alt="{escape(letter['user_name'])}님을 위한 맞춤 청년정책 소식"
      style="display:block;width:100%;max-width:{WIDTH}px;height:auto;border:0;"></a></td></tr>
  <tr><td style="padding:4px 26px 6px;">
    <a href="{url}" target="_blank" style="display:block;background:{RED};border-radius:999px;padding:15px 18px;text-decoration:none;
       font-family:{FONT};text-align:center;color:#ffffff;font-size:16px;font-weight:800;">
      홈페이지에서 상세내용 확인하기 &nbsp;&rarr;</a>
  </td></tr>
  <tr><td style="padding:16px 22px 24px;text-align:center;font-family:{FONT};font-size:11px;color:#B39A9A;line-height:1.8;">
    추천 결과는 신청 자격을 확정하지 않습니다. 실제 자격과 접수 상태는 공식 공고에서 확인해 주세요.<br>
    청년정책을 쉽게, <b style="color:{RED};font-style:italic;">CATCH UP</b><br>
    소식지 수신 설정은 마이페이지 &gt; 소식지 설정에서 바꿀 수 있어요.</td></tr>
</table></td></tr></table></body></html>"""


def plain_text(letter):
    lines = [f"[케첩레터] {letter['user_name']}님만을 위한 맞춤 정책이 도착했어요", ""]
    for i in letter["items"]:
        lines.append(f"- [{i['category']}·{i['status']}] {i['title']} (신청기간 {i['period']})")
    lines += ["", f"홈페이지에서 상세내용 확인하기: {site_url()}"]
    return "\n".join(lines)


def preview_html(letter, png_path):
    """내 컴퓨터에서 메일 모양을 미리 보는 파일 (이미지를 파일 안에 넣어 혼자 열림)."""
    image = "data:image/png;base64," + base64.b64encode(Path(png_path).read_bytes()).decode()
    return email_html(letter, image)


def build_message(letter, png_path, sender, receiver, subject):
    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = formataddr(("케첩레터", sender))
    message["To"] = receiver
    message.attach(MIMEText(plain_text(letter), "plain", "utf-8"))
    related = MIMEMultipart("related")
    related.attach(MIMEText(email_html(letter, "cid:letter"), "html", "utf-8"))
    image = MIMEImage(Path(png_path).read_bytes(), "png")
    image.add_header("Content-ID", "<letter>")
    image.add_header("Content-Disposition", "inline", filename="letter.png")
    related.attach(image)
    message.attach(related)
    return message


def send_message(message, sender, password, receiver):
    host = os.getenv("MAIL_SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("MAIL_SMTP_PORT", "465"))
    with smtplib.SMTP_SSL(host, port, timeout=30) as server:
        server.login(sender, password)
        server.sendmail(sender, [receiver], message.as_string())
