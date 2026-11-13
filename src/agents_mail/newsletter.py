"""케첩레터 소식지: 이미지 만들기 · 메일 조립 · 발송 (담당: 김예원)

팀 결정
  - 소식지 본문은 '한 장의 이미지'로 만든다 (메일 앱마다 깨지는 문제를 피함)
  - 정책 카드 안에는 버튼이 없다
  - 맨 아래 '홈페이지에서 상세내용 확인하기' 버튼만 맞춤정책 안내 페이지로 연결한다
    (이미지 안의 글자는 누를 수 없으므로, 버튼은 이미지 아래에 실제 HTML 버튼으로 넣는다.
     이미지 전체도 같은 페이지로 연결해 둔다)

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

# 색은 세 가지: 케첩 빨강 · 연분홍 · 진회색 (그 외 흰색·회색 글자)
RED, PINK, DARK = "#E9282D", "#FFF1F1", "#222222"
SUB, LINE, PAPER = "#8A8A8A", "#F0E4E4", "#FAF8F5"
FONT = "'Pretendard','Apple SD Gothic Neo','Malgun Gothic','Noto Sans CJK KR',sans-serif"

WIDTH = 600  # 메일 본문 너비 (이미지는 2배 해상도로 만들어 선명하게)


def site_url():
    """하단 버튼이 여는 정책찾기(맞춤정책 안내) 페이지 주소.
    .env 의 POLICY_PAGE_URL 에 브라우저 주소창의 주소를 그대로 넣으면 그 주소를 쓴다.
    없으면 SITE_URL(기본 http://localhost:8501) 뒤에 /맞춤정책추천 을 붙인다."""
    page = (os.getenv("POLICY_PAGE_URL") or "").strip()
    if page:
        return page
    base = os.getenv("SITE_URL", "http://localhost:8501").rstrip("/")
    return f"{base}/맞춤정책추천"


def _data_uri(file):
    return "data:image/png;base64," + base64.b64encode((ASSET_DIR / file).read_bytes()).decode()


# ---------------------------------------------------------------
# 1. 소식지 이미지용 HTML (디자인 시안과 같은 구성)
# ---------------------------------------------------------------

def _chip(text, filled=False):
    if filled:
        return (f'<span style="display:inline-block;font-size:11px;font-weight:700;color:#fff;background:{RED};'
                f'padding:2px 9px;border-radius:999px;margin-left:4px;">{escape(text)}</span>')
    return (f'<span style="display:inline-block;font-size:11px;font-weight:700;color:{DARK};background:#fff;'
            f'border:1px solid #DDD;padding:1px 9px;border-radius:999px;margin-left:4px;">{escape(text)}</span>')


CARD_HEIGHT = 272  # 모든 카드 같은 크기 (글이 길면 두 줄까지만 보이고 … 처리)
CLAMP = "display:-webkit-box;-webkit-box-orient:vertical;overflow:hidden;"


def _card(item):
    origin = "내가 스크랩한 정책" if item["origin"] == "스크랩" else "AI가 고른 맞춤 정책"
    score = item.get("score")
    score_html = ""
    if score is not None:
        score_html = (
            f'<div style="position:absolute;right:15px;bottom:12px;text-align:right;">'
            f'<div style="font-size:11px;color:{DARK};"><b style="color:{RED};">AI</b> 조건 일치율</div>'
            f'<div style="font-size:36px;font-weight:900;color:{RED};line-height:1.05;letter-spacing:-1px;">{score}%</div>'
            f'<div style="font-size:10px;color:{SUB};">{escape(item.get("score_note", ""))}</div></div>'
        )
    return (
        f'<td style="width:50%;vertical-align:top;padding:6px;">'
        f'<div style="position:relative;height:{CARD_HEIGHT}px;background:#fff;border:1px solid {LINE};'
        f'border-radius:18px;padding:16px 15px 14px;overflow:hidden;">'
        f'<div style="height:22px;white-space:nowrap;overflow:hidden;"><span style="display:inline-block;font-size:11px;font-weight:700;color:{RED};background:{PINK};'
        f'padding:2px 9px;border-radius:999px;">✓ {escape(item["category"])}</span>'
        f'{_chip(item["status"], filled=item["status"] == "마감임박")}</div>'
        f'<div style="font-size:15.5px;font-weight:800;color:{DARK};margin:8px 0 4px;line-height:1.4;height:44px;'
        f'{CLAMP}-webkit-line-clamp:2;">{escape(item["title"])}</div>'
        f'<div style="font-size:12.5px;color:#666;line-height:1.6;height:40px;{CLAMP}-webkit-line-clamp:2;">'
        f'{escape(item["teaser"])}</div>'
        f'<div style="font-size:12px;color:{DARK};margin-top:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">'
        f'<span style="color:{RED};">✓</span> <b>신청기간</b> {escape(item["period"])}</div>'
        f'<div style="font-size:11px;color:{SUB};margin-top:2px;"><span style="color:{RED};">✓</span> {origin}</div>'
        f'{score_html}</div></td>'
    )


def letter_html(letter):
    """letter = {"user_name", "interest", "period_label", "issue", "items": [...]} → 이미지로 찍을 HTML."""
    items = letter["items"]
    rows = []
    for k in range(0, len(items), 2):
        pair = items[k:k + 2]
        cells = "".join(_card(i) for i in pair)
        if len(pair) == 1:
            cells += '<td style="width:50%;"></td>'
        rows.append(f"<tr>{cells}</tr>")
    name, interest = escape(letter["user_name"]), escape(letter["interest"])
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: {PAPER}; font-family: {FONT}; }}
  #letter {{ width: {WIDTH}px; background: {PAPER}; }}
