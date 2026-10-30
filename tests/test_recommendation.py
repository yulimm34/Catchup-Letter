# 추천 엔진은 실제 DB 데이터와 별도로, 예상한 조건에서 정확하게 작동하는지 테스트

"""
Catch-Up Letter - 추천 엔진 단위 테스트

검증 항목:
1. 모든 조건이 일치하는 경우
2. 나이 조건이 불일치하는 경우
3. 지역 조건이 불일치하는 경우
4. 연령 정보가 없는 경우
5. 지역 코드가 확인되지 않은 경우
6. 복수 지역 코드에 사용자 지역이 포함된 경우
7. 복수 지역 코드 중 미확인 코드가 포함된 경우

실제 DB나 API를 호출하지 않고
테스트용 지역 코드 매핑만 사용한다.
"""

import unittest
from unittest.mock import patch

from src.recommendation_engine import review_policy


# 테스트 전용 지역 코드
# 실제 온통청년 공식 코드표가 아님
TEST_REGION_MAP = {
    "TEST_SEOUL": "서울",
    "TEST_BUSAN": "부산",
    "TEST_GYEONGGI": "경기",
}


class TestRecommendation(unittest.TestCase):

    def setUp(self):
        # 각 테스트에서 사용할 기본 정책
        self.policy = {
            "policy_id": "TEST001",
            "policy_name": "테스트 정책",
            "region": "TEST_SEOUL",
            "min_age": 19,
            "max_age": 34,
            "category": "일자리",
            "category_detail": "취업",
        }

        # 실제 region_code_map.json 파일을 수정하지 않고
        # 함수 반환값만 임시로 교체한다.
        patcher = patch(
            "src.region_mapping.load_region_map",
            return_value=TEST_REGION_MAP,
        )

        patcher.start()
        self.addCleanup(patcher.stop)

    def test_all_match(self):
        """지역·연령·분야가 모두 일치하면 조건 일치"""

        result = review_policy(
            self.policy, "서울", 26, "일자리"
        )

        self.assertEqual(
            result["추천 상태"],
            "조건 일치",
        )

    def test_age_mismatch(self):
        """나이가 정책 범위를 벗어나면 조건 불일치"""

        result = review_policy(
            self.policy, "서울", 40, "일자리"
        )

        self.assertEqual(
            result["추천 상태"],
            "조건 불일치",
        )

    def test_region_mismatch(self):
        """검증된 지역 코드가 다른 지역이면 조건 불일치"""

        result = review_policy(
            self.policy, "부산", 26, "일자리"
        )

        self.assertEqual(
            result["추천 상태"],
            "조건 불일치",
        )

    def test_missing_age(self):
        """연령 정보가 없으면 추가 확인 필요"""

        policy = {
            **self.policy,
            "min_age": None,
        }

        result = review_policy(
            policy, "서울", 26, "일자리"
        )

        self.assertEqual(
            result["추천 상태"],
            "추가 확인 필요",
        )

    def test_unknown_region_code(self):
        """매핑되지 않은 지역 코드는 미확인"""

        policy = {
            **self.policy,
            "region": "UNKNOWN_CODE",
        }

        result = review_policy(
            policy, "서울", 26, "일자리"
        )

        self.assertEqual(result["지역 검토"], "미확인")
        self.assertEqual(
            result["추천 상태"],
            "추가 확인 필요",
        )

    def test_multiple_region_codes(self):
        """복수 지역 중 사용자 지역이 포함되면 일치"""

        policy = {
            **self.policy,
            "region": "TEST_BUSAN,TEST_SEOUL",
        }

        result = review_policy(
            policy, "서울", 26, "일자리"
        )

        self.assertEqual(result["지역 검토"], "일치")
        self.assertEqual(
            result["추천 상태"],
            "조건 일치",
        )

    def test_partially_unknown_region(self):
        """미확인 지역 코드가 있으면 불일치로 확정하지 않음"""

        policy = {
            **self.policy,
            "region": "TEST_BUSAN,UNKNOWN_CODE",
        }

        result = review_policy(
            policy, "서울", 26, "일자리"
        )

        self.assertEqual(result["지역 검토"], "미확인")
        self.assertEqual(
            result["추천 상태"],
            "추가 확인 필요",
        )


if __name__ == "__main__":
    unittest.main()
