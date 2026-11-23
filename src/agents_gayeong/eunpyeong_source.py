"""은평구청 수집 도구 (수집 에이전트용, 담당: 이가영)

방식
  - 자동 탐색: 시작 페이지(EUNPYEONG_SEED_KEYS)에서 왼쪽 하위 메뉴 링크(contents.do?key=...)를 따라가며
    상단 경로가 '복지 > 청년' 인 페이지 중 정책 본문(대상·내용·신청 등)이 있는 페이지를 모두 찾는다.
  - 등록 목록(EUNPYEONG_PAGES)의 페이지는 탐색 결과와 상관없이 항상 포함한다. (검색 키워드를 직접 지정한 페이지)
  - 페이지 본문과 상단 경로(메뉴 경로)를 실시간으로 가져와(requests + BeautifulSoup)
  - 경로로 분야·마감 여부를 코드로 확정하고
  - LLM 이 원문에서 나이·취업 상태·신청방법·검색 키워드 등을 정리한다. (원문에 없으면 null)
  - 최종 컬럼 정리는 schema.finalize 가 한다.

※ 발표 시 설명: "은평구청 '복지 > 청년' 메뉴를 따라가며 정책 페이지를 자동으로 찾고,
   본문과 메뉴 경로는 실시간으로 수집한다. 다른 구청도 시작 페이지만 바꾸면 같은 방식으로 확장된다."

자동 탐색만 확인 (프로젝트 최상위 폴더에서, LLM 호출 없음):
  python -X utf8 -m src.agents_gayeong.eunpyeong_source --discover

단독 확인 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.eunpyeong_source
"""

import json
import os
import re
import sys
import time
from collections import deque
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import OpenAI

from src.agents_gayeong import region_names, schema

load_dotenv()

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
HEADERS = {"User-Agent": "Mozilla/5.0 (CatchupLetter student project)"}

SOURCE_NAME = "은평구청"
DEFAULT_REGION = "서울특별시 은평구"     # 구청 사업이므로 원문에 지역이 없을 때 쓰는 기본값
HINT_SIDO = "서울특별시"                 # '은평구' 같은 약칭을 정식 명칭으로 바꿀 때 참고

# 자동 탐색 설정 ------------------------------------------------------------
BASE_URL = "https://www.ep.go.kr/www/contents.do?key={key}"
# 탐색 시작 페이지의 key. '복지 > 청년' 메뉴 아래 페이지면 어느 것이든 된다.
# .env 로 바꿀 수 있다: EUNPYEONG_SEED_KEYS=906,4645  (비우면 자동 탐색을 하지 않고 등록 목록만 사용)
EUNPYEONG_SEED_KEYS = [k.strip() for k in os.getenv("EUNPYEONG_SEED_KEYS", "906,4645").split(",") if k.strip()]
REQUIRED_PATH = ["복지", "청년"]          # 상단 경로에 이 순서로 들어 있어야 수집 대상
# 수집에서 뺄 페이지 key (팀 확인 2026-11-23)
#   914  청년 일자리사업: 여러 사업을 묶어 소개하는 안내 페이지
#   3737 은평형 청년월세 지급신청: 3584(청년월세 지원사업) 선정자의 지급 절차라 같은 정책이 두 번 보임
EUNPYEONG_EXCLUDE_KEYS = {"914", "3737"}
MAX_DISCOVER_PAGES = int(os.getenv("EUNPYEONG_MAX_PAGES", "80"))   # 한 번에 읽는 페이지 수 상한
REQUEST_DELAY = float(os.getenv("EUNPYEONG_REQUEST_DELAY", "0.5"))  # 구청 서버 부담을 줄이는 요청 간격(초)

# 정책 본문인지 판단할 때 쓰는 항목 이름. 세 묶음 중 두 묶음 이상이 보이면 정책 페이지로 본다.
TARGET_WORDS = ("지원대상", "신청대상", "사업대상", "참여대상", "모집대상", "대상자", "지원 대상", "신청 대상", "사업 대상")
METHOD_WORDS = ("신청방법", "접수방법", "신청기간", "접수기간", "모집기간", "신청 방법", "접수 방법", "신청 기간", "모집 기간")
CONTENT_WORDS = ("지원내용", "사업내용", "지원규모", "지원금액", "지원 내용", "사업 내용", "지원 규모")
MARKER_GROUPS = (TARGET_WORDS, METHOD_WORDS, CONTENT_WORDS)