</style></head>
<body><div id="letter">
  <div style="position:relative;background:linear-gradient(135deg,#F2393E 0%,{RED} 60%,#D91F25 100%);padding:20px 24px 26px;overflow:hidden;">
    <div style="position:absolute;right:-60px;top:-80px;width:260px;height:260px;border-radius:50%;background:rgba(255,255,255,0.08);"></div>
    <table style="width:100%;border-collapse:collapse;"><tr>
      <td><img src="{_data_uri('logo_white.png')}" style="height:20px;display:block;"></td>
      <td style="text-align:right;color:#fff;font-size:11px;opacity:0.95;">{escape(letter["issue"])}</td></tr></table>
    <table style="width:100%;border-collapse:collapse;margin-top:18px;"><tr>
      <td style="vertical-align:middle;color:#fff;">
        <div style="font-size:13px;opacity:0.95;">{escape(letter["period_label"])} 청년 정책 추천 소식</div>
        <div style="font-size:27px;font-weight:900;line-height:1.38;margin-top:10px;letter-spacing:-0.8px;">
          {name}님만을 위한<br>맞춤 정책이 도착했어요</div>
        <div style="font-size:13px;line-height:1.7;margin-top:14px;opacity:0.95;">
          <b>{interest}</b>에 관심이 많은 {name}님께<br>꼭 맞는 정책만 골라 소개해드려요</div></td>
      <td style="width:170px;text-align:right;vertical-align:middle;">
        <img src="{_data_uri('cat_icon.png')}" style="width:160px;height:auto;border-radius:24px;"></td>
    </tr></table>
  </div>
  <div style="text-align:center;font-size:12px;color:{SUB};padding:14px 0 6px;">
    <span style="color:{RED};">✓</span> 스크랩한 정책 &nbsp; <span style="color:{RED};">✓</span> AI 맞춤 추천</div>
  <div style="background:{PINK};border-radius:22px;margin:4px 14px 18px;padding:8px;">
    <table style="width:100%;border-collapse:collapse;">{"".join(rows)}</table>
  </div>
</div></body></html>"""


def render_png(letter, path):
    """소식지 HTML 을 크롬으로 열어 이미지(PNG)로 저장. 2배 해상도."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": 800}, device_scale_factor=2)
        page.set_content(letter_html(letter))
        page.wait_for_timeout(200)
        page.locator("#letter").screenshot(path=str(path))
        browser.close()
    return Path(path)


# ---------------------------------------------------------------
# 2. 메일 HTML: [소식지 이미지] + [홈페이지 버튼] + 안내 문구
# ---------------------------------------------------------------

def email_html(letter, image_src, cat_src):
    url = escape(site_url())
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#F2EFEB;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F2EFEB;"><tr><td align="center" style="padding:16px 8px;">
<table role="presentation" width="{WIDTH}" cellpadding="0" cellspacing="0" style="width:100%;max-width:{WIDTH}px;background:{PAPER};">
  <tr><td><a href="{url}" target="_blank"><img src="{image_src}" width="{WIDTH}" alt="{escape(letter['user_name'])}님을 위한 맞춤 청년정책 소식"
      style="display:block;width:100%;max-width:{WIDTH}px;height:auto;border:0;"></a></td></tr>
  <tr><td style="padding:2px 18px 6px;">
    <a href="{url}" target="_blank" style="display:block;background:{RED};border-radius:999px;padding:12px 18px;text-decoration:none;
       font-family:{FONT};text-align:center;color:#ffffff;font-size:16px;font-weight:700;">
      홈페이지에서 상세내용 확인하기 &nbsp;⟶ &nbsp;<img src="{cat_src}" width="30" height="25" alt="" style="vertical-align:middle;border:0;"></a>
  </td></tr>
  <tr><td style="padding:14px 22px 22px;text-align:center;font-family:{FONT};font-size:11px;color:{SUB};line-height:1.7;">
    추천 결과는 신청 자격을 확정하지 않습니다. 실제 자격과 접수 상태는 공식 공고에서 확인해 주세요.<br>
    청년정책을 쉽게, <b style="color:{RED};font-style:italic;">CATCH UP</b><br>
    <span style="font-size:10.5px;">소식지 수신 설정은 마이페이지 &gt; 소식지 설정에서 바꿀 수 있어요.</span></td></tr>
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
    return email_html(letter, image, _data_uri("cat_line_white.png"))


def build_message(letter, png_path, sender, receiver, subject):
    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = formataddr(("케첩레터", sender))
    message["To"] = receiver
    message.attach(MIMEText(plain_text(letter), "plain", "utf-8"))
    related = MIMEMultipart("related")
    related.attach(MIMEText(email_html(letter, "cid:letter", "cid:cat"), "html", "utf-8"))
    for cid, data in (("letter", Path(png_path).read_bytes()), ("cat", (ASSET_DIR / "cat_line_white.png").read_bytes())):
        image = MIMEImage(data, "png")
        image.add_header("Content-ID", f"<{cid}>")
        image.add_header("Content-Disposition", "inline", filename=f"{cid}.png")
        related.attach(image)
    message.attach(related)
    return message


def send_message(message, sender, password, receiver):
    host = os.getenv("MAIL_SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("MAIL_SMTP_PORT", "465"))
    with smtplib.SMTP_SSL(host, port, timeout=30) as server:
        server.login(sender, password)
        server.sendmail(sender, [receiver], message.as_string())
