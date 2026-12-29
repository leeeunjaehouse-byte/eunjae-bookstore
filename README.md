# 이은재서점

독립서점과 해외 서점의 새 책을 매일 모아 보여 주는 사이트. https://book.lee-eunjae.com

## 매일 갱신

GitHub Actions(`.github/workflows/daily.yml`)가 매일 아침 07:47쯤 돌고, `data/`가 바뀌면 커밋한다. Vercel이 main의 커밋을 받아 사이트를 다시 올린다. 아이맥은 필요 없다.

손으로 돌리기: GitHub의 Actions 탭 → **매일 새 책 수집** → **Run workflow**

## 구조

- `index.html`: 화면
- `data/indie_books.*`: 국내 서점 7곳
- `data/overseas_books.*`: 해외 서점 7곳
- `crawler/indie_crawler.py`, `crawler/overseas_crawler.py`: 수집 코드. 서점 추가는 파일 위쪽 목록에서
- `crawler/store.py`: 저장과 실패 처리

## 수집이 안 될 때

- 한 서점이 비면 그 서점만 직전 목록을 유지하고, 데이터의 `stale`에 마지막으로 성공한 날을 적는다.
- 절반 넘게 비면 저장하지 않고 실행을 실패로 표시한다.
- 한 서점이 7일 넘게 비면 나머지는 저장하고 실행을 실패로 표시한다.
- 땡스북스는 GitHub 서버에 보안 확인 화면을 보여 줘서 2026-10-08 목록에 멈춰 있다.
