"""지자체 복지서비스(경기도·고양시 주거) 수집 테스트 — 실제 API·LLM 을 부르지 않음

  python -X utf8 -m unittest tests.test_welfare_source -v
"""

import os

os.environ["STORE_BACKEND"] = "file"
import json
import tempfile
import unittest
from types import SimpleNamespace as NS

from src.agents_gayeong import eunpyeong_source, policy_store, refresh, welfare_source, youth_source

LIST_XML = """<?xml version="1.0" encoding="UTF-8"?>
<wantedList><totalCount>5</totalCount><pageNo>1</pageNo><numOfRows>100</numOfRows><resultCode>0</resultCode>
<servList><servId>WLF001</servId><servNm>고양시 청년 월세 지원</servNm><ctpvNm>경기도</ctpvNm><sggNm>고양시</sggNm>
 <intrsThemaNmArray>주거</intrsThemaNmArray><bizChrDeptNm>고양시 청년정책과</bizChrDeptNm></servList>
<servList><servId>WLF002</servId><servNm>경기도 신혼부부 전세자금 이자 지원</servNm><ctpvNm>경기도</ctpvNm><sggNm></sggNm>
 <intrsThemaNmArray>주거,임신·출산</intrsThemaNmArray></servList>
<servList><servId>WLF003</servId><servNm>수원시 청년 월세 지원</servNm><ctpvNm>경기도</ctpvNm><sggNm>수원시</sggNm>
 <intrsThemaNmArray>주거</intrsThemaNmArray></servList>
<servList><servId>WLF004</servId><servNm>고양시 청년 취업 상담</servNm><ctpvNm>경기도</ctpvNm><sggNm>고양시</sggNm>
 <intrsThemaNmArray>일자리</intrsThemaNmArray></servList>
<servList><servId>WLF005</servId><servNm>장애인직업재활시설 근로보조수당 지원</servNm><ctpvNm>경기도</ctpvNm><sggNm>고양시</sggNm>
 <intrsThemaNmArray>주거,일자리</intrsThemaNmArray></servList>
</wantedList>"""

DETAIL_XML = """<?xml version="1.0" encoding="UTF-8"?>
<wantedDtl><resultCode>0</resultCode><servId>{sid}</servId><servNm>{name}</servNm>
<sprtTrgtCn>고양시에 거주하는 만 19~39세 무주택 청년</sprtTrgtCn><alwServCn>월 최대 20만원, 최대 12개월</alwServCn>
<aplyMtdCn>고양시청 누리집 온라인 신청</aplyMtdCn><enfcBgngYmd>20260301</enfcBgngYmd><enfcEndYmd>20261231</enfcEndYmd></wantedDtl>"""

FIELDS = {"title": "청년 월세 지원", "keywords": ["월세", "주거"], "age_min": 19, "age_max": 39, "region": ["고양시"],
          "marital": "무관", "employment": ["무관"], "income": {"text": "", "type": "무관", "value": None},
          "apply_type": "기간", "apply_start": None, "apply_end": None,
          "details": {"상세내용": "월 최대 20만원", "신청방법": "온라인 신청"}}


class FakeLLM:
    def __init__(self):
        self.calls = 0
        self.responses = NS(create=self.create)

    def create(self, **kwargs):
        self.calls += 1
        return NS(output_text=json.dumps(FIELDS, ensure_ascii=False))


def fake_get(url, params, session=None):
    if url == welfare_source.LIST_URL:
        return LIST_XML
    names = {"WLF001": "고양시 청년 월세 지원", "WLF002": "경기도 신혼부부 전세자금 이자 지원", "WLF003": "수원시 청년 월세 지원"}
    return DETAIL_XML.format(sid=params["servId"], name=names.get(params["servId"], ""))


