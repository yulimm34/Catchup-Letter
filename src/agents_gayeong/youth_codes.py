"""온통청년 조건 코드 해석 (담당: 이가영)

온통청년 API 는 혼인·소득·학력·전공·취업상태·특화분야를 '코드 값'으로 준다.
이 파일은 코드 → 온통청년 화면의 이름(예: 0013003 → 미취업자)으로 바꾸는 표와,
그 표가 맞는지 실제 캐시로 확인하는 도구를 담는다.

※ 코드 표는 온통청년 조건 화면의 순서를 기준으로 만든 '추정값'이다.
   반드시 확인 도구로 예시 정책을 온통청년 사이트와 대조한 뒤 사용한다. (CODES_CONFIRMED)
   표에 없는 코드는 추측하지 않고 비워 둔다(null + missing_fields).

확인 도구 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.youth_codes
"""

import json
import re
from collections import Counter, defaultdict

CODES_CONFIRMED = False   # 온통청년 사이트와 대조해 맞다고 확인하면 True 로 바꾸세요.

NO_LIMIT = "무관"         # 합의 규칙: 제한 없음은 "무관"

# 컬럼 → 원본 항목 이름 후보 (대소문자 무시)
RAW_FIELDS = {
    "marital": ["mrgSttsCd"],
    "income_type": ["earnCndSeCd"],
    "income_min": ["earnMinAmt"],
    "income_max": ["earnMaxAmt"],
    "income_etc": ["earnEtcCn"],
    "education": ["schoolCd"],
    "major": ["plcyMajorCd", "plcyMajrCd", "majorCd"],
    "employment": ["jobCd"],
    "special_target": ["sbizCd", "sBizCd"],
    "age_limit": ["sprtTrgtAgeLmtYn"],
}

# 코드 → 이름 (온통청년 화면 표기, '제한없음'은 '무관'으로)
CODES = {
    "marital": {"0055001": "기혼", "0055002": "미혼", "0055003": NO_LIMIT},
    "income_type": {"0043001": NO_LIMIT, "0043002": "연소득", "0043003": "기타"},
    "education": {
        "0049001": "고졸 미만", "0049002": "고교 재학", "0049003": "고졸 예정", "0049004": "고교 졸업",
        "0049005": "대학 재학", "0049006": "대졸 예정", "0049007": "대학 졸업", "0049008": "석·박사",
        "0049009": "기타", "0049010": NO_LIMIT,
    },
    "major": {
        "0011001": "인문계열", "0011002": "사회계열", "0011003": "상경계열", "0011004": "이학계열",
        "0011005": "공학계열", "0011006": "예체능계열", "0011007": "농산업계열", "0011008": "기타",
        "0011009": NO_LIMIT,
    },
    "employment": {
        "0013001": "재직자", "0013002": "자영업자", "0013003": "미취업자", "0013004": "프리랜서",
        "0013005": "일용근로자", "0013006": "(예비)창업자", "0013007": "단기근로자", "0013008": "영농종사자",
        "0013009": "기타", "0013010": NO_LIMIT,
    },
    "special_target": {
        "0014001": "중소기업", "0014002": "여성", "0014003": "기초생활수급자", "0014004": "한부모가정",
        "0014005": "장애인", "0014006": "농업인", "0014007": "군인", "0014008": "지역인재",
        "0014009": "기타", "0014010": NO_LIMIT,
    },
}


def raw_get(raw, field):
    """원본 데이터에서 항목 값을 찾는다 (이름 대소문자 무시)."""
    lowered = {str(k).lower(): v for k, v in (raw or {}).items()}
    for name in RAW_FIELDS[field]:
        value = lowered.get(name.lower())
        if value not in (None, ""):
            return value
    return None


def split_codes(value):
    return [part.strip() for part in str(value or "").split(",") if part.strip()]


def decode_list(raw, field):
    """여러 값 항목(학력·전공·취업상태·특화분야) → 이름 리스트. 제한없음이 있으면 ['무관'].
    표에 없는 코드는 버리고, 하나도 해석되지 않으면 None."""
    labels = [CODES[field].get(code) for code in split_codes(raw_get(raw, field))]
    labels = [label for label in labels if label]
    if not labels:
        return None
    if NO_LIMIT in labels:
        return [NO_LIMIT]
    return list(dict.fromkeys(labels))


def decode_one(raw, field):
    codes = split_codes(raw_get(raw, field))
    return CODES[field].get(codes[0]) if codes else None


def to_int(value):
    try:
        number = int(float(str(value).replace(",", "")))
        return number if number > 0 else None
    except (TypeError, ValueError):
        return None


def decode_income(raw):
    """소득 조건 → {"text", "type", "value"} (value 는 연소득 상한, 만원)."""
    kind = decode_one(raw, "income_type")
    low, high = to_int(raw_get(raw, "income_min")), to_int(raw_get(raw, "income_max"))
    etc = str(raw_get(raw, "income_etc") or "").strip()
    if kind == "연소득":
        parts = [f"{low}만원 이상" if low else "", f"{high}만원 이하" if high else ""]
        base = "연소득 " + " ~ ".join(p for p in parts if p) if (low or high) else ""
        # 원문 설명(예: 일반 가구 1.3억 / 맞벌이 2억)이 있으면 숫자만 남기지 않고 원문을 그대로 보여 준다.
        # value(상한)는 검색·매칭이 쓰므로 그대로 둔다.
        text = etc or base
        return {"text": text, "type": "연소득", "value": high}
    if kind == NO_LIMIT:
        return {"text": "제한없음", "type": NO_LIMIT, "value": None}
    if kind == "기타":
        return {"text": etc, "type": "기타", "value": None}
    return {"text": etc, "type": None, "value": None}


