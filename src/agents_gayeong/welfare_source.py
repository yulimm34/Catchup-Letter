"""지자체 복지서비스 수집 도구 — 경기도·고양시 주거 정책 (수집 에이전트용, 담당: 이가영)

공공데이터포털 「한국사회보장정보원_지자체복지서비스」 API (복지로 데이터)
  - 목록 조회로 경기도 서비스를 받고, 그중 '주거' 관련 서비스만 고른다. (경기도 도 단위 + 모든 시·군)
  - 상세 조회 상한(MAX_DETAILS)에 걸리지 않도록 경기도 도 단위·고양시(2번 페르소나 거주지) 서비스를 먼저 처리한다.
  - 상세 조회 결과의 모든 항목 글자를 원문(raw_text)으로 모아,
    은평구청과 같은 LLM 정리(eunpyeong_source.extract_fields)로 23개 칸을 채운다.
  - 2번 페르소나(경기 고양시·기혼·재직·주거)에게 보여 줄 경기도·고양시 주거 정책을 보강하는 것이 목적.

설정 (.env)
  WELFARE_API_KEY = 공공데이터포털 인증키 (Encoding 키여도 됨, 코드에서 되돌림)
  WELFARE_AREAS   = 경기도          (기본값. 경기도 도 단위 + 모든 시·군 주거 서비스)
                    경기도:고양시   (고양시 + 경기도 도 단위만. 여러 곳은 쉼표, 비우면 수집 안 함)

단독 확인 (프로젝트 최상위 폴더에서, LLM 호출 없음):
  python -X utf8 -m src.agents_gayeong.welfare_source
"""

import os
import re
import time
import xml.etree.ElementTree as ET
from urllib.parse import unquote

import requests
from dotenv import load_dotenv

from src.agents_gayeong import region_names, schema

load_dotenv()

SOURCE_NAME = "지자체복지서비스"
ID_PREFIX = "WF-"
BASE = "https://apis.data.go.kr/B554287/LocalGovernmentWelfareInformations"
LIST_URL, DETAIL_URL = BASE + "/LcgvWelfarelist", BASE + "/LcgvWelfaredetailed"
PAGE_SIZE = 100
MAX_PAGES = 30
REQUEST_DELAY = 0.3
MAX_DETAILS = int(os.getenv("WELFARE_MAX_DETAILS", "300"))     # 하루에 상세 조회할 최대 건수 (호출 수·LLM 비용 상한)
PRIORITY_SGG = os.getenv("WELFARE_PRIORITY_SGG", "고양시")       # 먼저 처리할 시·군 (2번 페르소나 거주지)

# 주거 정책 판단: 관심 주제에 '주거'가 있거나, 서비스 이름에 주거 관련 단어가 있으면 포함
HOUSING_WORDS = ("주거", "주택", "월세", "전세", "임대", "보증금", "이사", "집수리", "매입임대",
                 "하우징", "중개보수", "둥지")


def areas():
    """WELFARE_AREAS → [(시도, 시군구 또는 '')]"""
    raw = os.getenv("WELFARE_AREAS", "경기도")
    pairs = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            sido, _, sgg = part.partition(":")
            pairs.append((sido.strip(), sgg.strip()))
    return pairs


def enabled():
    """수집할지: 지역 설정과 키가 있어야 함. 파일 모드(테스트)에서는 실제 API 를 부르지 않는다."""
    if os.getenv("STORE_BACKEND", "supabase").strip().lower() == "file" and \
            os.getenv("WELFARE_IN_FILE_MODE", "false").lower() != "true":
        return False
    return bool(areas() and api_key())


def api_key():
    return unquote(os.getenv("WELFARE_API_KEY", "").strip())    # Encoding 키여도 원래 값으로


def _text(element):
    return " ".join((element.text or "").split()) if element is not None else ""


