import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from scripts.newsletter_scheduler import due_for_delivery, _make_user, scheduled_slot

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
    def test_delayed_github_run(self):
        late = datetime(2026, 12, 1, 8, 17, tzinfo=KST)
        slot = scheduled_slot(late)
        self.assertEqual(slot.strftime("%Y-%m-%d %H:%M"), "2026-12-01 08:00")
        self.assertTrue(due_for_delivery({'email_enabled': True, 'frequency': 'monthly', 'delivery_time': '08:00'}, slot))

    def test_reject_too_late(self):
        with self.assertRaises(RuntimeError):
            scheduled_slot(datetime(2026, 12, 1, 8, 30, tzinfo=KST))

    def test_reject_wrong_date(self):
        with self.assertRaises(RuntimeError):
            scheduled_slot(datetime(2026, 12, 2, 8, 5, tzinfo=KST))

    def test_mapping(self):
        user = _make_user('uid','a@naver.com','회원',{'region':'서울','interests':['교육·자립훈련']})
        self.assertEqual(user['email'], 'a@naver.com')
        self.assertEqual(user['region'], '서울특별시')
        self.assertEqual(user['categories'], ['교육·직업·훈련'])

    def test_check_agent_no_eligible_no_writes(self):
        from unittest.mock import patch, MagicMock
        from scripts.newsletter_scheduler import check_agent_data
        moment = datetime(2026, 12, 1, 8, 0, tzinfo=KST)
        with patch("scripts.newsletter_scheduler.load_opted_in_settings", return_value=[]):
            output = check_agent_data(moment, client=MagicMock())
        self.assertEqual(output["checked"], 0)
        self.assertEqual(output["failed"], 0)

    def test_check_agent_reject_limit_zero(self):
        from scripts.newsletter_scheduler import check_agent_data
        with self.assertRaises(ValueError):
            check_agent_data(datetime(2026, 12, 1, 8, 0, tzinfo=KST), limit=0)

if __name__ == '__main__': unittest.main()

class TestSingleUserSendSafety(unittest.TestCase):
    def test_test_send_requires_valid_uuid(self):
        from scripts.newsletter_scheduler import test_send_one_user
        with self.assertRaises(ValueError):
            test_send_one_user('not-a-uuid')

    def test_test_send_refusal_does_not_send(self):
        from unittest.mock import patch, MagicMock
        from scripts.newsletter_scheduler import test_send_one_user
        uid = 'a530c2a5-8c3a-4fc1-87e3-f2dfa49384f1'
        with patch('scripts.newsletter_scheduler._one', return_value={'email_enabled': False}), \
             patch('scripts.newsletter_scheduler._send_one') as send:
            with self.assertRaises(PermissionError):
                test_send_one_user(uid, client=MagicMock())
            send.assert_not_called()

    def test_test_send_does_not_use_scheduled_slot(self):
        from unittest.mock import patch, MagicMock
        from scripts.newsletter_scheduler import test_send_one_user
        uid = 'a530c2a5-8c3a-4fc1-87e3-f2dfa49384f1'
        when = datetime(2026, 11, 16, 12, 45, 5, tzinfo=KST)
        with patch('scripts.newsletter_scheduler._one', return_value={'email_enabled': True}), \
             patch('scripts.newsletter_scheduler.datetime') as fake_dt, \
             patch('scripts.newsletter_scheduler._load_policies_admin', return_value=[{'policy_id':'P','title':'T'}]), \
             patch('scripts.newsletter_scheduler._send_one', return_value='sent') as send, \
             patch.dict('os.environ', {'OPENAI_API_KEY':'test', 'MAIL_ADDRESS':'x@gmail.com', 'MAIL_APP_PASSWORD':'xxxx'}):
            fake_dt.now.return_value = when
            result = test_send_one_user(uid, client=MagicMock())
            self.assertEqual(result, 'sent')
            self.assertTrue(send.call_args.kwargs['test_mode'])

    def test_test_history_excluded(self):
        from unittest.mock import patch, MagicMock
        from scripts.newsletter_scheduler import _sent_log_for_user
        with patch('scripts.newsletter_scheduler._pages', return_value=[
            {'policy_ids':['T'], 'error_message':'TEST_SEND'},
            {'policy_ids':['R'], 'error_message':None},
        ]):
            history = _sent_log_for_user(MagicMock(), 'u')
        self.assertEqual([x['policy_id'] for x in history['u']], ['R'])