LOCATION_RE = re.compile(r"location|breadcrumb|path|navi(?!gation-)|page_?nav", re.I)
SIDE_MENU_RE = re.compile(r"lnb|snb|side|left_?menu|sub_?menu|submenu|local_?nav|depth", re.I)
KEY_LINK_RE = re.compile(r"contents\.do\?(?:[^\"'#]*&)?key=(\d+)")

# 은평구청 '복지 > 청년' 메뉴 아래 정책 페이지 목록.
# menu_path 는 페이지 상단 경로를 그대로 적습니다. 새 페이지도 같은 형식으로 추가하세요.
EUNPYEONG_PAGES = [
    {
        "menu_path": [
            "복지", "청년", "청년 일자리 지원",
            "미취업청년 자격증 응시료 지원사업(마감)",
            "미취업청년 자격증 응시료 지원사업",
        ],
        "url": "https://www.ep.go.kr/www/contents.do?key=4645",
        "keywords": ["자격증", "응시료", "시험", "어학", "취업"],
    },
]

# 본문에 섞여 들어오는 아이콘 이름 등 (한 줄 전체가 이 글자일 때만 제거)
NOISE_LINES = {"경고", "주의", "확인하기", "안내", "알림"}
FOOTER_MARKERS = ("담당자 정보", "콘텐츠 정보관리", "만족도 조사")

EXTRACT_PROMPT = """너는 구청 청년정책 페이지 원문을 정리하는 도구다.
원문에 적힌 내용만 사용해 아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.

규칙
- 원문에 없거나 확실하지 않은 값은 반드시 null 로 둔다. 추측하거나 계산해서 채우지 않는다.
- 날짜는 원문에 연·월·일이 모두 있을 때만 YYYY-MM-DD 로 쓴다.
- 아래 네 항목은 허용 값 중에서만 고른다. 원문에 조건이 없으면 null, 제한이 없다고 적혀 있으면 ["무관"].
  · employment(취업상태): 재직자, 자영업자, 미취업자, 프리랜서, 일용근로자, (예비)창업자, 단기근로자, 영농종사자, 기타, 무관
  · education(학력): 고졸 미만, 고교 재학, 고졸 예정, 고교 졸업, 대학 재학, 대졸 예정, 대학 졸업, 석·박사, 기타, 무관
  · major(전공요건): 인문계열, 사회계열, 상경계열, 이학계열, 공학계열, 예체능계열, 농산업계열, 기타, 무관
  · special_target(특화분야): 중소기업, 여성, 기초생활수급자, 한부모가정, 장애인, 농업인, 군인, 지역인재, 기타, 무관
- employment 에는 원문에서 '지원 가능'하다고 적힌 취업 상태를 모두 넣는다. (예: '단기근로자의 경우 지원가능' → 단기근로자 포함)
- 취업 상태의 예외·조건부 문장('○○도 지원 가능', '○○는 제외', '3개월 이하' 등)은 employment_note 에 원문 그대로 모두 넣는다. 하나도 빠뜨리지 않는다.
- marital: 원문에 혼인 조건이 없으면 null.
- apply_type: 상시 접수면 "상시", 기간이 정해져 있으면 "기간", 원문에 '마감'이 표시되어 있으면 "마감", 알 수 없으면 null.
- details 의 각 항목에는 원문 문장을 거의 그대로 옮긴다.
- category: 정책 분야를 일자리, 주거, 교육·직업·훈련, 금융·복지·문화, 참여·기타 중 하나로 고른다.
- keywords: 사람들이 이 정책을 찾을 때 쓸 만한 단어 3~5개. 원문에 나온 명사로 쓴다. (예: "자격증", "응시료")

{"title": "정책명",
 "category": "분야", "keywords": ["검색 단어"],
 "age_min": 숫자 또는 null, "age_max": 숫자 또는 null,
 "region": ["원문에 적힌 대상 지역"],
 "marital": "무관" | "미혼" | "기혼" | null,
 "employment": ["허용 값"], "education": ["허용 값"], "major": ["허용 값"], "special_target": ["허용 값"],
 "employment_note": "취업 상태 예외·조건부 문장 또는 null",
 "income": {"text": "원문 소득 조건 또는 null", "type": "무관" | "연소득" | "중위소득" | "기타" | null, "value": 숫자 또는 null},
 "apply_type": "기간" | "상시" | "마감" | null,
 "apply_start": "YYYY-MM-DD" 또는 null, "apply_end": "YYYY-MM-DD" 또는 null,
 "apply_period_text": "원문의 신청기간 문장 또는 null",
 "details": {"상세내용": "", "신청방법": "", "제출서류": "", "유의사항": "", "문의처": ""}}
"""