def parse_items(xml_text):
    """XML 응답 → (항목 사전 목록, 전체 건수). 항목은 하위 태그 이름 → 글자."""
    root = ET.fromstring(xml_text)
    error = root.findtext(".//errMsg") or root.findtext(".//returnAuthMsg")
    code = root.findtext(".//resultCode")
    if error or (code and code not in ("0", "00", "SUCCESS")):
        raise RuntimeError(f"API 오류: {error or root.findtext('.//resultMessage') or code}")
    items = []
    for item in root.iter():
        children = list(item)
        if item.tag in ("servList", "item") and children:
            items.append({child.tag: _text(child) for child in children if len(child) == 0})
    total = root.findtext(".//totalCount")
    return items, int(total) if total and total.isdigit() else len(items)


def get(url, params, session=None):
    response = (session or requests).get(url, params={"serviceKey": api_key(), **params}, timeout=30)
    if response.status_code != 200 and "<" not in response.text[:10]:
        response.raise_for_status()
    return response.text


def is_housing(item):
    """서비스 이름에 주거 단어가 있을 때만 주거 정책으로 본다.
    (관심 주제·요약에만 '주거'가 들어간 다른 분야 서비스는 제외)"""
    return any(word in item.get("servNm", "") for word in HOUSING_WORDS)


CLOSED_RE = re.compile(r"\s*[-–(\[]\s*(신청\s*)?마감\s*[)\]]?\s*$")


def clean_title(name):
    """'청년 주거금융지원(고양 청년둥지론) - 신청 마감' → ('청년 주거금융지원(고양 청년둥지론)', True)"""
    name = (name or "").strip()
    closed = bool(CLOSED_RE.search(name))
    return CLOSED_RE.sub("", name).strip(), closed


def in_area(item, sido, sgg):
    """시군구를 정하지 않았으면 그 시도의 모든 서비스, 정했으면 그 시군구 + 시도 단위 서비스"""
    if item.get("ctpvNm") and item["ctpvNm"] != sido:
        return False
    item_sgg = item.get("sggNm", "")
    return (not sgg) or (not item_sgg) or (sgg in item_sgg)


def priority(item):
    """처리 순서: 시도 단위(0) → 우선 시·군(1) → 나머지 시·군(2)"""
    item_sgg = item.get("sggNm", "")
    if not item_sgg:
        return 0
    return 1 if PRIORITY_SGG and PRIORITY_SGG in item_sgg else 2


def fetch_list(fetch=None, delay=REQUEST_DELAY):
    """설정한 지역의 주거 서비스 목록. 반환: (목록, 끝까지 받았는지, 사유)"""
    fetch = fetch or get
    found, reason = {}, ""
    for sido, sgg in areas():
        for page in range(1, MAX_PAGES + 1):
            try:
                items, total = parse_items(fetch(LIST_URL, {"pageNo": page, "numOfRows": PAGE_SIZE, "ctpvNm": sido}))
            except Exception as error:
                return list(found.values()), False, f"{sido} {page}페이지 실패 ({error})"
            for item in items:
                if item.get("servId") and is_housing(item) and in_area(item, sido, sgg):
                    found[item["servId"]] = item
            if page * PAGE_SIZE >= total or not items:
                break
            if delay:
                time.sleep(delay)
        reason += f"{sido}{(' ' + sgg) if sgg else ' 전체'} 주거 {len(found)}건 "
    return sorted(found.values(), key=priority), True, reason.strip()


def fetch_detail(serv_id, fetch=None):
    """상세 조회 → {"fields": 항목 사전, "raw_text": 모든 항목 글자}"""
    return parse_detail((fetch or get)(DETAIL_URL, {"servId": serv_id}))

# 매번 바뀌는 값(조회수·수정일·응답 코드)은 원문에 넣지 않는다 → 내용이 같으면 매일 재사용됨
VOLATILE_TAGS = {"resultCode", "resultMessage", "inqNum", "lastModYmd", "totalCount", "pageNo", "numOfRows"}

def parse_detail(xml_text):
    root = ET.fromstring(xml_text)
    error = root.findtext(".//errMsg") or root.findtext(".//returnAuthMsg")
    if error:
        raise RuntimeError(f"API 오류: {error}")
    fields, lines = {}, []
    for element in root.iter():
        if len(element) == 0 and _text(element) and element.tag not in VOLATILE_TAGS:
            fields.setdefault(element.tag, _text(element))
            lines.append(_text(element))
    return {"fields": fields, "raw_text": "\n".join(dict.fromkeys(lines))}


