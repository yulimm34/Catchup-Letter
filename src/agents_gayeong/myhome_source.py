"""마이홈포털 공공주택 모집공고 수집 도구 — 고양시 공공임대 (수집 에이전트용, 담당: 이가영)

공공데이터포털 「국토교통부_마이홈포털 공공주택 모집공고 조회 서비스」 (JSON)
  - 경기도(brtcCode=41) 공고를 받아, 고양시 단지 공고와 고양시가 포함된 권역 공고만 고른다.
      · 단지 시군구(signguNm)가 '고양시 …'           → 지역 '경기도 고양시'
      · 시군구가 비어 있고 공고명이 '[경기북부] …'     → 경기북부 시·군 (고양시 포함)
      · 시군구가 비어 있고 권역 표시가 없음            → '경기도' (도 전체 대상)
      · 그 밖의 시(수원시 등), '[경기남부]' 공고       → 제외
  - 같은 공고(pblancId)가 단지별로 여러 줄 오므로 공고 1건 = 정책 1건으로 묶는다.
  - 항목이 정형 데이터라 LLM 을 쓰지 않고 코드로 23개 칸을 채운다. (비용 없음, 매일 같은 결과)

설정 (.env)
  MYHOME_API_KEY = 공공데이터포털 인증키 (Encoding 키여도 됨)
  MYHOME_SGG     = 고양시   (받을 시군구. 비우면 경기도 전체 공고)

단독 확인 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.myhome_source
"""

import os
import re
from urllib.parse import unquote

import requests
from dotenv import load_dotenv

from src.agents_gayeong import schema

load_dotenv()

SOURCE_NAME = "마이홈포털"
ID_PREFIX = "MH-"
LIST_URL = "https://apis.data.go.kr/1613000/HWSPR02/rsdtRcritNtcList"
SIDO, SIDO_CODE = "경기도", "41"
PAGE_SIZE, MAX_PAGES = 100, 10
NORTH = ["고양시", "파주시", "의정부시", "양주시", "동두천시", "포천시", "연천군", "가평군", "남양주시", "구리시"]


def target_sgg():
    return os.getenv("MYHOME_SGG", "고양시").strip()


def api_key():
    return unquote(os.getenv("MYHOME_API_KEY", "").strip())


def enabled():
    """키가 있어야 함. 파일 모드(테스트)에서는 실제 API 를 부르지 않는다."""
    if os.getenv("STORE_BACKEND", "supabase").strip().lower() == "file" and \
            os.getenv("MYHOME_IN_FILE_MODE", "false").lower() != "true":
        return False
    return bool(api_key())


def get(params):
    response = requests.get(LIST_URL, params={"serviceKey": api_key(), **params}, timeout=30)
    try:
        return response.json()
    except ValueError:
        raise RuntimeError(f"응답 형식 오류 ({response.status_code}): {response.text[:200]}")


def parse(body):
    """JSON 응답 → (줄 목록, 전체 건수). NODATA 는 0건으로 본다."""
    root = body.get("response") or {}
    header = root.get("header") or {}
    code = str(header.get("resultCode", ""))
    if code == "03":                                           # NODATA_ERROR
        return [], 0
    if code not in ("00", "0"):
        error = (body.get("OpenAPI_ServiceResponse") or {}).get("cmmMsgHeader") or header
        raise RuntimeError(f"API 오류: {error}")
    items = ((root.get("body") or {}).get("item")) or []
    items = items if isinstance(items, list) else [items]
    total = (root.get("body") or {}).get("totalCount") or len(items)
    return items, int(total)


def fetch_rows(fetch=None):
    """경기도 공고 전체 줄. 반환: (줄 목록, 끝까지 받았는지, 사유)"""
    fetch = fetch or get
    rows = []
    for page in range(1, MAX_PAGES + 1):
        try:
            items, total = parse(fetch({"pageNo": page, "numOfRows": PAGE_SIZE, "brtcCode": SIDO_CODE}))
        except Exception as error:
            return rows, False, f"{page}페이지 실패 ({error})"
        rows += items
        if page * PAGE_SIZE >= total or not items:
            return rows, True, f"경기도 공고 {len(rows)}줄"
    return rows, True, f"경기도 공고 {len(rows)}줄 (페이지 상한)"


def row_regions(row):
    """한 줄(단지)의 대상 지역 목록"""
    sgg = (row.get("signguNm") or "").split()
    if sgg:
        return [f"{SIDO} {sgg[0]}"]
    name = row.get("pblancNm") or ""
    for city in NORTH + ["수원시", "성남시", "용인시", "화성시", "안산시", "평택시", "김포시", "시흥시", "부천시", "안양시"]:
        if city in name:                                    # 예: '고양시지역 …' 공고
            return [f"{SIDO} {city}"]
    if "경기북부" in name:
        return [f"{SIDO} {city}" for city in NORTH]
    if "경기남부" in name:
        return ["경기남부"]                                    # 고양시 대상 아님 (아래에서 제외)
    return [SIDO]