class WelfareSourceTest(unittest.TestCase):
    def setUp(self):
        self.env = {k: os.environ.get(k) for k in ("WELFARE_AREAS",)}
        os.environ["WELFARE_AREAS"] = "경기도"

    def tearDown(self):
        for key, value in self.env.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)

    def test_list_keeps_all_gyeonggi_housing_with_priority(self):
        items, complete, _ = welfare_source.fetch_list(fetch=fake_get, delay=0)
        self.assertTrue(complete)
        self.assertEqual([i["servId"] for i in items], ["WLF002", "WLF001", "WLF003"])  # 도 단위 → 고양시 → 수원시, 일자리 제외

    def test_goyang_only_setting(self):
        os.environ["WELFARE_AREAS"] = "경기도:고양시"
        items, _, _ = welfare_source.fetch_list(fetch=fake_get, delay=0)
        self.assertEqual(sorted(i["servId"] for i in items), ["WLF001", "WLF002"])      # 수원시 제외

    def test_api_error_is_not_complete(self):
        error = "<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</errMsg></cmmMsgHeader></OpenAPI_ServiceResponse>"
        items, complete, reason = welfare_source.fetch_list(fetch=lambda *a, **k: error, delay=0)
        self.assertFalse(complete)
        self.assertIn("SERVICE_KEY_IS_NOT_REGISTERED_ERROR", reason)

    def test_to_common(self):
        item = {"servId": "WLF001", "servNm": "고양시 청년 월세 지원", "ctpvNm": "경기도", "sggNm": "고양시",
                "bizChrDeptNm": "고양시 청년정책과", "enfcBgngYmd": "20260301", "enfcEndYmd": "20261231"}
        raw = welfare_source.detail_text(item, welfare_source.fetch_detail("WLF001", fetch=fake_get))
        policy = welfare_source.to_common(item, raw, FIELDS)
        self.assertEqual(policy["policy_id"], "WF-WLF001")
        self.assertEqual(policy["category"], ["주거"])
        self.assertEqual(policy["region"], ["경기도 고양시"])
        self.assertEqual((policy["apply_start"], policy["apply_end"]), ("2026-03-01", "2026-12-31"))
        self.assertEqual(policy["details"]["문의처"], "고양시 청년정책과")
        self.assertIn("지원대상: 고양시에 거주하는", raw)

    def test_closed_in_name(self):
        item = {"servId": "WLF00004692", "servNm": "청년 주거금융지원(고양 청년둥지론) - 신청 마감",
                "ctpvNm": "경기도", "sggNm": "고양시"}
        policy = welfare_source.to_common(item, "원문", {**FIELDS, "apply_type": "기간"})
        self.assertEqual(policy["title"], "청년 주거금융지원(고양 청년둥지론)")
        self.assertEqual(policy["apply_type"], "마감")

    def test_disabled_in_file_mode(self):
        self.assertFalse(welfare_source.enabled())          # 테스트(파일 모드)에서는 실제 API 를 부르지 않음


class RefreshWithWelfareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (policy_store.STORE_PATH, youth_source.fetch_all, eunpyeong_source.EUNPYEONG_PAGES,
                    welfare_source.get, welfare_source.enabled)
        policy_store.STORE_PATH = os.path.join(self.tmp.name, "store.json")
        youth_source.fetch_all = lambda *a, **k: ([], True, "")
        eunpyeong_source.EUNPYEONG_PAGES = []
        if hasattr(eunpyeong_source, "EUNPYEONG_SEED_KEYS"):
            self.old_seed = eunpyeong_source.EUNPYEONG_SEED_KEYS
            eunpyeong_source.EUNPYEONG_SEED_KEYS = []
        welfare_source.get = fake_get
        welfare_source.enabled = lambda: True
        os.environ["WELFARE_AREAS"] = "경기도"

    def tearDown(self):
        (policy_store.STORE_PATH, youth_source.fetch_all, eunpyeong_source.EUNPYEONG_PAGES,
         welfare_source.get, welfare_source.enabled) = self.old
        if hasattr(self, "old_seed"):
            eunpyeong_source.EUNPYEONG_SEED_KEYS = self.old_seed
        os.environ.pop("WELFARE_AREAS", None)
        self.tmp.cleanup()

    def test_saved_and_reused_next_day(self):
        llm = FakeLLM()
        result = refresh.refresh(client=llm, fetch_youth=True)
        saved = {p["policy_id"]: p for p in policy_store.load_policies()}
        self.assertIn("WF-WLF001", saved)
        self.assertEqual(saved["WF-WLF001"]["region"], ["경기도 고양시"])
        self.assertIn(welfare_source.SOURCE_NAME, result["data"]["sources"])
        self.assertEqual(llm.calls, 3)                                 # 경기도 전체 주거 3건

        llm2 = FakeLLM()
        refresh.refresh(client=llm2, fetch_youth=True)                # 본문이 같으면 LLM 다시 안 부름
        self.assertEqual(llm2.calls, 0)
        self.assertIn("WF-WLF002", {p["policy_id"] for p in policy_store.load_policies()})

    def test_list_failure_keeps_yesterday(self):
        refresh.refresh(client=FakeLLM(), fetch_youth=True)
        welfare_source.get = lambda *a, **k: "<x><errMsg>LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR</errMsg></x>"
        result = refresh.refresh(client=FakeLLM(), fetch_youth=True)
        self.assertFalse(result["data"]["sources"][welfare_source.SOURCE_NAME]["replaced"])
        self.assertIn("WF-WLF001", {p["policy_id"] for p in policy_store.load_policies()})


if __name__ == "__main__":
    unittest.main()
