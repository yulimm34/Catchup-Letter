"""검색/매칭 에이전트 테스트 (LLM 은 MOCK 또는 가짜 client 사용, API 키 불필요)

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m unittest tests.test_matching_agent -v
"""

import json
import unittest
from pathlib import Path

from src.agents_matching import matching_agent as m

BASE = "2026-11-11"
FIXTURE = Path(__file__).parent / "fixtures" / "collector_v3_hayoung_jagyeokjeung.json"


def policy(**overrides):
    """설계정의서 v0.3 형식의 정책 (지역은 정식 지역명)."""
    data = {
        "policy_id": "TEST-001",
        "title": "테스트 청년 일자리 정책",
        "source": "온통청년",
        "source_url": "https://example.com",
        "category": ["일자리"],
        "keywords": ["취업"],
        "region": ["서울특별시"],
        "age_min": 19,
        "age_max": 34,
        "marital": "무관",
        "employment": ["미취업자"],
        "education": ["무관"],
        "major": ["무관"],
        "special_target": ["무관"],
        "income": {"text": "제한없음", "type": "무관", "value": None},
        "apply_type": "기간",
        "apply_start": "2026-11-01",
        "apply_end": "2026-11-30",
        "details": {"상세내용": "", "신청방법": "", "제출서류": "", "유의사항": "", "문의처": ""},
        "raw_text": "서울 거주 미취업 청년의 취업을 지원합니다.",
        "missing_fields": [],
        "summary": None,
        "collected_at": BASE,
    }
    data.update(overrides)
    return data


class FakeResponse:
    def __init__(self, text):
        self.output_text = text


class FakeClient:
    """LLM 대신 정해진 JSON 을 돌려주는 가짜 OpenAI client."""

    def __init__(self, answer):
        self.answer = answer
        self.responses = self

    def create(self, **kwargs):
        self.last_input = kwargs.get("input")
        return FakeResponse(json.dumps(self.answer, ensure_ascii=False))


def run(policies, conditions=None, **kwargs):
    kwargs.setdefault("mock", True)
    return m.match(conditions if conditions is not None else m.HAYOUNG, policies, ["온통청년"],
                   base_date=BASE, **kwargs)


def first(response):
    return response["data"]["results"][0]


def field(result, name):
    return next(f for f in result["trace"]["fields"] if f["field"] == name)


class GuestTest(unittest.TestCase):
    """비로그인: 고르지 않은 조건은 거르지 않는다."""

    def test_empty_conditions_show_everything(self):
        result = first(run([policy()], conditions={"user_type": "guest"}))
        self.assertEqual(result["judgement"], m.J_OK)
        self.assertIn("나이", result["unchecked"])

    def test_no_region_does_not_exclude_local_policy(self):
        result = first(run([policy(region=["서울특별시 은평구"])], conditions={"user_type": "guest"}))
        self.assertNotEqual(result["judgement"], m.J_NO)

    def test_sido_only_for_district_policy_is_check(self):
        result = first(run([policy(region=["서울특별시 은평구"])], conditions={"region": "서울특별시"}))
        self.assertEqual(field(result, "region")["result"], m.CHECK)

    def test_multi_employment_any_match(self):
        self.assertEqual(first(run([policy()], conditions={"employment": ["재직자", "미취업자"]}))["judgement"],
                         m.J_OK)
        self.assertEqual(first(run([policy()], conditions={"employment": ["재직자"]}))["judgement"], m.J_NO)

    def test_special_target_policy_not_hidden_when_not_selected(self):
        result = first(run([policy(special_target=["장애인"])], conditions={"user_type": "guest"}))
        self.assertEqual(result["judgement"], m.J_OK)
        self.assertIn("장애인", field(result, "special_target")["reason"])

    def test_special_target_mismatch_excluded(self):
        response = run([policy(special_target=["장애인"])], conditions={"special_target": ["여성"]})
        self.assertEqual(first(response)["judgement"], m.J_NO)


