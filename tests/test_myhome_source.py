"""마이홈포털 모집공고(고양시 공공임대) 수집 테스트 — 실제 API 를 부르지 않음

  python -X utf8 -m unittest tests.test_myhome_source -v
"""

import os

os.environ["STORE_BACKEND"] = "file"
import tempfile
import unittest

from src.agents_gayeong import eunpyeong_source, myhome_source, policy_store, refresh, welfare_source, youth_source


def row(pid, sn, name, sgg="", supply="매입임대", begin="20261201", end="20261210", place=""):
    return {"pblancId": pid, "houseSn": sn, "sttusNm": "일반공고", "pblancNm": name, "suplyInsttNm": "LH",
            "houseTyNm": "아파트", "suplyTyNm": supply, "rcritPblancDe": "20261120", "przwnerPresnatnDe": "20261231",
            "refrnc": "LH 콜센터 1600-1004", "pcUrl": f"https://www.myhome.go.kr/x?pblancId={pid}", "hsmpNm": place,
            "brtcNm": "경기도", "signguNm": sgg, "fullAdres": "", "rentGtn": "10000000", "mtRntchrg": "200000",
            "beginDe": begin, "endDe": end}


ROWS = [row("1", 1, "고양시지역 행복주택 입주자 모집", "고양시 덕양구", "행복주택", place="고양삼송1단지"),
        row("1", 2, "고양시지역 행복주택 입주자 모집", "고양시 일산동구", "행복주택", place="고양식사2단지"),
        row("2", 1, "[경기북부] 2026년 3차 신혼·신생아 매입임대Ⅰ예비입주자 모집 공고"),
        row("3", 1, "[경기남부] 2026년 청년 매입임대 입주자 모집"),
        row("4", 1, "수원시지역 행복주택 입주자 모집", "수원시 권선구", "행복주택"),
        row("5", 1, "2026년 경기도 전세임대 입주자 모집", supply="전세임대"),
        row("6", 1, "고양시지역 영구임대 모집", "고양시 덕양구", "영구임대", begin="20250101", end="20250110")]


def fake_fetch(params):
    return {"response": {"header": {"resultCode": "00"}, "body": {"totalCount": len(ROWS), "item": ROWS}}}


class MyhomeSourceTest(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("MYHOME_SGG")
        os.environ["MYHOME_SGG"] = "고양시"

    def tearDown(self):
        os.environ.pop("MYHOME_SGG", None) if self.old is None else os.environ.__setitem__("MYHOME_SGG", self.old)

    def test_goyang_north_and_whole_province_only(self):
        policies, complete, _ = myhome_source.fetch_policies(fetch=fake_fetch)
        self.assertTrue(complete)
        ids = sorted(p["policy_id"] for p in policies)
        self.assertEqual(ids, ["MH-1", "MH-2", "MH-5", "MH-6"])              # 남부·수원 제외
        by = {p["policy_id"]: p for p in policies}
        self.assertEqual(by["MH-1"]["region"], ["경기도 고양시"])            # 단지 두 줄 → 공고 1건
        self.assertIn("경기도 고양시", by["MH-2"]["region"])                 # 경기북부에 고양시 포함
        self.assertEqual(by["MH-5"]["region"], ["경기도"])                   # 도 전체
        self.assertEqual((by["MH-1"]["apply_start"], by["MH-1"]["apply_end"]), ("2026-12-01", "2026-12-10"))
        self.assertIn("신혼부부", by["MH-2"]["keywords"])
        self.assertIn("고양삼송1단지", by["MH-1"]["raw_text"])

    def test_nodata_is_empty_but_complete(self):
        nodata = lambda params: {"response": {"header": {"resultCode": "03", "resultMsg": "NODATA_ERROR"}}}
        policies, complete, _ = myhome_source.fetch_policies(fetch=nodata)
        self.assertEqual((policies, complete), ([], True))

    def test_error_is_not_complete(self):
        error = lambda params: {"OpenAPI_ServiceResponse": {"cmmMsgHeader": {"errMsg": "SERVICE_KEY_IS_NOT_REGISTERED_ERROR"}}}
        _, complete, reason = myhome_source.fetch_policies(fetch=error)
        self.assertFalse(complete)
        self.assertIn("SERVICE_KEY", reason)


class RefreshWithMyhomeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (policy_store.STORE_PATH, youth_source.fetch_all, eunpyeong_source.EUNPYEONG_PAGES,
                    welfare_source.enabled, myhome_source.enabled, myhome_source.get)
        policy_store.STORE_PATH = os.path.join(self.tmp.name, "store.json")
        youth_source.fetch_all = lambda *a, **k: ([], True, "")
        eunpyeong_source.EUNPYEONG_PAGES = []
        if hasattr(eunpyeong_source, "EUNPYEONG_SEED_KEYS"):
            self.old_seed = eunpyeong_source.EUNPYEONG_SEED_KEYS
            eunpyeong_source.EUNPYEONG_SEED_KEYS = []
        welfare_source.enabled = lambda: False
        myhome_source.enabled = lambda: True
        myhome_source.get = fake_fetch

    def tearDown(self):
        (policy_store.STORE_PATH, youth_source.fetch_all, eunpyeong_source.EUNPYEONG_PAGES,
         welfare_source.enabled, myhome_source.enabled, myhome_source.get) = self.old
        if hasattr(self, "old_seed"):
            eunpyeong_source.EUNPYEONG_SEED_KEYS = self.old_seed
        self.tmp.cleanup()

    def test_saved_without_llm_and_last_year_dropped(self):
        result = refresh.refresh(fetch_youth=True)
        ids = {p["policy_id"] for p in policy_store.load_policies()}
        self.assertEqual(ids, {"MH-1", "MH-2", "MH-5"})                      # MH-6 은 2025년 공고라 제외
        self.assertTrue(result["data"]["sources"][myhome_source.SOURCE_NAME]["replaced"])

    def test_failure_keeps_yesterday(self):
        refresh.refresh(fetch_youth=True)
        myhome_source.get = lambda params: {"OpenAPI_ServiceResponse": {"cmmMsgHeader": {"errMsg": "LIMITED"}}}
        result = refresh.refresh(fetch_youth=True)
        self.assertFalse(result["data"]["sources"][myhome_source.SOURCE_NAME]["replaced"])
        self.assertIn("MH-1", {p["policy_id"] for p in policy_store.load_policies()})


if __name__ == "__main__":
    unittest.main()
