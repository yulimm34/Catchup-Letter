"""은평구청 수집 도구 (수집 에이전트용, 담당: 이가영)

방식
  - 은평구청 '복지 > 청년' 메뉴 아래 정책 페이지 목록(EUNPYEONG_PAGES)에서 키워드가 맞는 페이지를 고르고
  - 그 페이지 본문과 상단 경로(메뉴 경로)를 실시간으로 가져와(requests + BeautifulSoup)
  - 경로로 분야·마감 여부를 코드로 확정하고
  - LLM 이 원문에서 나이·취업 상태·신청방법 등을 정리한다. (원문에 없으면 null)
  - 최종 컬럼 정리는 schema.finalize 가 한다.

※ 발표 시 설명: "구청 사이트 전체 검색이 아니라, '복지 > 청년' 메뉴의 정책 페이지 목록에서 고르고
   본문과 메뉴 경로는 실시간으로 수집한다. 다른 구청도 같은 형식으로 페이지를 등록하면 확장된다."

단독 확인 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.eunpyeong_source
"""

import json
import os
import re
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import OpenAI

from src.agents_gayeong import region_names, schema

load_dotenv()

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
HEADERS = {"User-Agent": "Mozilla/5.0 (CatchupLetter student project)"}

SOURCE_NAME = "은평구청"
EXTRACT_VERSION = "2"   # 원문 정리 규칙(EXTRACT_PROMPT)을 바꾸면 올림 → 다음 갱신 때 모든 페이지를 다시 정리
DEFAULT_REGION = "서울특별시 은평구"     # 구청 사업이므로 원문에 지역이 없을 때 쓰는 기본값
HINT_SIDO = "서울특별시"                 # '은평구' 같은 약칭을 정식 명칭으로 바꿀 때 참고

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

{"title": "정책명",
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


# ---------------------------------------------------------------
# 페이지 가져오기: 본문 + 상단 경로
# ---------------------------------------------------------------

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
    # 최종수정일이 본문 영역 밖에 있으면 페이지 전체에서 찾아 붙인다
    if "최종수정일" not in best:
        whole = soup.get_text("\n", strip=True).splitlines()
        for i, line in enumerate(whole):
            if line.strip().startswith("최종수정일"):
                best += "\n최종수정일\n" + (whole[i + 1].strip() if i + 1 < len(whole) else "")
                break
    return clean_lines(best)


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
    live_path = extract_menu_path(soup, page["menu_path"][-1])
    return {
        "raw_text": extract_body(soup),
        "menu_path": live_path or page["menu_path"],      # 실시간 경로 우선, 못 읽으면 등록값
        "menu_path_from": "실시간" if live_path else "등록 목록",
    }


# ---------------------------------------------------------------
# 원문 → 공통 형식 (LLM 정리 + 코드 확정)
# ---------------------------------------------------------------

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
        "title": fields.get("title") or page["menu_path"][-1],
        "source": SOURCE_NAME,
        "source_url": page["url"],                 # 링크는 LLM 이 아니라 등록 목록 값
        "category": menu_path[2:],                 # 메뉴 이름 → schema 가 5개 분야로 변환
        "keywords": page["keywords"],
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


# ---------------------------------------------------------------
# 검색 (수집 에이전트가 부르는 함수)
# ---------------------------------------------------------------

def page_matches(page, keyword):
    if keyword in " ".join(page["menu_path"]):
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
            final = schema.finalize(policy)
            view = {k: v for k, v in final.items() if k != "raw_text"}
            print(json.dumps(view, ensure_ascii=False, indent=2))
            print(f"\n[메뉴 경로] {policy['source_path']} ({policy['source_path_from']})")
            print("[원문 앞부분]\n" + final["raw_text"][:600])