def group_notices(rows):
    """공고번호로 묶기 → {pblancId: {"rows": [...], "region": [...]}}"""
    notices = {}
    for row in rows:
        notice = notices.setdefault(str(row.get("pblancId")), {"rows": [], "region": []})
        notice["rows"].append(row)
        for region in row_regions(row):
            if region not in notice["region"]:
                notice["region"].append(region)
    return notices


def wanted(region, sgg=None):
    sgg = target_sgg() if sgg is None else sgg
    if not sgg:
        return "경기남부" not in region or len(region) > 1
    return SIDO in region or f"{SIDO} {sgg}" in region


def _date(value):
    digits = re.sub(r"\D", "", str(value or ""))
    return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}" if len(digits) >= 8 else None


def _won(value):
    try:
        number = int(float(str(value).replace(",", "")))
        return f"{number:,}원" if number else ""
    except (TypeError, ValueError):
        return ""


def to_common(pblanc_id, notice):
    """공고 1건 → 공통 형식 (LLM 없이 코드로)"""
    rows, first = notice["rows"], notice["rows"][0]
    supply = first.get("suplyTyNm") or ""
    lines = [f"공고명: {first.get('pblancNm')}", f"공급유형: {supply} ({first.get('houseTyNm') or ''})",
             f"공급기관: {first.get('suplyInsttNm') or ''}", f"공고상태: {first.get('sttusNm') or ''}",
             f"모집공고일: {_date(first.get('rcritPblancDe')) or ''}",
             f"접수기간: {_date(first.get('beginDe')) or ''} ~ {_date(first.get('endDe')) or ''}",
             f"당첨자 발표일: {_date(first.get('przwnerPresnatnDe')) or ''}"]
    for row in rows:
        money = " · ".join(x for x in (f"임대보증금 {_won(row.get('rentGtn'))}" if _won(row.get("rentGtn")) else "",
                                       f"월임대료 {_won(row.get('mtRntchrg'))}" if _won(row.get("mtRntchrg")) else "") if x)
        place = row.get("hsmpNm") or row.get("fullAdres") or ""
        if place or money:
            lines.append(f"단지: {place}" + (f" ({row.get('fullAdres').strip()})" if row.get("fullAdres") and row.get("hsmpNm") else "")
                         + (f" · {money}" if money else ""))
    raw_text = "\n".join(line for line in lines if not line.endswith(": ") and not line.endswith(":  ~ "))
    details = {key: "" for key in schema.DETAIL_KEYS}
    details["상세내용"] = "\n".join(line for line in lines if line.startswith(("공급유형", "단지")))
    details["신청방법"] = (f"접수기간: {_date(first.get('beginDe')) or '공고 확인'} ~ {_date(first.get('endDe')) or '공고 확인'}\n"
                          f"마이홈포털 또는 {first.get('suplyInsttNm') or '공급기관'} 누리집에서 신청")
    details["유의사항"] = "입주 자격(소득·자산·무주택 등)은 모집공고문에서 확인"
    details["문의처"] = first.get("refrnc") or ""
    name = first.get("pblancNm") or ""
    return {
        "policy_id": ID_PREFIX + pblanc_id,
        "title": name,
        "source": SOURCE_NAME,
        "source_url": first.get("pcUrl") or first.get("url") or "https://www.myhome.go.kr",
        "category": ["주거"],
        "keywords": [w for w in dict.fromkeys([supply, "공공임대", "임대주택", *(["신혼부부"] if "신혼" in name else []),
                                               *(["청년"] if "청년" in name else [])]) if w][:5],
        "region": notice["region"],
        "age_min": None, "age_max": None,                     # 공고 목록에는 나이 조건이 없음 → 공고 확인 필요
        "marital": None, "employment": None, "education": None, "major": None, "special_target": None,
        "income": {"text": "모집공고문 확인", "type": "기타", "value": None},
        "apply_type": "기간" if (first.get("beginDe") or first.get("endDe")) else None,
        "apply_start": _date(first.get("beginDe")),
        "apply_end": _date(first.get("endDe")),
        "details": details,
        "raw_text": raw_text,
        "missing_fields": ["age_min", "age_max"],
        "summary": None,
        "collected_at": schema.today_kst(),
    }


def fetch_policies(fetch=None):
    """반환: (정책 목록, 끝까지 받았는지, 사유)"""
    rows, complete, reason = fetch_rows(fetch)
    notices = {pid: n for pid, n in group_notices(rows).items() if wanted(n["region"])}
    policies = [to_common(pid, n) for pid, n in notices.items()]
    return policies, complete, f"{reason} → {target_sgg() or '경기도'} 대상 공고 {len(policies)}건"


if __name__ == "__main__":
    if not api_key():
        raise SystemExit(".env 에 MYHOME_API_KEY 를 넣어 주세요.")
    policies, complete, reason = fetch_policies()
    print(f"끝까지 받음: {complete} · {reason}")
    for p in policies:
        print(f"  - {p['policy_id']} | {p['region'][:3]} | {p['title']} | 접수 {p['apply_start']} ~ {p['apply_end']}")