# 페이지 가져오기: 본문 + 상단 경로

def page_id(url):
    """합의안 형식: EP-페이지번호 (예: EP-4645)"""
    key = parse_qs(urlparse(url).query).get("key", [""])[0]
    return f"EP-{key}" if key else "EP-" + re.sub(r"\W+", "", url)[-12:]


def get_soup(url):
    response = requests.get(url, headers=HEADERS, timeout=20)
    response.raise_for_status()
    if not response.encoding or response.encoding.lower() == "iso-8859-1":
        response.encoding = response.apparent_encoding   # 한글 깨짐 방지
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup


def clean_lines(text):
    """아이콘 글자 제거, 페이지 하단 담당자 정보 이후는 잘라내되 최종수정일은 남긴다."""
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]   # 특수 공백 정리
    updated = None
    for i, line in enumerate(lines):
        if line.startswith("최종수정일"):
            rest = line.replace("최종수정일", "").strip(" :")
            updated = rest or (lines[i + 1] if i + 1 < len(lines) else None)
    kept = []
    for line in lines:
        if any(line.startswith(marker) for marker in FOOTER_MARKERS):
            break
        if line in NOISE_LINES:
            continue
        kept.append(line)
    if updated:
        kept.append(f"최종수정일 {updated}")
    return "\n".join(kept)


def marker_count(text):
    """대상·신청·내용 세 묶음 중 몇 묶음의 항목 이름이 들어 있는지."""
    return sum(1 for words in MARKER_GROUPS if any(word in text for word in words))


def looks_like_policy(text):
    return marker_count(text or "") >= 2


def content_area(soup):
    """페이지 본문 영역. 은평구청은 <div id="contents"> 안에 본문이 있다. 없으면 페이지 전체."""
    return soup.find(id="contents") or soup.find("main") or soup


def smallest_block(soup, accept):
    best = None
    for element in soup.find_all(["div", "section", "article"]):
        text = element.get_text("\n", strip=True)
        if len(text) >= 40 and accept(text):
            if best is None or len(text) < len(best):
                best = text
    return best


def extract_body(soup):
    """정책 본문 영역을 찾는다.
    1) '지원대상'류와 '신청방법'류를 모두 포함하는 가장 작은 영역 (처음 등록한 응시료 페이지와 같은 기준)
    2) 없으면 대상·신청·내용 세 묶음 중 두 묶음 이상을 포함하는 가장 작은 영역
    3) 그래도 없으면 본문 영역 전체 (메뉴·머리말은 넣지 않는다)"""
    area = content_area(soup)
    best = smallest_block(area, lambda t: any(w in t for w in TARGET_WORDS) and any(w in t for w in METHOD_WORDS))
    if best is None:
        best = smallest_block(area, lambda t: marker_count(t) >= 2)
    if best is None:
        best = area.get_text("\n", strip=True)
    # 최종수정일이 본문 영역 밖에 있으면 페이지 전체에서 찾아 붙인다
    if "최종수정일" not in best:
        whole = soup.get_text("\n", strip=True).splitlines()
        for i, line in enumerate(whole):
            if line.strip().startswith("최종수정일"):
                best += "\n최종수정일\n" + (whole[i + 1].strip() if i + 1 < len(whole) else "")
                break
    return clean_lines(best)


def _attr_text(element):
    return " ".join([element.get("id") or ""] + list(element.get("class") or []))


def split_path(element):
    items = []
    for part in element.get_text("|", strip=True).split("|"):
        part = part.strip(" >›")
        if part and part not in ("홈", "HOME", "Home") and (not items or items[-1] != part):
            items.append(part)
    return items


def page_heading(soup):
    """페이지 제목: 본문 제목(h3·h2) → <title> 앞부분 순서로 찾는다."""
    for tag in ("h3", "h2", "h4"):
        for element in soup.find_all(tag):
            text = element.get_text(" ", strip=True)
            if 2 <= len(text) <= 60:
                return text
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    return re.split(r"\s*[|<>\-]\s*", title)[0].strip() or None


