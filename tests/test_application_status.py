# 신청 기간 계산이 정확한지 자동화 테스트를 추가 파일

import unittest
from datetime import date

from src.application_status import review_application_status


class TestApplicationStatus(unittest.TestCase):

    def setUp(self):
        self.today = date(2026, 10, 30)

    def test_open(self):
        policy = {
            "application_period_text": "20261001 ~ 20261031"
        }

        result = review_application_status(policy, self.today)

        self.assertEqual(result["status"], "모집 중")

    def test_closed(self):
        policy = {
            "application_period_text": "20260304 ~ 20260331"
        }

        result = review_application_status(policy, self.today)

        self.assertEqual(result["status"], "모집 종료")

    def test_upcoming(self):
        policy = {
            "application_period_text": "20261101 ~ 20261130"
        }

        result = review_application_status(policy, self.today)

        self.assertEqual(result["status"], "모집 예정")

    def test_missing_period(self):
        policy = {
            "application_period_text": None,
            "application_period_code": "0057002",
        }

        result = review_application_status(policy, self.today)

        self.assertEqual(result["status"], "확인 필요")

    def test_invalid_date(self):
        policy = {
            "application_period_text": "20260230 ~ 20260331"
        }

        result = review_application_status(policy, self.today)

        self.assertEqual(result["status"], "확인 필요")

    def test_reversed_dates(self):
        policy = {
            "application_period_text": "20261130 ~ 20261101"
        }

        result = review_application_status(policy, self.today)

        self.assertEqual(result["status"], "확인 필요")


if __name__ == "__main__":
    unittest.main()
