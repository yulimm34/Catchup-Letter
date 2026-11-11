"""실행 방법: 이 폴더에서  python run_demo.py

수집 그래프(하루 1회 역할) → 검색 그래프(사용자 검색 역할)를 순서대로 돌려서
전체 뼈대가 작동하는지 확인한다.
"""

import json

from repository import FakeRepository
from schemas import UserProfile
from graphs.collect_graph import build_collect_graph
from graphs.search_graph import build_search_graph

repo = FakeRepository()

print("=" * 50)
print("1) 수집 그래프 실행 (스케줄러가 매일 부르는 부분)")
collect_graph = build_collect_graph(repo)
result = collect_graph.invoke({})
print("   저장 상태:", result["status"])
print("   저장된 정책 수:", len(result["clean_policies"]))

print()
print("=" * 50)
print("2) 검색 그래프 실행 (웹에서 검색 버튼 누르면 도는 부분)")
hayoung = UserProfile(
    user_id="test-user-01",
    region="서울특별시 은평구",
    birth_date="1998-02-10",
    marital="미혼",
    employment="미취업",
    education="대학교 졸업",
    income={"annual": 0, "household_annual": None},
    household_size=4,
    interest_category=["일자리"],
    keywords=["자격증", "응시료"],
)
search_graph = build_search_graph(repo)
result = search_graph.invoke({"user": hayoung})

print("   웹(C)에 돌려줄 최종 JSON:")
print(json.dumps(result["final"], ensure_ascii=False, indent=2))
