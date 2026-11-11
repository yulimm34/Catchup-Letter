"""검색/매칭 에이전트 테스트 (LLM 은 MOCK 또는 가짜 client 사용, API 키 불필요)

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m unittest tests.test_matching_agent -v
"""

import json
import unittest
from pathlib import Path

from src.agents_matching import matching_agent as m

BASE = "2026-11-10"
FIXTURE = Path(__file__).parent / "fixtures" / "collector_hayoung_jagyeokjeung.json"


def youth_policy(**overrides):
    """온통청년 수집 결과 모양 (지역 = 시군구 코드, 혼인·소득·모집방식 null)."""
    policy = {
        "policy_id": "TEST-youth-001",
        "title": "테스트 청년 일자리 정책",
        "source": "온통청년",
        "source_url": "https://example.com",
        "category": ["일자리"],
        "keywords": ["취업"],
        "region": ["11110", "11380", "11680"],
        "age_min": 19,
        "age_max": 34,
        "marital": None,
        "employment": [],
        "income": {"text": None, "type": None, "value": None},
        "apply_type": None,
        "apply_start": None,
        "apply_end": None,
        "apply_period_text": "20261101 ~ 20261231",
        "details": {},
        "raw_text": "서울 거주 청년의 취업을 지원합니다.",
        "missing_fields": ["marital", "apply_type", "income"],
        "summary": None,
        "collected_at": BASE,
    }
    policy.update(overrides)
    return policy


class FakeResponse:
    def __init__(self, text):
        self.output_text = text


class FakeClient:
    """LLM 대신 정해진 JSON 을 돌려주는 가짜 OpenAI client."""

    def __init__(self, answer):
        self.answer = answer
        self.responses = self

    def create(self, **kwargs):
        return FakeResponse(json.dumps(self.answer, ensure_ascii=False))


def run(policies, profile=None, **kwargs):
    kwargs.setdefault("mock", True)
    return m.match(profile or m.HAYOUNG, policies, ["온통청년"], base_date=BASE, **kwargs)


class RuleTest(unittest.TestCase):
    def test_age_from_birth_date(self):
        user = m.normalize_profile(m.HAYOUNG, m.get_base_date(BASE))
        self.assertEqual(user["age"], 28)

    def test_region_code_pass_and_exclude(self):
        result = run([youth_policy()])["data"]["results"][0]
        self.assertIn("[region]", " ".join(result["passed"]))

        other = run([youth_policy(region=["26110"])])["data"]["results"][0]
        self.assertEqual(other["judgement"], m.J_NO)

    def test_region_name_short_gu(self):
        user = m.normalize_profile(m.HAYOUNG, m.get_base_date(BASE))
        self.assertEqual(m.check_region(user, {"region": ["은평구"]})["result"], m.PASS)
        self.assertEqual(m.check_region(user, {"region": ["강남구"]})["result"], m.EXCLUDE)

    def test_age_zero_is_unknown(self):
        user = m.normalize_profile(m.HAYOUNG, m.get_base_date(BASE))
        self.assertEqual(m.check_age(user, {"age_min": 0, "age_max": 0})["result"], m.CHECK)
        self.assertEqual(m.check_age(user, {"age_min": 19, "age_max": 0})["result"], m.PASS)

    def test_median_income_needs_household(self):
        policy = youth_policy(income={"text": "중위소득 120% 이하", "type": "중위소득", "value": 120},
                              apply_type="기간", apply_start="2026-11-01", apply_end="2026-11-30")
        first = run([policy])
        self.assertEqual(first["status"], "need_user_input")
        self.assertIn("household_annual", first["data"]["question_to_user"]["keys"])

        answered = {**m.HAYOUNG, "extra_info": {"household_annual": 4000}}
        again = run([policy], profile=answered)["data"]["results"][0]
        self.assertNotIn("household_annual", again["missing_info"])


