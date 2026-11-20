'''
update_bookmark.py 에서 스크랩하는거 성공했는데 자꾸 툴팁이 떠서 그거 없앨 수 있는 코드 구현한 파일임
'''
from pathlib import Path

# 기존 정책 검색 페이지
target = Path("pages/2_맞춤정책추천.py")

if not target.exists():
    raise FileNotFoundError(
        "정책 검색 페이지 파일을 찾을 수 없습니다."
    )

code = target.read_text(encoding="utf-8")

# 북마크 버튼에만 존재하는 툴팁 설정
old = '''                        help=(
                            "스크랩 해제" if is_saved
                            else "정책 스크랩"
                        ),
'''

if old not in code:
    print("북마크 툴팁 설정이 없거나 이미 제거되었습니다.")

else:
    updated = code.replace(old, "", 1)

    # 파일 저장 전 Python 문법 검사
    compile(updated, str(target), "exec")

    # 수정된 코드 저장
    target.write_text(
        updated,
        encoding="utf-8"
    )