def read_menu_path(soup, title_hint=None):
    """상단 경로를 읽는다. 1) class·id 가 location/breadcrumb/path 인 영역 2) 제목이 들어간 짧은 경로 영역."""
    best = None
    for element in soup.find_all(["ol", "ul", "div", "nav", "p"]):
        if not LOCATION_RE.search(_attr_text(element)):
            continue
        text = element.get_text(" ", strip=True)
        if REQUIRED_PATH[0] in text and len(text) < 300:
            if best is None or len(text) < len(best.get_text(" ", strip=True)):
                best = element
    if best is not None:
        return split_path(best) or None
    title = title_hint or page_heading(soup)
    return extract_menu_path(soup, title) if title else None


def in_youth_branch(path):
    """경로에 REQUIRED_PATH 가 이 순서대로 들어 있는지 (예: 복지 > 청년 > …)."""
    position = -1
    for name in REQUIRED_PATH:
        found = next((i for i, part in enumerate(path or []) if i > position and part == name), None)
        if found is None:
            return False
        position = found
    return True


def key_of(url):
    match = KEY_LINK_RE.search(url or "")
    return match.group(1) if match else None


def menu_keys(soup, base_url):
    """하위 메뉴(왼쪽 메뉴)의 contents.do?key= 링크. 하위 메뉴 영역을 못 찾으면 페이지의 모든 링크를 쓰되
    '청년'이 들어간 링크를 앞에 둔다."""
    def keys_in(element):
        found = []
        for a in element.find_all("a", href=True):
            key = key_of(urljoin(base_url, a["href"]))
            if key and key not in [k for k, _ in found]:
                found.append((key, a.get_text(" ", strip=True)))
        return found

    menus = [el for el in soup.find_all(["div", "nav", "ul", "aside"]) if SIDE_MENU_RE.search(_attr_text(el))]
    # 메뉴 안에서 이름이 '청년'(REQUIRED_PATH 마지막)인 항목을 찾으면 그 아래 링크만 쓴다.
    # 은평구청은 상단 전체 메뉴(.lnb, 848개)와 왼쪽 메뉴(#side, 복지 전체 136개)에 모두 '청년' 항목이 있고,
    # 왼쪽 메뉴 쪽이 3단계 메뉴까지 펼쳐져 있으므로 링크가 가장 많은 '청년' 항목을 고른다.
    branch = None
    for menu in menus:
        for a in menu.find_all("a", href=True):
            if a.get_text(" ", strip=True) == REQUIRED_PATH[-1]:
                item = a.find_parent("li")
                if item is not None and (branch is None or len(item.find_all("a")) > len(branch.find_all("a"))):
                    branch = item
    if branch is not None:
        return [key for key, _ in keys_in(branch)]
    links = []
    for menu in menus:
        for key, text in keys_in(menu):
            if key not in [k for k, _ in links]:
                links.append((key, text))
    if not menus:                                         # 하위 메뉴 영역 자체가 없을 때만 전체 링크 사용
        links = keys_in(soup)
        links.sort(key=lambda item: 0 if "청년" in item[1] else 1)
    return [key for key, _ in links]


def extract_menu_path(soup, page_title):
    """상단 경로(복지 > 청년 > ... > 정책명)를 찾아 목록으로 돌려준다. 못 찾으면 None."""
    best = None
    for element in soup.find_all(["ol", "ul", "div", "nav", "p"]):
        text = element.get_text(" ", strip=True)
        if "복지" in text and "청년" in text and page_title in text and len(text) < 300:
            if best is None or len(text) < len(best.get_text(" ", strip=True)):
                best = element
    if best is None:
        return None
    items = []
    for part in best.get_text("|", strip=True).split("|"):
        part = part.strip(" >›")
        if part and part not in ("홈", "HOME", "Home") and (not items or items[-1] != part):
            items.append(part)
    return items or None


def fetch_page(page):
    if page.get("_prefetched"):                           # 자동 탐색 때 이미 읽은 페이지는 다시 요청하지 않음
        return page["_prefetched"]
    soup = get_soup(page["url"])
    live_path = read_menu_path(soup, page["menu_path"][-1])
    return {
        "raw_text": extract_body(soup),
        "menu_path": live_path or page["menu_path"],      # 실시간 경로 우선, 못 읽으면 등록값
        "menu_path_from": "실시간" if live_path else "등록 목록",
    }