class MemberTest(unittest.TestCase):
    """로그인: 저장된 내 조건으로 판정."""

    def test_age_from_birth_date(self):
        user = m.normalize_conditions(m.HAYOUNG, m.get_base_date(BASE))
        self.assertEqual(user["age"], 28)

    def test_region_word_prefix(self):
        user = m.normalize_conditions({"region": "경기도 고양시 덕양구"}, m.get_base_date(BASE))
        self.assertEqual(m.check_region(user, policy(region=["경기도 고양시"]))["result"], m.PASS)
        self.assertEqual(m.check_region(user, policy(region=["경기도 고양시 일산동구"]))["result"], m.EXCLUDE)
        self.assertEqual(m.check_region(user, policy(region=["전국"]))["result"], m.PASS)

    def test_old_profile_format_still_works(self):
        old = {"region": "서울특별시 은평구", "age": 28, "marital": "미혼", "employment": "미취업", "income": 0}
        user = m.normalize_conditions(old, m.get_base_date(BASE))
        self.assertEqual(user["employment"], ["미취업자"])
        self.assertEqual((user["income_min"], user["income_max"]), (0, 0))


class IncomeTest(unittest.TestCase):
    def check(self, low, high, value=3000):
        user = m.normalize_conditions({"income_range": {"min": low, "max": high}}, m.get_base_date(BASE))
        return m.check_income(user, policy(income={"text": "", "type": "연소득", "value": value}))["result"]

    def test_income_range(self):
        self.assertEqual(self.check(0, 2000), m.PASS)
        self.assertEqual(self.check(4000, 5000), m.EXCLUDE)
        self.assertEqual(self.check(2000, 4000), m.CHECK)
        self.assertEqual(self.check(None, None), m.SKIP)

    def test_median_income_asks_household_in_precise(self):
        p = policy(income={"text": "중위소득 120% 이하", "type": "중위소득", "value": 120})
        response = run([p], conditions={**m.HAYOUNG, "household": {"size": None, "annual": None}})
        self.assertEqual(response["status"], "need_user_input")
        self.assertIn("household", response["data"]["question_to_user"]["keys"])
        answered = {**m.HAYOUNG, "household": {"size": 4, "annual": 4000}}
        self.assertNotIn("income", first(run([p], conditions=answered))["missing_info"])


class ModeTest(unittest.TestCase):
    def test_fast_mode_never_calls_llm(self):
        class Boom:
            @property
            def responses(self):
                raise AssertionError("fast 모드에서 LLM 호출")

        response = run([policy()] * 3, mode="fast", client=Boom(), mock=False)
        self.assertEqual(response["status"], "success")
        self.assertNotIn("trace", first(response))

    def test_fast_mode_hides_excluded(self):
        response = run([policy(), policy(policy_id="TEST-002", region=["부산광역시"])], mode="fast")
        self.assertEqual(len(response["data"]["results"]), 1)
        self.assertEqual(response["data"]["counts"]["excluded"], 1)

    def test_filters_category_and_open_only(self):
        policies = [policy(), policy(policy_id="TEST-002", category=["주거"]),
                    policy(policy_id="TEST-003", apply_type="마감")]
        response = run(policies, conditions={"categories": ["일자리"], "open_only": True}, mode="fast")
        self.assertEqual([r["policy_id"] for r in response["data"]["results"]], ["TEST-001"])
        self.assertEqual(response["data"]["counts"]["filtered"], 2)


class CollectorFormatTest(unittest.TestCase):
    def test_v3_collector_response(self):
        collected = json.loads(FIXTURE.read_text(encoding="utf-8"))
        response = m.match_collector_result(m.HAYOUNG, collected, base_date=BASE, mock=True)
        result = first(response)
        self.assertEqual(result["policy_id"], "EP-4645")
        self.assertEqual(result["apply_status"], m.CLOSED)
        self.assertEqual(response["searched_sources"], ["온통청년", "은평구청"])
        self.assertNotEqual(response["status"], "need_user_input")  # 마감 정책 때문에 묻지 않음

    def test_old_collector_response(self):
        old = {"status": "success", "data": [policy()], "checked_sources": ["온통청년"]}
        self.assertEqual(m.match_collector_result(m.HAYOUNG, old, base_date=BASE, mock=True)["status"], "success")


