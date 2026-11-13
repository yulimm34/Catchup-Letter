"""샘플 모드용 가짜 출처 데이터.

실제 온통청년 API / 은평구청 수집 도구를 연결하기 전에
에이전트의 판단 흐름(부족 판단 → 추가 탐색 → 선택)을 시험하는 용도입니다.
은평구청 샘플의 source_url, raw_text 는 실제 공고 내용으로 바꿔 넣으세요.
"""

YOUTH_SAMPLES = [
    {
        "policy_id": "sample_youth_001",
        "title": "서울 청년 취업역량 강화 교육",
        "source": "온통청년",
        "source_url": "https://www.youthcenter.go.kr/",
        "category": ["일자리"],
        "keywords": ["취업", "교육"],
        "region": ["서울특별시"],
        "age_min": 19,
        "age_max": 39,
        "marital": "무관",
        "employment": ["미취업자"],
        "income": {"text": "제한 없음", "type": "무관", "value": None},
        "apply_type": "기간",
        "apply_start": "2026-11-01",
        "apply_end": "2026-11-30",
        "raw_text": "서울시에 거주하는 만 19~39세 미취업 청년을 대상으로 취업역량 강화 교육을 제공합니다.",
        "missing_fields": [],
        "summary": None,
        "collected_at": "2026-11-10",
    },
    {
        "policy_id": "sample_youth_002",
        "title": "청년 월세 한시 특별지원",
        "source": "온통청년",
        "source_url": "https://www.youthcenter.go.kr/",
        "category": ["주거"],
        "keywords": ["월세", "주거"],
        "region": ["전국"],
        "age_min": 19,
        "age_max": 34,
        "marital": "무관",
        "employment": ["무관"],
        "income": {"text": "중위소득 60% 이하", "type": "중위소득", "value": 60},
        "apply_type": "상시",
        "apply_start": None,
        "apply_end": None,
        "raw_text": "부모와 별도 거주하는 무주택 청년에게 월 최대 20만 원의 월세를 지원합니다.",
        "missing_fields": ["apply_start", "apply_end"],
        "summary": None,
        "collected_at": "2026-11-10",
    },
]

EUNPYEONG_SAMPLES = [
    {
        "policy_id": "eunpyeong_sample_001",
        "title": "은평구 청년 자격증 응시료 지원",
        "source": "은평구청",
        "source_url": "(실제 은평구청 공고 링크로 교체)",
        "category": ["일자리"],
        "keywords": ["자격증", "응시료"],
        "region": ["서울특별시 은평구"],
        "age_min": None,
        "age_max": None,
        "marital": "무관",
        "employment": ["미취업자"],
        "income": {"text": "", "type": "무관", "value": None},
        "apply_type": "기간",
        "apply_start": None,
        "apply_end": None,
        "raw_text": "(실제 은평구청 공고 본문을 그대로 붙여 넣기) 은평구에 거주하는 미취업 청년의 자격증 시험 응시료를 지원합니다.",
        "missing_fields": ["age_min", "age_max", "apply_start", "apply_end"],
        "summary": None,
        "collected_at": "2026-11-10",
    },
]


def search_samples(samples, keyword):
    """제목·키워드·원문에 검색어가 들어간 샘플 정책만 돌려준다."""
    results = []
    for policy in samples:
        text = policy["title"] + " " + " ".join(policy["keywords"]) + " " + policy["raw_text"]
        if keyword in text:
            results.append(policy)
    return results
