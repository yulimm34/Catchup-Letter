"""케첩레터 데이터 형식 합의안(2026-11-10, 김예원)을 코드로 옮긴 파일.

팀 전원이 이 파일의 모델만 import해서 쓴다. 필드 설명은 합의안 문서를 기준으로 한다.
"""

from typing import Literal, Optional
from pydantic import BaseModel, Field

# ---------------------------------------------------------------
# 1. 정책 데이터
# ---------------------------------------------------------------

Category = Literal["일자리", "주거", "교육·직업·훈련", "금융·복지·문화", "참여·기타"]
Marital = Literal["무관", "미혼", "기혼"]
Employment = Literal["미취업", "재직", "자영업", "프리랜서", "창업", "기타", "무관"]
IncomeType = Literal["무관", "연소득", "중위소득", "기타"]
ApplyType = Literal["기간", "상시"]


class Income(BaseModel):
    text: str = ""                      # 소득 요건 원문 그대로
    type: Optional[IncomeType] = None   # 해석 어려우면 None
    value: Optional[int] = None         # 연소득: 만 원 / 중위소득: %


class PolicyDetails(BaseModel):
    상세내용: str = ""
    신청방법: str = ""
    제출서류: str = ""
    유의사항: str = ""
    문의처: str = ""


class Policy(BaseModel):
    policy_id: str                      # 온통청년: 원본 번호 / 은평구청: EP-001 / 테스트: TEST-
    title: str
    source: str                         # "온통청년" | "은평구청"
    source_url: str
    category: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    region: Optional[list[str]] = None  # ["서울특별시 은평구"], 전국이면 ["전국"]
    age_min: Optional[int] = None
    age_max: Optional[int] = None
    marital: Optional[Marital] = None
    employment: Optional[list[str]] = None
    income: Income = Field(default_factory=Income)
    apply_type: Optional[ApplyType] = None
    apply_start: Optional[str] = None   # YYYY-MM-DD
    apply_end: Optional[str] = None
    details: PolicyDetails = Field(default_factory=PolicyDetails)
    raw_text: str = ""
    missing_fields: list[str] = Field(default_factory=list)
    summary: Optional[str] = None       # 요약 에이전트가 채움 (수집 단계에서는 None)
    collected_at: str = ""              # YYYY-MM-DD


# ---------------------------------------------------------------
# 2. 사용자 프로필
# ---------------------------------------------------------------

class UserIncome(BaseModel):
    annual: Optional[int] = None            # 본인 연소득 (만 원)
    household_annual: Optional[int] = None  # 가구 연소득 (만 원), 미입력 None


class UserProfile(BaseModel):
    user_id: str
    region: str                         # 정책 region과 같은 표기
    birth_date: str                     # YYYY-MM-DD (나이는 저장하지 않고 계산)
    marital: Literal["미혼", "기혼"]
    employment: str                     # 정책 employment 허용 값 중 하나 (무관 제외)
    education: str = ""
    income: UserIncome = Field(default_factory=UserIncome)
    household_size: Optional[int] = None
    interest_category: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    extra_info: dict = Field(default_factory=dict)  # 되묻기로 받은 추가 정보


# ---------------------------------------------------------------
# 3. 에이전트 응답 (모든 에이전트 공통 바깥 틀)
# ---------------------------------------------------------------

Status = Literal["success", "insufficient_results", "need_user_input", "failed"]

Judgement = Literal["충족", "미충족", "확인필요"]


class MatchResult(BaseModel):
    policy_id: str
    judgement: Judgement
    reasons: list[str] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)


class AgentResponse(BaseModel):
    agent: str                          # "collect" | "matching" | "summary" | "mail"
    status: Status
    data: dict = Field(default_factory=dict)
    message: str = ""
    searched_sources: list[str] = Field(default_factory=list)