# 자동 탐색: '복지 > 청년' 메뉴 아래 정책 페이지 찾기

def discover_pages(seed_keys=None, max_pages=None, fetch=None, delay=None):
    """시작 페이지에서 하위 메뉴 링크를 따라가며 '복지 > 청년' 경로의 정책 페이지를 찾는다.
    경로가 청년 메뉴 밖인 페이지는 수집하지도, 그 페이지의 링크를 따라가지도 않는다. (시작 페이지는 예외)"""
    seeds = list(EUNPYEONG_SEED_KEYS if seed_keys is None else seed_keys)
    limit = MAX_DISCOVER_PAGES if max_pages is None else max_pages
    fetch = fetch or get_soup
    delay = REQUEST_DELAY if delay is None else delay
    queue, seen, found, visited = deque(seeds), set(), [], 0
    while queue and visited < limit:
        key = queue.popleft()
        if key in seen or key in EUNPYEONG_EXCLUDE_KEYS:
            continue
        seen.add(key)
        url = BASE_URL.format(key=key)
        try:
            soup = fetch(url)
        except Exception as error:                      # 한 페이지 실패가 탐색 전체를 멈추지 않도록
            print(f"[은평구청] 탐색 실패: {url} ({error})")
            continue
        visited += 1
        path = read_menu_path(soup)
        in_branch = in_youth_branch(path)
        if not in_branch and key not in seeds:
            continue
        if in_branch:
            body = extract_body(soup)
            if looks_like_policy(body):
                found.append({"url": url, "menu_path": path, "keywords": [], "discovered": True,
                              "_prefetched": {"raw_text": body, "menu_path": path, "menu_path_from": "실시간"}})
        for next_key in menu_keys(soup, url):
            if next_key not in seen:
                queue.append(next_key)
        if delay:
            time.sleep(delay)
    return found


def load_pages(discover=True, **kwargs):
    """수집할 페이지 목록 = 등록 목록 + 자동 탐색 결과 (key 기준 중복 제거, 등록 목록의 키워드 우선).
    돌려주는 값: (pages, discovery_ok). 자동 탐색이 통째로 실패하면 discovery_ok=False."""
    pages = {page_id(p["url"]): dict(p) for p in EUNPYEONG_PAGES}
    ok = True
    if discover and EUNPYEONG_SEED_KEYS:
        try:
            for page in discover_pages(**kwargs):
                pid = page_id(page["url"])
                if pid in pages:
                    pages[pid]["_prefetched"] = page["_prefetched"]   # 등록 페이지도 다시 요청하지 않음
                else:
                    pages[pid] = page
        except Exception as error:
            print(f"[은평구청] 자동 탐색 실패: {error}")
            ok = False
    return list(pages.values()), ok


# 원문 → 공통 형식 (LLM 정리 + 코드 확정)

def parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    return json.loads(text)


def extract_fields(raw_text, client):
    response = client.responses.create(
        model=MODEL, instructions=EXTRACT_PROMPT, input=raw_text,
        temperature=0,                     # 같은 원문이면 최대한 같은 결과가 나오도록
    )
    return parse_json(response.output_text)


def normalize_regions(values):
    names = []
    for value in values or []:
        name = region_names.normalize_name(value, hint_sido=HINT_SIDO) if region_names.available() else None
        if name and name not in names:
            names.append(name)
    return names or [DEFAULT_REGION]


def policy_title(menu_path):
    """정책명 = 상단 경로에서 '복지 > 청년 > 분야' 다음 단계의 메뉴 이름. 끝의 '(마감)'은 뗀다.
    (경로 끝이 '지원 안내 사항' 같은 탭 이름인 페이지가 있어, 본문 제목보다 메뉴 이름이 정확하다)"""
    index = len(REQUIRED_PATH) + 1
    if not menu_path or len(menu_path) <= index:
        return None
    return re.sub(r"\s*\(마감\)\s*$", "", menu_path[index]).strip() or None


def menu_category(menu_path):
    """분야 = 상단 경로의 '복지 > 청년' 다음 메뉴(예: 청년 창업 지원 → 일자리). 못 읽으면 []."""
    index = len(REQUIRED_PATH)
    if not menu_path or len(menu_path) <= index:
        return []
    return schema.to_categories([menu_path[index]])


