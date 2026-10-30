# 자동화 테스트 추가
import json
import unittest
from unittest.mock import Mock

from src.policy_summarizer import (
    build_summary_input,
    summarize_policy,
)


class TestPolicySummarizer(unittest.TestCase):

    def setUp(self):
        self.policy = {
            "policy_id": "TEST001",
            "policy_name": "테스트 청년정책",
            "category": "일자리",
            "category_detail": "취업",
            "support_content": "취업 교육 지원",
            "eligibility_text": "19세 이상 34세 이하",
            "application_period_text": "20261101 ~ 20261130",
            "source_url": "https://example.com/policy",
        }

    def test_input_fields(self):
        data = build_summary_input(self.policy)

        self.assertEqual(
            data["policy_name"], "테스트 청년정책"
        )
        self.assertEqual(
            data["support_content"], "취업 교육 지원"
        )
        self.assertNotIn("source_url", data)

    def test_missing_name(self):
        policy = {
            **self.policy,
            "policy_name": "",
        }

        with self.assertRaises(ValueError):
            summarize_policy(policy, client=Mock())

    def test_missing_content(self):
        policy = {
            **self.policy,
            "support_content": "",
            "eligibility_text": "",
        }

        with self.assertRaises(ValueError):
            summarize_policy(policy, client=Mock())

    def test_structured_output(self):
        fake = Mock()

        fake.responses.create.return_value.status = "completed"

        fake.responses.create.return_value.output_text = (
            json.dumps({
                "summary": "청년 대상 취업 교육 정책",
                "benefit_summary": "취업 교육 지원",
                "eligibility_summary": "19~34세",
                "cautions": "공식 공고 확인 필요",
            }, ensure_ascii=False)
        )

        result = summarize_policy(
            self.policy,
            client=fake,
        )

        self.assertEqual(
            result["summary"],
            "청년 대상 취업 교육 정책",
        )

        # 출처 URL은 AI가 만든 값이 아니라
        # DB 원본을 그대로 사용해야 한다.
        self.assertEqual(
            result["source_url"],
            "https://example.com/policy",
        )

        fake.responses.create.assert_called_once()


if __name__ == "__main__":
    unittest.main()
