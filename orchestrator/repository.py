"""저장소 인터페이스. 모든 모듈은 DB에 직접 접근하지 않고 이 메서드만 쓴다.

지금은 FakeRepository(메모리 딕셔너리)를 쓰고,
C(이유림)가 실제 DB를 정하면 같은 메서드를 가진 클래스로 바꿔 끼운다.
"""

from datetime import date

from schemas import Policy, UserProfile


class PolicyRepository:
    def save_policies(self, policies: list[Policy]) -> None:
        raise NotImplementedError

    def find_policies(self, user: UserProfile) -> list[Policy]:
        raise NotImplementedError

    def get_policy(self, policy_id: str) -> Policy | None:
        raise NotImplementedError

    def save_summary(self, policy_id: str, summary: str) -> None:
        raise NotImplementedError


class FakeRepository(PolicyRepository):
    def __init__(self):
        self._policies: dict[str, Policy] = {}

    def save_policies(self, policies: list[Policy]) -> None:
        for p in policies:
            self._policies[p.policy_id] = p

    def find_policies(self, user: UserProfile) -> list[Policy]:
        # 진짜 매칭 규칙(B 담당)이 오기 전까지는 지역 + 키워드만 대충 거른다.
        out = []
        for p in self._policies.values():
            if p.region and "전국" not in p.region:
                if not any(user.region in r or r in user.region for r in p.region):
                    continue
            out.append(p)
        return out

    def get_policy(self, policy_id: str) -> Policy | None:
        return self._policies.get(policy_id)

    def save_summary(self, policy_id: str, summary: str) -> None:
        if policy_id in self._policies:
            self._policies[policy_id].summary = summary


def sample_policies() -> list[Policy]:
    """합의안 형식 그대로 만든 가짜 정책 3건 (A의 수집 결과가 오기 전까지 사용)."""
    today = date.today().isoformat()
    return [
        Policy(
            policy_id="TEST-001",
            title="청년 자격증 응시료 지원",
            source="은평구청",
            source_url="https://example.com/ep-001",
            category=["일자리"],
            keywords=["자격증", "응시료"],
            region=["서울특별시 은평구"],
            age_min=19, age_max=39,
            marital="무관",
            employment=["미취업"],
            apply_type="기간",
            apply_start="2026-11-01",
            apply_end="2026-12-31",
            raw_text="(원문 전문)",
            collected_at=today,
        ),
        Policy(
            policy_id="TEST-002",
            title="청년 이사비 지원",
            source="온통청년",
            source_url="https://example.com/test-002",
            category=["주거"],
            keywords=["이사", "전세"],
            region=["서울특별시"],
            age_min=19, age_max=39,
            marital="무관",
            employment=["무관"],
            apply_type="기간",
            apply_start="2026-11-01",
            apply_end=None,                      # 마감일 누락 케이스
            missing_fields=["apply_end"],
            raw_text="(원문 전문)",
            collected_at=today,
        ),
        Policy(
            policy_id="TEST-003",
            title="청년 면접정장 대여",
            source="온통청년",
            source_url="https://example.com/test-003",
            category=["일자리"],
            keywords=["면접", "정장"],
            region=["전국"],
            age_min=19, age_max=34,
            marital="무관",
            employment=["미취업", "재직"],
            apply_type="상시",
            raw_text="(원문 전문)",
            collected_at=today,
        ),
    ]
