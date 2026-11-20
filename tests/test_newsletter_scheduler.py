import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from scripts.newsletter_scheduler import due_for_delivery, _make_user

KST = ZoneInfo('Asia/Seoul')

class TestNewsletterScheduler(unittest.TestCase):
    def test_monthly_due(self):
        settings = {'email_enabled': True, 'frequency': 'monthly', 'delivery_time': '08:00'}
        self.assertTrue(due_for_delivery(settings, datetime(2026, 12, 1, 8, 0, tzinfo=KST)))
        self.assertFalse(due_for_delivery(settings, datetime(2026, 12, 15, 8, 0, tzinfo=KST)))
    def test_twice_monthly(self):
        settings = {'email_enabled': True, 'frequency': 'biweekly', 'delivery_time': '17:00'}
        self.assertTrue(due_for_delivery(settings, datetime(2026, 12, 15, 17, 0, tzinfo=KST)))
        self.assertFalse(due_for_delivery(settings, datetime(2026, 12, 16, 17, 0, tzinfo=KST)))
    def test_refusal(self):
        settings = {'email_enabled': False, 'frequency': 'monthly', 'delivery_time': '08:00'}
        self.assertFalse(due_for_delivery(settings, datetime(2026, 12, 1, 8, 0, tzinfo=KST)))
    def test_mapping(self):
        user = _make_user('uid','a@naver.com','회원',{'region':'서울','interests':['교육·자립훈련']})
        self.assertEqual(user['email'], 'a@naver.com')
        self.assertEqual(user['region'], '서울특별시')
        self.assertEqual(user['categories'], ['교육·직업·훈련'])
if __name__ == '__main__': unittest.main()