LABELS = {"servNm": "서비스명", "servDgst": "서비스 요약", "sprtTrgtCn": "지원대상", "slctCritCn": "선정기준",
          "alwServCn": "지원내용", "aplyMtdCn": "신청방법", "sprtCycNm": "지원주기", "srvPvsnNm": "제공유형",
          "bizChrDeptNm": "담당부서", "enfcBgngYmd": "시행시작일", "enfcEndYmd": "시행종료일",
          "lifeNmArray": "생애주기", "trgterIndvdlNmArray": "가구유형", "intrsThemaNmArray": "관심주제"}


def detail_text(item, detail):
    """LLM 에 넣을 원문: 목록 항목 + 상세 항목을 '항목명: 내용' 줄로"""
    merged = {**item, **(detail.get("fields") or {})}
    lines = [f"{LABELS[key]}: {merged[key]}" for key in LABELS if merged.get(key)]
    extra = [line for line in (detail.get("raw_text") or "").splitlines() if line not in " ".join(lines)]
    return "\n".join(lines + extra)


def _date(value):
    digits = re.sub(r"\D", "", value or "")
    return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}" if len(digits) >= 8 else None


def region_of(item):
    sido, sgg = item.get("ctpvNm", ""), item.get("sggNm", "")
    name = f"{sido} {sgg}".strip()
    if region_names.available():
        name = region_names.normalize_name(name, hint_sido=sido) or name
    return [name] if name else []


def to_common(item, raw_text, fields):
    """목록 항목 + LLM 정리 결과 → 공통 형식 (최종 칸 정리는 schema.finalize)"""
    details = {key: (fields.get("details") or {}).get(key) or "" for key in schema.DETAIL_KEYS}
    if not details["문의처"] and item.get("bizChrDeptNm"):
        details["문의처"] = item["bizChrDeptNm"]
    start = fields.get("apply_start") or _date(item.get("enfcBgngYmd"))
    end = fields.get("apply_end") or _date(item.get("enfcEndYmd"))
    title, closed = clean_title(item.get("servNm") or fields.get("title"))
    return {
        "policy_id": ID_PREFIX + item["servId"],
        "title": title,
        "source": SOURCE_NAME,
        "source_url": item.get("servDtlLink") or f"https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId={item['servId']}",
        "category": ["주거"],                                   # 주거로 골라 온 서비스
        "keywords": [w for w in (fields.get("keywords") or []) if isinstance(w, str)][:5],
        "region": region_of(item) or ["경기도"],
        "age_min": fields.get("age_min"),
        "age_max": fields.get("age_max"),
        "marital": fields.get("marital"),
        "employment": fields.get("employment"),
        "education": fields.get("education"),
        "major": fields.get("major"),
        "special_target": fields.get("special_target"),
        "income": fields.get("income") or {},
        # 서비스 이름에 '신청 마감'이 붙어 있으면 코드로 마감 확정 (은평구청 '(마감)' 메뉴와 같은 방식)
        "apply_type": "마감" if closed else (fields.get("apply_type") or ("기간" if (start or end) else None)),
        "apply_start": start,
        "apply_end": end,
        "details": details,
        "raw_text": raw_text,
        "missing_fields": [f for f in ("age_min", "age_max") if fields.get(f) is None],
        "summary": None,
        "collected_at": schema.today_kst(),
    }


if __name__ == "__main__":
    if not os.getenv("WELFARE_API_KEY"):
        raise SystemExit(".env 에 WELFARE_API_KEY 를 넣어 주세요.")
    items, complete, reason = fetch_list()
    print(f"목록: {len(items)}건 · 끝까지 받음: {complete} · {reason}")
    for item in items[:15]:
        print(f"  - {ID_PREFIX}{item.get('servId')} | {item.get('sggNm') or item.get('ctpvNm')} | {item.get('servNm')}")