class LlmGuardTest(unittest.TestCase):
    def test_fake_evidence_is_rejected(self):
        client = FakeClient({
            "field_judgements": [{"field": "marital", "result": "통과", "evidence": "미혼 청년만 신청 가능"}],
            "extra_requirements": [],
        })
        result = first(run([policy(marital=None)], client=client, mock=False))
        self.assertIn("marital", result["missing_info"])

    def test_real_evidence_is_accepted(self):
        client = FakeClient({
            "field_judgements": [{"field": "employment", "result": "통과",
                                  "evidence": "서울 거주 미취업 청년의 취업을 지원합니다."}],
            "extra_requirements": [],
        })
        result = first(run([policy(employment=None)], client=client, mock=False))
        self.assertNotIn("employment", result["missing_info"])

    def test_sensitive_values_not_sent_to_llm(self):
        client = FakeClient({"field_judgements": [], "extra_requirements": []})
        conditions = {**m.HAYOUNG, "special_target": ["기초생활수급자"]}
        run([policy(special_target=None)], conditions=conditions, client=client, mock=False)
        self.assertNotIn("기초생활수급자", client.last_input)
        self.assertNotIn("income", json.loads(client.last_input)["user"])

    def test_llm_cannot_pass_income_without_user_value(self):
        client = FakeClient({
            "field_judgements": [{"field": "income", "result": "통과",
                                  "evidence": "서울 거주 미취업 청년의 취업을 지원합니다."}],
            "extra_requirements": [],
        })
        result = first(run([policy(income={"text": "", "type": None, "value": None})],
                           client=client, mock=False))
        self.assertEqual(field(result, "income")["result"], m.CHECK)

    def test_guess_without_user_info_becomes_question(self):
        p = policy(raw_text="서울 거주 청년 지원. 국민취업지원제도 동일 해 중복수급 불가")
        client = FakeClient({
            "field_judgements": [],
            "extra_requirements": [{"requirement": "중복수급 제한", "kind": "제한", "result": "통과",
                                    "evidence": "국민취업지원제도 동일 해 중복수급 불가",
                                    "user_basis": None, "needed_user_info": "null", "question": None}],
        })
        response = run([p], client=client, mock=False)
        self.assertEqual(first(response)["trace"]["extras"][0]["result"], m.CHECK)
        self.assertEqual(response["status"], "need_user_input")

    def test_unknown_result_and_widening_exception(self):
        p = policy(raw_text="정부일자리 참여자는 지원가능\n국민취업지원제도 동일 해 중복수급 불가")
        client = FakeClient({
            "field_judgements": [],
            "extra_requirements": [
                {"requirement": "정부일자리 참여자 허용", "kind": "예외허용", "result": "언급없음",
                 "evidence": "정부일자리 참여자는 지원가능"},
                {"requirement": "중복수급 제한", "kind": "제한", "result": "언급없음",
                 "evidence": "국민취업지원제도 동일 해 중복수급 불가", "question": "올해 국민취업지원제도를 받으셨나요?"},
            ],
        })
        response = run([p], client=client, mock=False)
        self.assertEqual(len(first(response)["trace"]["extras"]), 1)
        self.assertEqual(response["status"], "need_user_input")

    def test_llm_error_keeps_rule_result(self):
        class Broken:
            responses = None

        self.assertNotEqual(run([policy()], client=Broken(), mock=False)["status"], "failed")


class StatusTest(unittest.TestCase):
    def test_empty_policies(self):
        self.assertEqual(run([])["status"], "insufficient_results")

    def test_all_excluded(self):
        self.assertEqual(run([policy(region=["부산광역시"])])["status"], "insufficient_results")

    def test_bad_input_returns_failed(self):
        self.assertEqual(run([{"title": "policy_id 없음"}])["status"], "failed")


if __name__ == "__main__":
    unittest.main()