def age_unlimited(raw):
    """연령 제한 여부(sprtTrgtAgeLmtYn) 가 'Y' 이면 나이 제한 없음.
    온통청년 화면으로 확인: Y → '제한없음' (나이 숫자가 있어도 무시), N → '만 19세~만 39세' 처럼 숫자 사용."""
    return str(raw_get(raw, "age_limit") or "").upper() == "Y"


# ---------------------------------------------------------------
# 확인 도구
# ---------------------------------------------------------------

def inspect(cache_path="data/youth_cache_gayeong.json"):
    with open(cache_path, encoding="utf-8") as file:
        policies = json.load(file)
    print(f"캐시 정책 {len(policies)}건 · 코드 표 확인 상태: {'확인됨' if CODES_CONFIRMED else '추정 (확인 필요)'}")
    detail = "https://www.youthcenter.go.kr/youthPolicy/ythPlcyTotalSearch/ythPlcyDetail/{}"

    for field in ["marital", "income_type", "education", "major", "employment", "special_target"]:
        counts, examples, key_seen = Counter(), defaultdict(list), None
        for policy in policies:
            raw = policy.get("raw_data") or {}
            value = raw_get(raw, field)
            if value is None:
                continue
            key_seen = key_seen or next(k for k in raw if k.lower() in [n.lower() for n in RAW_FIELDS[field]])
            for code in split_codes(value):
                counts[code] += 1
                if len(examples[code]) < 2:
                    examples[code].append(f"{policy['policy_id']} {policy.get('policy_name', '')[:20]}")
        print(f"\n■ {field} (원본 항목: {key_seen or '찾지 못함'})")
        for code, count in sorted(counts.items()):
            label = CODES.get(field, {}).get(code, "?? 표에 없음")
            print(f"   {code} → {label:<10} {count:>5}건 · 예: {' / '.join(examples[code])}")

    covered = {name.lower() for names in RAW_FIELDS.values() for name in names}
    others = sorted({k for p in policies for k in (p.get("raw_data") or {}) if k.lower().endswith("cd") and k.lower() not in covered})
    print("\n■ 그 밖의 코드 항목 (참고):", ", ".join(others) or "없음")
    print("\n예시 정책을 아래 주소로 열어 화면의 조건과 이름이 같은지 확인하세요:")
    print("  " + detail.format("정책번호"))


if __name__ == "__main__":
    inspect()


# ---------------------------------------------------------------
# 신청 유형 판단 (온통청년)
#   1. 신청기간 날짜 있음                          → 기간 (마감 여부는 schema 가 날짜로)
#   2. 신청기간 구분 0057002(상시)                  → 상시
#   3. 문장에 '소진으로'·'종료되었'·'마감되었'        → 마감 (이미 끝남)
#   4. 문장에 '모집 예정'·'오픈 예정'·'공고 예정'    → 예정
#   5. 문장에 '상시'·'연중'·'소진 시(까지)'          → 상시 (예산이 남아 있는 동안 접수)
#   6. 신청 정보 없이 운영기간만: 진행 중 → 운영중 / 시작 전 → 예정 / 끝남 → 마감
#   7. 아무 정보 없음                               → None (화면: 확인 필요)
#   코드 뜻: 0057001 특정기간, 0057002 상시, 0057003 신청기간 미정 (온통청년 화면으로 확인)
# ---------------------------------------------------------------

APPLY_ALWAYS_CODE = "0057002"
CLOSED_WORDS = ["소진으로", "종료되었", "마감되었"]
SOON_WORDS = ["모집 예정", "모집예정", "오픈 예정", "오픈예정", "공고 예정", "공고예정"]
OPEN_WORDS = ["상시", "연중", "소진 시", "소진시"]
APPLY_TEXT_FIELDS = ["aplyYmd", "bizPrdEtcCn", "plcyAplyMthdCn"]
_DATE = re.compile(r"(\d{4})[-.\s]*(\d{1,2})[-.\s]*(\d{1,2})")


def _dates_in(text):
    found = []
    for y, m, d in _DATE.findall(str(text or "")):
        try:
            found.append(f"{int(y):04d}-{int(m):02d}-{int(d):02d}")
        except ValueError:
            pass
    return found


def business_period(raw):
    """운영기간 (시작, 종료). 날짜 칸이 비어 있으면 운영기간 문장에서 찾는다."""
    start = _dates_in(raw_value(raw, "bizPrdBgngYmd"))
    end = _dates_in(raw_value(raw, "bizPrdEndYmd"))
    if start or end:
        return (start[0] if start else None), (end[0] if end else None)
    found = _dates_in(raw_value(raw, "bizPrdEtcCn"))
    if len(found) >= 2:
        return found[0], found[1]
    return None, None


def raw_value(raw, name):
    lowered = {str(k).lower(): v for k, v in (raw or {}).items()}
    value = lowered.get(name.lower())
    return str(value).strip() if value not in (None, "") else ""


def decide_apply_type(raw, apply_start, apply_end, today):
    if apply_start or apply_end:
        return "기간"
    if raw_value(raw, "aplyPrdSeCd") == APPLY_ALWAYS_CODE:
        return "상시"
    text = " ".join(raw_value(raw, name) for name in APPLY_TEXT_FIELDS)
    if any(word in text for word in CLOSED_WORDS):
        return "마감"
    if any(word in text for word in SOON_WORDS):
        return "예정"
    if any(word in text for word in OPEN_WORDS):
        return "상시"
    start, end = business_period(raw)
    if end and end < today:
        return "마감"
    if start and start > today:
        return "예정"
    if start or end:
        return "운영중"          # 사업은 진행 중, 접수 여부는 원문 확인 (상시 근거가 없으므로 상시로 보지 않음)
    return None