class ApplyTest(unittest.TestCase):
    def test_period_text_parsed(self):
        result = run([youth_policy()])["data"]["results"][0]
        self.assertEqual(result["apply_status"], "모집 중")

    def test_closed_policy_shown_but_no_question(self):
        collected = json.loads(FIXTURE.read_text(encoding="utf-8"))
        response = m.match_collector_result(m.HAYOUNG, collected, base_date=BASE, mock=True)
        result = response["data"]["results"][0]
        self.assertEqual(result["apply_status"], m.CLOSED)
        self.assertNotEqual(response["status"], "need_user_input")
        self.assertEqual(response["checked_sources"], ["온통청년", "은평구청"])


class LlmGuardTest(unittest.TestCase):
    def test_fake_evidence_is_rejected(self):
        client = FakeClient({
            "field_judgements": [{"field": "marital", "result": "통과", "evidence": "미혼 청년만 신청 가능"}],
            "extra_requirements": [],
        })
        result = run([youth_policy()], client=client, mock=False)["data"]["results"][0]
        self.assertIn("marital", result["missing_info"])  # 원문에 없는 근거라 판정 보류

    def test_real_evidence_is_accepted(self):
        client = FakeClient({
            "field_judgements": [{"field": "employment", "result": "통과",
                                  "evidence": "서울 거주 청년의 취업을 지원합니다."}],
            "extra_requirements": [],
        })
        result = run([youth_policy()], client=client, mock=False)["data"]["results"][0]
        self.assertNotIn("employment", result["missing_info"])

    def test_guess_without_user_info_becomes_question(self):
        """실제 시연에서 나온 경우: LLM 이 사용자 수급 이력을 모르면서 '통과'라고 답함."""
        policy = youth_policy(raw_text="서울 거주 청년 지원. 국민취업지원제도 동일 해 중복수급 불가",
                              apply_type="기간", apply_start="2026-11-01", apply_end="2026-11-30")
        client = FakeClient({
            "field_judgements": [],
            "extra_requirements": [{"requirement": "중복수급 제한", "result": "통과",
                                    "evidence": "국민취업지원제도 동일 해 중복수급 불가",
                                    "user_basis": None, "needed_user_info": "null", "question": None}],
        })
        response = run([policy], client=client, mock=False)
        extra = response["data"]["results"][0]["trace"]["extras"][0]
        self.assertEqual(extra["result"], m.CHECK)
        self.assertEqual(response["status"], "need_user_input")

    def test_unknown_result_and_widening_exception(self):
        """실제 시연에서 나온 경우: 추가 요건에 '언급없음'을 쓰고, 예외 허용 문장도 요건으로 넣음."""
        policy = youth_policy(raw_text="정부일자리 참여자는 지원가능\n국민취업지원제도 동일 해 중복수급 불가",
                              apply_type="기간", apply_start="2026-11-01", apply_end="2026-11-30")
        client = FakeClient({
            "field_judgements": [],
            "extra_requirements": [
                {"requirement": "정부일자리 참여자 허용", "kind": "예외허용", "result": "언급없음",
                 "evidence": "정부일자리 참여자는 지원가능"},
                {"requirement": "중복수급 제한", "kind": "제한", "result": "언급없음",
                 "evidence": "국민취업지원제도 동일 해 중복수급 불가", "question": "올해 국민취업지원제도를 받으셨나요?"},
            ],
        })
        response = run([policy], client=client, mock=False)
        extras = response["data"]["results"][0]["trace"]["extras"]
        self.assertEqual(len(extras), 1)
        self.assertEqual(extras[0]["result"], m.CHECK)
        self.assertEqual(response["status"], "need_user_input")

    def test_llm_error_keeps_rule_result(self):
        class Broken:
            responses = None

        result = run([youth_policy()], client=Broken(), mock=False)
        self.assertNotEqual(result["status"], "failed")


class StatusTest(unittest.TestCase):
    def test_empty_policies(self):
        self.assertEqual(run([])["status"], "insufficient_results")

    def test_all_excluded(self):
        self.assertEqual(run([youth_policy(region=["26110"])])["status"], "insufficient_results")

    def test_bad_input_returns_failed(self):
        self.assertEqual(run([{"title": "policy_id 없음"}])["status"], "failed")


if __name__ == "__main__":
    unittest.main()
