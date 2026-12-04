"""실행: 프로젝트 루트에서  python -m orchestrator.run_demo

저장된 정책으로 검색·소식지 흐름을 확인한다. (메일은 승인 전까지만, 실제 발송 없음)
"""

import sys

from src.agents_gayeong import policy_store
from src.agents_matching import matching_agent
from src.agents_mail import mail_agent
from orchestrator.graphs.search_graph import run_search
from orchestrator.graphs.mail_graph import start_newsletter, approve_newsletter

LINE = "=" * 60


def show(event):
    print(f"   [{event['agent']}] {event.get('message', '')}")


def demo_search():
    print(LINE)
    print("1) 검색 그래프 — 비로그인 사용자가 조건만 넣고 검색")
    guest = {"user_type": "guest", "region": "서울특별시 은평구", "employment": ["미취업자"]}
    result = run_search(guest, keyword="", mode="fast", on_progress=show)
    print(f"\n   상태: {result['status']}")
    print(f"   메시지: {result['message']}")
    results = (result.get("data") or {}).get("results") or []
    for item in results[:3]:
        print(f"   - {item['policy_id']} | {item['judgement']} | {item.get('title', '')}")
    print(f"   ... 총 {len(results)}건")


def demo_mail():
    print()
    print(LINE)
    print("2) 소식지 그래프 — 초안 생성 → 승인 대기 → 거부/승인")

    policies = policy_store.load_policies()
    if not policies:
        print("   저장된 정책이 없어 건너뜁니다.")
        return

    user = {
        "user_id": "demo-user-01", "email": "demo@example.com",
        "user_type": "member", "region": "서울특별시 은평구",
        "birth_date": "1998-02-10", "marital": "미혼",
        "income_range": {"min": 0, "max": 0}, "education": ["대학 졸업"],
        "employment": ["미취업자"], "household": {"size": 4, "annual": None},
        "open_only": False, "extra_info": {},
    }
    scraps = [p["policy_id"] for p in policies[:2]]  # 앞 2건을 스크랩했다고 가정

    started = start_newsletter(
        user=user, scraps=scraps, policies=policies,
        settings={"enabled": True}, thread_id="demo-01",
        mock=True,  # LLM 없이 규칙으로만 고른다
        on_progress=show,
    )

    if started["status"] != "waiting":
        print(f"\n   발송하지 않음: {started['final']['message']}")
        return

    ask = started["ask"]
    print(f"\n   >>> 승인 대기 중 <<<")
    print(f"   받는 사람: {ask['to']}")
    print(f"   제목: {ask['subject']}")
    print(f"   담긴 정책: {ask['policy_ids']}")

    print("\n   (데모에서는 승인을 거부해 실제 발송을 막는다)")
    refused = approve_newsletter(False, "김서영", thread_id="demo-01", graph=started["graph"])
    print(f"   결과: {refused['status']} · {refused['message']}")


if __name__ == "__main__":
    if not policy_store.load_policies():
        print("저장된 정책이 없습니다. 먼저 수집을 한 번 돌려 주세요:")
        print("  python -m orchestrator.schedule --once --use-cache --limit 5")
        sys.exit(0)
    demo_search()
    demo_mail()
