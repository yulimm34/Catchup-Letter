"""소식지 추천 후보 점검 (읽기 전용: 메일·DB 쓰기·LLM 호출 없음)

실제 Supabase 정책 저장소에서
  1) 이 회원의 AI 추천 후보가 어떤 순서로 정렬되는지 (상위 15건)
  2) 찾고 싶은 단어(예: 신혼, 전세)가 들어간 정책이 저장소에 있는지, 있다면 왜 빠지는지
를 보여 준다.

실행 (프로젝트 최상위 폴더):
  python -X utf8 -m scripts.check_newsletter_candidates --user-id 회원UUID
  python -X utf8 -m scripts.check_newsletter_candidates --user-id 회원UUID --find 신혼 전세 버팀목
"""

import argparse

from scripts.newsletter_scheduler import (
    _auth_user, _load_policies_admin, _make_user, _one, _pages, connect_admin,
)
from src.agents_mail import mail_agent as mail
from src.agents_matching import matching_agent as matching


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--find", nargs="*", default=["신혼", "전세", "버팀목"])
    args = parser.parse_args()

    client = connect_admin()
    email, name = _auth_user(client, args.user_id)
    pref = _one(client, "user_policy_preferences", args.user_id)
    user = _make_user(args.user_id, email, name, pref)
    saved = _pages(client, "saved_policies", "user_id,policy_id", user_id=args.user_id)
    scraps = [str(r["policy_id"]) for r in saved if r.get("policy_id")]
    policies = _load_policies_admin(client)
    base = matching.get_base_date()
    by_id = {p["policy_id"]: p for p in policies}

    print(f"회원: {name} / 정책 저장소 {len(policies)}건 / 스크랩 {len(scraps)}건 / 기준일 {base}")
    print("빠진 나의 조건:", mail.missing_conditions(user) or "없음")
    words = mail.situation_words(user)
    print("내 상황 단어:", ", ".join(words) or "없음")

    scrap_pool, ai_ranked = mail.collect_candidates(user, scraps, policies, set(), base)
    print("\n[스크랩] " + (", ".join(p.get("title") or "" for p in scrap_pool) or "없음"))
    print("\n[AI 추천 후보 상위 15건] (분야 / 상황 단어 수 / 다른 대상 전용 / 다른 시군 전용 / 기관 사업)")
    for n, policy in enumerate(ai_ranked[:15], start=1):
        print(f"{n:2}. {policy.get('title')} / {(policy.get('category') or ['-'])[0]}"
              f" / {mail.situation_match(words, policy)}"
              f" / {mail.other_target_group(user, policy) or '-'}"
              f" / {'예' if mail.narrower_region(user, policy) else '-'}"
              f" / {'예' if mail.institution_project(policy) else '-'}")

    fast = matching.match(mail.match_conditions(user), policies, mode="fast", base_date=base,
                          include_excluded=True)
    judged = {r["policy_id"]: r for r in fast["data"]["results"]}
    print(f"\n[찾는 단어: {', '.join(args.find)}] 저장소에 있는 정책과 판정")
    found = [p for p in policies if any(w in mail._policy_text(p) for w in args.find)]
    if not found:
        print("  저장소에 해당 단어가 들어간 정책이 없습니다. (수집 단계에서 빠졌을 수 있음)")
    for policy in found[:30]:
        r = judged.get(policy["policy_id"])
        if r is None:
            state = "판정 없음"
        else:
            state = f"{r['judgement']} · {r['apply_status']}"
            if r["judgement"] != matching.J_OK:
                state += " · " + " / ".join(r["reasons"][:2])
        print(f"  - {policy.get('title')} ({(policy.get('category') or ['-'])[0]}): {state}")


if __name__ == "__main__":
    main()
