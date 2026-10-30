# 💌 Catch-Up Letter

### AI 기반 맞춤형 청년정책 추천 및 소식지 서비스

Catch-Up Letter는 다양한 청년지원정책을 사용자의 조건에 맞춰 탐색하고, AI가 정책 정보를 요약하여 개인화된 소식지로 구성할 수 있도록 돕는 웹 서비스입니다.

## 프로젝트 소개

청년정책은 다양한 기관에서 제공되지만, 사용자가 자신의 조건에 맞는 정책을 직접 찾아 비교하기에는 어려움이 있습니다.

Catch-Up Letter는 정책 수집, 맞춤 추천, AI 요약, 요약 검증, 소식지 구성을 하나의 서비스로 연결하는 것을 목표로 합니다.

## 주요 기능

- **청년정책 수집:** 온통청년 API 연동 및 SQLite 데이터 저장
- **맞춤 정책 추천:** 사용자 연령, 거주 지역, 관심 분야에 따른 정책 검토
- **신청 기간 검토:** 등록된 신청 기간을 기준으로 모집 상태 구분
- **AI 정책 요약:** GPT-4o-mini 기반 정책 정보 요약
- **LangGraph Agent:** AI 요약 생성, 원문 대조 검증, 검증 피드백을 반영한 재작성
- **소식지 제작:** 정책 선택, 요약문 편집, 뉴스레터 미리보기 및 TXT 다운로드

## 기술 스택

| 영역 | 사용 기술 |
|---|---|
| Language | Python |
| Frontend | Streamlit |
| Database | SQLite |
| Data Processing | Pandas |
| External API | 온통청년 청년정책 API |
| AI | OpenAI GPT-4o-mini |
| AI Workflow | LangGraph |
| Testing | unittest |
| Version Control | Git, GitHub |

## 서비스 처리 흐름

```text
청년정책 API
    ↓
데이터 정제 및 SQLite 저장
    ↓
사용자 조건 기반 맞춤 추천
    ↓
AI 정책 요약
    ↓
LangGraph 검증 및 재작성
    ↓
사용자 소식지 편집
    ↓
소식지 미리보기
```

## 실행 방법

1. 저장소를 복제합니다.
2. Python 가상환경을 생성하고 활성화합니다.
3. `pip install -r requirements.txt`로 라이브러리를 설치합니다.
4. `.env.example`을 참고하여 `.env` 파일에 API 키를 설정합니다.
5. 정책 수집 스크립트를 실행하여 SQLite 데이터를 준비합니다.
6. `streamlit run app.py`로 웹앱을 실행합니다.

## 개발 진행 

- 프로젝트 초기 구성
- 청년정책 API 및 SQLite 연동
- 데이터 정규화 및 지역 코드 매핑
- 조건 기반 맞춤 추천
- GPT-4o-mini 정책 요약
- 소식지 편집 및 미리보기
- LangGraph 요약·검증 Agent 기본 구현
- 자동 검증 기능 통합 및 품질 평가
- 이메일 HTML 제작 및 사용자 승인
- 테스트 이메일 발송
- 서비스 배포

## 유의사항

본 서비스의 추천 결과는 최종 정책 신청 자격 판정이 아닙니다.

AI 요약은 공식 정책 자료를 바탕으로 생성한 초안이며, 신청 자격과 실제 접수 상태는 반드시 공식 운영기관의 공고를 통해 확인해야 합니다.

## 프로젝트 상태
현재까지 구현한 기능은 Streamlit 로컬 환경에서 테스트했습니다.