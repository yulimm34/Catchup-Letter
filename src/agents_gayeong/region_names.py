"""지역 이름 표준화 도구 (담당: 이가영)

data 폴더의 국토교통부 전국 법정동 코드 파일을 읽어
  - 시군구 코드(5자리) → 정식 지역명 ("서울특별시 은평구")
  - 약칭·부분 표기 ("은평구", "서울 은평구") → 정식 지역명
으로 바꾼다. 특정 지역에 고정하지 않고 전국에 같은 규칙을 적용한다.

표기 규칙 (설계·정의서 5.1)
  - 시·도 정식 명칭 + 시·군·구를 띄어쓰기로 이은 한 문자열
  - 시·도 전체 정책은 시·도만, 전국 정책은 "전국"
"""

import csv
import glob
import io
import os
from functools import lru_cache

DATA_DIR = "data"
NATIONWIDE = "전국"

# 통합으로 사라진 시·도 코드 앞 2자리 → 통합된 시·도 코드 앞 2자리
# (2026-06-30 법정동 파일 기준: 광주광역시·전라남도 → 전남광주통합특별시)
MERGED_SIDO_PREFIX = {"29": "12", "46": "12"}


# ---------------------------------------------------------------
# 코드표 읽기
# ---------------------------------------------------------------

def _read_text(path):
    with open(path, "rb") as file:
        raw = file.read()
    for encoding in ("utf-8-sig", "cp949", "euc-kr"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise RuntimeError(f"지역 코드 파일 인코딩을 읽을 수 없습니다: {path}")


def _rows(path):
    text = _read_text(path)
    sample = text[:2000]
    delimiter = "\t" if sample.count("\t") > sample.count(",") else ","
    return list(csv.reader(io.StringIO(text), delimiter=delimiter))


@lru_cache(maxsize=1)
def load_table():
    """반환: {5자리 코드: 정식 지역명} (시·도와 시·군·구 단위만, 폐지된 코드 제외)"""
    files = sorted(glob.glob(os.path.join(DATA_DIR, "*법정동*.csv")))
    if not files:
        raise RuntimeError(f"{DATA_DIR} 폴더에 법정동 코드 파일(*법정동*.csv)이 없습니다.")
    rows = _rows(files[-1])
    header = [cell.strip() for cell in rows[0]]

    def column(*names):
        for name in names:
            if name in header:
                return header.index(name)
        return None

    i_code = column("법정동코드")
    i_full = column("법정동명")
    i_sido, i_sigungu = column("시도명"), column("시군구명")
    i_alive, i_deleted = column("폐지여부"), column("삭제일자")
    if i_code is None:
        raise RuntimeError("법정동 코드 파일에서 '법정동코드' 열을 찾지 못했습니다.")

    table = {}
    for row in rows[1:]:
        if len(row) <= i_code:
            continue
        code = row[i_code].strip()
        if len(code) != 10 or not code.isdigit() or code[5:] != "00000":
            continue   # 읍·면·동 단위는 쓰지 않음
        if i_alive is not None and len(row) > i_alive and row[i_alive].strip() not in ("", "존재"):
            continue
        if i_deleted is not None and len(row) > i_deleted and row[i_deleted].strip():
            continue
        if i_full is not None:
            name = row[i_full].strip()
        elif i_sido is not None:
            parts = [row[i_sido].strip()]
            if i_sigungu is not None and len(row) > i_sigungu:
                parts.append(row[i_sigungu].strip())
            name = " ".join(part for part in parts if part)
        else:
            continue
        if name:
            table[code[:5]] = " ".join(name.split())
    return table


def available():
    try:
        return bool(load_table())
    except Exception:
        return False


# ---------------------------------------------------------------
# 코드 구조 (시·도 / 시·군·구 / 시 아래 구)
# ---------------------------------------------------------------

def _is_sido(code):
    return code[2:] == "000"


@lru_cache(maxsize=1)
def _structure():
    table = load_table()
    codes = set(table)
    children = {}
    for code in codes:
        if _is_sido(code) or code[4] != "0":
            continue
        kids = {c for c in codes if c != code and c[:4] == code[:4]}
        if kids:
            children[code] = kids          # 예: 고양시(41280) → 덕양구·일산동구·일산서구
    leaves_by_sido = {}
    for code in codes:
        if _is_sido(code) or code in children:
            continue
        leaves_by_sido.setdefault(code[:2], set()).add(code)
    return children, leaves_by_sido


def sido_name(prefix):
    return load_table().get(prefix + "000")


# ---------------------------------------------------------------
# 변환
# ---------------------------------------------------------------

def codes_to_names(codes):
    """지역 코드 목록 → 정식 지역명 목록. 시·도 전체면 시·도만, 전국이면 ["전국"].
    변환할 수 없으면 None."""
    table = load_table()
    children, leaves_by_sido = _structure()
    raw = {str(code).strip()[:5] for code in codes if str(code).strip()}

    # 법정동 파일에 없는 예전 코드(행정구역 개편·통합 전 코드)는 정확한 구를 알 수 없으므로
    # 지금의 시·도 전체로 넓게 남긴다. (빼 버리면 그 지역 청년에게 정책이 안 보이게 됨)
    picked, legacy_sidos = set(), set()
    for code in raw:
        if code in table:
            picked.add(code)
            continue
        prefix = MERGED_SIDO_PREFIX.get(code[:2], code[:2])
        if prefix + "000" in table:
            legacy_sidos.add(prefix)
    if not picked and not legacy_sidos:
        return None

    names, full_sidos = [], 0
    for prefix in sorted({code[:2] for code in picked} | legacy_sidos):
        mine = {code for code in picked if code[:2] == prefix}
        expanded = set(mine)
        for code in mine:
            expanded |= children.get(code, set())
        leaves = leaves_by_sido.get(prefix, set())
        if prefix in legacy_sidos or any(_is_sido(code) for code in mine) or (leaves and leaves <= expanded):
            names.append(sido_name(prefix) or table.get(sorted(mine)[0]))
            full_sidos += 1
        else:
            names.extend(sorted(table[code] for code in mine if not _is_sido(code)))

    if full_sidos and full_sidos == len(leaves_by_sido):
        return [NATIONWIDE]
    return names


def normalize_name(text, hint_sido=None):
    """'은평구', '서울 은평구', '서울특별시 은평구' → '서울특별시 은평구'.
    hint_sido: 같은 이름의 구가 여러 시·도에 있을 때 고를 시·도 (예: 은평구청 → 서울특별시).
    찾을 수 없거나 애매하면 None."""
    if not text:
        return None
    text = " ".join(str(text).split())
    if NATIONWIDE in text:
        return NATIONWIDE
    values = set(load_table().values())
    if text in values:
        return text

    words = text.split()
    sidos = [name for code, name in load_table().items() if _is_sido(code)]
    sido_hits = [name for name in sidos if name.startswith(words[0])]

    if len(words) == 1 and len(sido_hits) == 1:
        return sido_hits[0]                                   # '서울' → '서울특별시'
    if len(words) >= 2 and sido_hits:
        for sido in sido_hits:
            full = " ".join([sido] + words[1:])
            if full in values:
                return full                                   # '서울 은평구' → '서울특별시 은평구'

    candidates = [name for name in values if name.endswith(" " + " ".join(words))]
    if len(candidates) == 1:
        return candidates[0]
    if hint_sido:
        hinted = [name for name in candidates if name.startswith(hint_sido)]
        if len(hinted) == 1:
            return hinted[0]
    return None


def name_to_code(name):
    name = normalize_name(name)
    if not name or name == NATIONWIDE:
        return None
    for code, value in load_table().items():
        if value == name:
            return code
    return None


def region_overlaps(user_region, policy_regions):
    """수집 단계의 느슨한 지역 거르기. 단어 단위로 한쪽이 다른 쪽의 앞부분이면 겹친다고 본다.
    (자격 확정은 매칭 에이전트가 한다.)"""
    if not user_region or not policy_regions:
        return True
    user_words = user_region.split()
    for region in policy_regions:
        if region == NATIONWIDE:
            return True
        words = region.split()
        size = min(len(words), len(user_words))
        if words[:size] == user_words[:size]:
            return True
    return False


def in_scope(regions, target_sidos, include_nationwide=True, include_unknown=True):
    """정책 지역이 수집 범위(예: 서울특별시·경기도)에 들어가는지.
    regions: 정책의 region 리스트 (예: ["서울특별시 은평구"], ["경기도"], ["전국"], None)
    - 대상 시·도 전체 또는 그 안의 시·군·구 정책 → 포함
    - 전국 정책 → include_nationwide 에 따라
    - 지역 정보 없음 → include_unknown 에 따라 (매칭 단계에서 판단)
    """
    if not regions:
        return include_unknown
    for region in regions:
        if region == NATIONWIDE:
            if include_nationwide:
                return True
            continue
        if region.split()[0] in target_sidos:
            return True
    return False