def closed_from_path(menu_path):
    return any("마감" in name for name in menu_path)


def append_text(base, extra):
    base, extra = (base or "").strip(), (extra or "").strip()
    if not extra or extra in base:
        return base
    return f"{base}\n{extra}" if base else extra


def to_common(page, fetched, fields):
    menu_path = fetched["menu_path"]
    details = {key: (fields.get("details") or {}).get(key) or "" for key in schema.DETAIL_KEYS}
    period = fields.get("apply_period_text")
    if period and period not in details["신청방법"]:
        details["신청방법"] = append_text(f"신청기간: {period}", details["신청방법"])
    details["유의사항"] = append_text(details["유의사항"], fields.get("employment_note"))

    return {
        "policy_id": page_id(page["url"]),
        "title": policy_title(menu_path) or fields.get("title") or (menu_path or page["menu_path"])[-1],
        "source": SOURCE_NAME,
        "source_url": page["url"],                 # 링크는 LLM 이 아니라 등록 목록 값
        # 분야: 구청이 정한 메뉴 분류를 그대로 쓴다. 메뉴로 못 정할 때만 LLM 이 고른 분야
        "category": menu_category(menu_path) or [fields.get("category") or ""],
        "keywords": page.get("keywords") or [w for w in (fields.get("keywords") or []) if isinstance(w, str)][:5],
        "region": normalize_regions(fields.get("region")),
        "age_min": fields.get("age_min"),
        "age_max": fields.get("age_max"),
        "marital": fields.get("marital"),
        "employment": fields.get("employment"),
        "education": fields.get("education"),
        "major": fields.get("major"),
        "special_target": fields.get("special_target"),
        "income": fields.get("income") or {},
        # 마감: 메뉴 경로에 '(마감)'이 있으면 코드로 확정, 없으면 LLM 정리값
        "apply_type": "마감" if closed_from_path(menu_path) else fields.get("apply_type"),
        "apply_start": fields.get("apply_start"),
        "apply_end": fields.get("apply_end"),
        "details": details,
        "raw_text": fetched["raw_text"],
        "missing_fields": [f for f in ("age_min", "age_max") if fields.get(f) is None],
        "summary": None,
        "collected_at": schema.today_kst(),
        # 아래는 에이전트 판단·화면 확인용 내부 정보 (최종 출력에는 포함되지 않음)
        "source_path": " > ".join(menu_path),
        "source_path_from": fetched["menu_path_from"],
        "apply_period_text": period,
    }


# 검색 (수집 에이전트가 부르는 함수)

def page_matches(page, keyword):
    if keyword in " ".join(page["menu_path"] or []):
        return True
    if keyword in (page.get("_prefetched") or {}).get("raw_text", ""):
        return True
    return any(keyword in word or word in keyword for word in page.get("keywords") or [])


def search(keyword, client=None):
    client = client or OpenAI()
    results = []
    pages, _ = load_pages()
    for page in pages:
        if not page_matches(page, keyword):
            continue
        try:
            fetched = fetch_page(page)
            fields = extract_fields(fetched["raw_text"], client)
            results.append(to_common(page, fetched, fields))
        except Exception as error:   # 한 페이지 실패가 전체를 멈추지 않도록
            print(f"[은평구청] 수집 실패: {page['url']} ({error})")
    return results


if __name__ == "__main__":
    if "--discover" in sys.argv:
        pages, ok = load_pages()
        print(f"자동 탐색 {'성공' if ok else '실패'} · 수집 대상 {len(pages)}곳")
        for page in pages:
            mark = "자동" if page.get("discovered") else "등록"
            print(f"  [{mark}] {page_id(page['url'])}  {' > '.join(page['menu_path'] or [])}")
        sys.exit(0)
    for keyword in ["자격증", "이력서 사진"]:
        print(f"\n===== 은평구청 + '{keyword}' =====")
        policies = search(keyword)
        print(f"결과: {len(policies)}건")
        for policy in policies:
            final = schema.finalize(policy)
            view = {k: v for k, v in final.items() if k != "raw_text"}
            print(json.dumps(view, ensure_ascii=False, indent=2))
            print(f"\n[메뉴 경로] {policy['source_path']} ({policy['source_path_from']})")
            print("[원문 앞부분]\n" + final["raw_text"][:600])
