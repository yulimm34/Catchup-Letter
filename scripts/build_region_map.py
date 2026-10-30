# 공식 CSV에서 지역 코드와 시도명을 추출한 뒤, 실제 SQLite에 저장된 정책 코드와 일치하는 것만 region_code_map.json에 저장

"""
Catch-Up Letter - 공식 지역 코드 매핑 생성

1. 국토교통부 법정동 CSV 불러오기
2. 10자리 법정동코드에서 앞 5자리 추출
3. 공식 시도명 표준화
4. 실제 정책 DB의 지역 코드와 비교
5. 일치하는 코드만 JSON에 저장

주의:
- 지역 코드의 의미를 임의로 추측하지 않는다.
- 공식 CSV와 매칭되지 않으면 미확인으로 남긴다.
- 기존 정책 DB는 변경하지 않는다.
"""

import json
from collections import Counter
from pathlib import Path

import pandas as pd

from src.database import get_policies


BASE_DIR = Path(__file__).resolve().parents[1]

CSV_PATH = BASE_DIR / "data" / "official_region_codes.csv"
MAP_PATH = BASE_DIR / "data" / "region_code_map.json"


# 공식 시도명을 웹앱에서 사용하는 지역명으로 통일
REGION_NAMES = {
    "서울특별시": "서울",
    "부산광역시": "부산",
    "대구광역시": "대구",
    "인천광역시": "인천",
    "광주광역시": "광주",
    "대전광역시": "대전",
    "울산광역시": "울산",
    "세종특별자치시": "세종",
    "경기도": "경기",
    "강원특별자치도": "강원",
    "강원도": "강원",
    "충청북도": "충북",
    "충청남도": "충남",
    "전북특별자치도": "전북",
    "전라북도": "전북",
    "전라남도": "전남",
    "경상북도": "경북",
    "경상남도": "경남",
    "제주특별자치도": "제주",
}

# 행정구역 개편 등으로 기존 선택지와 일대일로
# 대응하지 않는 시도명은 자동으로 추측하지 않는다.


def load_official_csv():
    """공식 법정동 CSV를 문자열로 읽는다."""

    if not CSV_PATH.exists():
        raise FileNotFoundError(
            f"공식 지역 코드 파일이 없습니다: {CSV_PATH}"
        )

    for encoding in ["utf-8-sig", "cp949", "euc-kr"]:
        try:
            df = pd.read_csv(
                CSV_PATH,
                encoding=encoding,
                dtype=str,
                keep_default_na=False,
            )
            df.columns = df.columns.str.strip()
            return df
        except UnicodeDecodeError:
            continue

    raise ValueError("CSV 파일 인코딩을 확인해 주세요.")


def find_column(df, candidates):
    """CSV에서 원하는 컬럼명을 찾는다."""

    for name in candidates:
        if name in df.columns:
            return name

    raise ValueError(
        f"필요한 컬럼이 없습니다. "
        f"찾는 컬럼: {candidates}, "
        f"현재 컬럼: {list(df.columns)}"
    )


def get_policy_codes():
    """SQLite에 존재하는 지역 코드를 수집한다."""

    codes = set()

    for policy in get_policies():
        raw = str(policy.get("region") or "")

        for code in raw.split(","):
            code = code.strip()

            if code:
                codes.add(code)

    return codes


def build_map():
    """공식 CSV와 정책 지역 코드를 대조한다."""

    df = load_official_csv()

    code_col = find_column(
        df,
        ["법정동코드", "법정동 코드", "지역코드"]
    )

    region_col = find_column(
        df,
        ["시도명", "시도 명"]
    )

    policy_codes = get_policy_codes()

    # 같은 5자리 코드가 서로 다른 지역으로 나타나는지 검사
    candidates = {}
    conflicts = set()

    for _, row in df.iterrows():

        full_code = str(row[code_col]).strip()
        region_name = str(row[region_col]).strip()

        # 공식 법정동코드는 10자리 숫자
        if len(full_code) != 10 or not full_code.isdigit():
            continue

        # 매핑을 확인할 수 있는 지역명만 사용
        region = REGION_NAMES.get(region_name)

        if not region:
            continue

        code = full_code[:5]

        # 실제 정책 DB에 있는 코드만 매핑
        if code not in policy_codes:
            continue

        if code in candidates and candidates[code] != region:
            conflicts.add(code)
        else:
            candidates[code] = region

    # 서로 다른 지역명으로 충돌하는 코드는 제거
    region_map = {
        code: region
        for code, region in candidates.items()
        if code not in conflicts
    }

    unmapped = sorted(policy_codes - set(region_map))

    print("=" * 50)
    print("Catch-Up Letter 공식 지역 코드 매핑")
    print("=" * 50)
    print(f"정책 DB의 고유 지역 코드: {len(policy_codes)}개")
    print(f"공식 자료와 일치한 코드: {len(region_map)}개")
    print(f"미매핑 코드: {len(unmapped)}개")
    print(f"지역 충돌 코드: {len(conflicts)}개")

    print("\n[지역별 매핑 코드 수]")
    for region, count in sorted(
        Counter(region_map.values()).items()
    ):
        print(f"{region}: {count}개")

    print("\n[미매핑 코드 예시]")
    print(", ".join(unmapped[:30]) or "없음")

    if not region_map:
        print("\n매핑된 코드가 없어 JSON 파일을 변경하지 않습니다.")
        return

    # 기존 매핑 파일 백업
    if MAP_PATH.exists():
        backup_path = MAP_PATH.with_suffix(".json.bak")
        backup_path.write_bytes(MAP_PATH.read_bytes())

    # 정상적으로 대조된 코드만 저장
    MAP_PATH.write_text(
        json.dumps(
            region_map,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )

    print(f"\n매핑 파일 저장 완료: {MAP_PATH}")
    print("미매핑 코드는 추천 시 계속 미확인으로 처리됩니다.")


if __name__ == "__main__":
    build_map()
