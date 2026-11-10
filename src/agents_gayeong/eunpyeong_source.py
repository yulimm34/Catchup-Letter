"""은평구청 수집 도구 (수집 에이전트용, 담당: 이가영)

방식
  - 은평구청 '복지 > 청년' 메뉴 아래 정책 페이지 목록(EUNPYEONG_PAGES)에서 키워드가 맞는 페이지를 고르고
  - 그 페이지 본문과 상단 경로(빵부스러기 메뉴)를 실시간으로 가져와(requests + BeautifulSoup)
  - 경로로 분야·마감 여부를 코드로 확정하고
  - LLM 이 원문에서 나이·기간·신청방법 등을 공통 형식으로 정리한다. (원문에 없으면 null)

※ 발표 시 설명: "구청 사이트 전체 검색이 아니라, '복지 > 청년' 메뉴의 정책 페이지 목록에서 고르고
   본문과 메뉴 경로는 실시간으로 수집한다."

단독 확인 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.eunpyeong_source
"""

import json
import os
import re
from datetime import date
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
HEADERS = {"User-Agent": "Mozilla/5.0 (CatchupLetter student project)"}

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
        "keywords": ["자격증", "응시료", "시험", "어학", "토익", "한국사", "일자리", "취업"],
    },
]

# 메뉴 이름 → 공통 형식 category (메뉴 이름에 아래 단어가 들어 있으면 해당 분야)
CATEGORY_WORDS = {
    "일자리": "일자리",
    "취업": "일자리",
    "창업": "창업",
    "주거": "주거",
    "자립": "복지",
    "복지": "복지",
    "문화": "문화",
    "여가": "문화",
    "교육": "교육",
}

EXTRACT_PROMPT = """너는 구청 청년정책 페이지 원문을 정리하는 도구다.
원문에 적힌 내용만 사용해 아래 JSON 만 출력한다. 다른 문장이나 ``` 표시는 쓰지 않는다.

규칙
- 원문에 없거나 확실하지 않은 값은 반드시 null 로 둔다. 추측하거나 계산해서 채우지 않는다.
- 날짜는 원문에 연·월·일이 모두 있을 때만 YYYY-MM-DD 로 쓴다.
- apply_type: 상시 접수면 "상시", 기간이 정해져 있으면 "기간", 원문에 '마감'이 표시되어 있으면 "마감", 알 수 없으면 null.
- details 의 각 항목에는 원문 문장을 거의 그대로 옮긴다.

{"title": "정책명",
 "age_min": 숫자 또는 null, "age_max": 숫자 또는 null,
 "region": ["원문에 적힌 대상 지역"],
 "marital": "무관" | "미혼" | "기혼" | null,
 "employment": ["원문에 적힌 취업 상태 조건"],
 "income": {"text": "원문 소득 조건 또는 null", "type": "무관" | "연소득" | "중위소득" | null, "value": 숫자 또는 null},
 "apply_type": "기간" | "상시" | "마감" | null,
 "apply_start": "YYYY-MM-DD" 또는 null, "apply_end": "YYYY-MM-DD" 또는 null,
 "apply_period_text": "원문의 신청기간 문장 또는 null",
 "details": {"상세내용": "", "신청방법": "", "제출서류": "", "유의사항": "", "문의처": ""}}
"""

FIELDS_TO_CHECK = ["age_min", "age_max", "marital", "apply_type", "apply_start", "apply_end"]


# ---------------------------------------------------------------
# 페이지 가져오기: 본문 + 상단 경로
# ---------------------------------------------------------------

def page_id(url):
    key = parse_qs(urlparse(url).query).get("key", [""])[0]
    return f"eunpyeong_{key}" if key else "eunpyeong_" + re.sub(r"\W+", "_", url)[-40:]


def get_soup(url):
    response = requests.get(url, headers=HEADERS, timeout=20)
    response.raise_for_status()
    if not response.encoding or response.encoding.lower() == "iso-8859-1":
        response.encoding = response.apparent_encoding   # 한글 깨짐 방지
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup


def extract_body(soup):
    """'지원대상'과 '신청방법'을 모두 포함하는 가장 작은 영역 = 정책 본문."""
    best = None
    for element in soup.find_all(["div", "section", "article"]):
        text = element.get_text("\n", strip=True)
        if "지원대상" in text and "신청방법" in text:
            if best is None or len(text) < len(best):
                best = text
    if best is None:
        best = soup.get_text("\n", strip=True)
    lines = [line.strip() for line in best.splitlines() if line.strip()]
    return "\n".join(lines)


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
    soup = get_soup(page["url"])
    title = page["menu_path"][-1]
    live_path = extract_menu_path(soup, title)
    return {
        "raw_text": extract_body(soup),
        "menu_path": live_path or page["menu_path"],      # 실시간 경로 우선, 못 읽으면 등록값
        "menu_path_from": "실시간" if live_path else "등록 목록",
    }


# ---------------------------------------------------------------
# 경로로 확정하는 값 (코드)
# ---------------------------------------------------------------

def category_from_path(menu_path):
    for name in menu_path:
        for word, category in CATEGORY_WORDS.items():
            if word in name and name not in ("복지",):   # 최상위 '복지' 메뉴는 분야로 쓰지 않음
                return category
    return None


def closed_from_path(menu_path):
    return any("마감" in name for name in menu_path)


# ---------------------------------------------------------------
# 원문 → 공통 형식 (LLM 정리 + 코드 검사)
# ---------------------------------------------------------------

def parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    return json.loads(text)


def as_int_or_none(value):
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def extract_fields(raw_text, client):
    response = client.responses.create(
        model=MODEL, instructions=EXTRACT_PROMPT, input=raw_text
    )
    return parse_json(response.output_text)


def to_common(page, fetched, fields):
    menu_path = fetched["menu_path"]
    category = category_from_path(menu_path)

    # 마감 여부: 메뉴 경로에 '(마감)'이 있으면 코드로 확정, 없으면 LLM 판단 사용
    apply_type = "마감" if closed_from_path(menu_path) else fields.get("apply_type")

    common = {
        "policy_id": page_id(page["url"]),
        "title": fields.get("title") or page["menu_path"][-1],
        "source": "은평구청",
        "source_url": page["url"],                 # 링크는 LLM 이 아니라 등록 목록 값을 사용
        "source_path": " > ".join(menu_path),      # 예: 복지 > 청년 > 청년 일자리 지원 > ...
        "source_path_from": fetched["menu_path_from"],
        "category": [category] if category else [],
        "keywords": page["keywords"],
        "region": fields.get("region") or ["서울특별시 은평구"],
        "age_min": as_int_or_none(fields.get("age_min")),
        "age_max": as_int_or_none(fields.get("age_max")),
        "marital": fields.get("marital"),
        "employment": fields.get("employment") or [],
        "income": fields.get("income") or {"text": None, "type": None, "value": None},
        "apply_type": apply_type,
        "apply_start": fields.get("apply_start"),
        "apply_end": fields.get("apply_end"),
        "apply_period_text": fields.get("apply_period_text"),
        "details": fields.get("details") or {},
        "raw_text": fetched["raw_text"],
        "summary": None,
        "collected_at": date.today().isoformat(),
    }
    common["missing_fields"] = [f for f in FIELDS_TO_CHECK if common.get(f) is None]
    return common


# ---------------------------------------------------------------
# 검색 (수집 에이전트가 부르는 함수)
# ---------------------------------------------------------------

def page_matches(page, keyword):
    text = " ".join(page["menu_path"])
    if keyword in text:
        return True
    return any(keyword in word or word in keyword for word in page["keywords"])


def search(keyword, client=None):
    client = client or OpenAI()
    results = []
    for page in EUNPYEONG_PAGES:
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
    for keyword in ["자격증", "이력서 사진"]:
        print(f"\n===== 은평구청 + '{keyword}' =====")
        policies = search(keyword)
        print(f"결과: {len(policies)}건")
        for policy in policies:
            view = {k: v for k, v in policy.items() if k != "raw_text"}
            print(json.dumps(view, ensure_ascii=False, indent=2))
            print("\n[원문 앞부분]\n" + policy["raw_text"][:800])
            