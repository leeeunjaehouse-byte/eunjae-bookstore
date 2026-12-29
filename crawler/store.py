"""수집 결과를 안전하게 저장한다.

- 어떤 서점이 0권이면(접속 실패·차단) 그 서점만 직전 목록을 그대로 둔다.
- 절반 넘게 실패하면 파일을 건드리지 않고 실패로 끝낸다 → 사이트는 마지막 정상 상태 유지.
- 한 서점이 STALE_LIMIT_DAYS 넘게 계속 비면, 나머지는 저장하되 실행을 실패로 표시한다.
"""

import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
KST = timezone(timedelta(hours=9))
STALE_LIMIT_DAYS = 7
# 땡스북스 홈페이지는 GitHub 서버를 막아 이 날짜에 멈췄다. 인스타그램 연결 전까지는 실패 알림을 내지 않고,
# 한 번이라도 연결되면 날짜가 달라져 다른 서점처럼 알림이 켜진다.
THANKSBOOKS_FROZEN = "2026-10-08"


def load_previous(name):
    path = DATA_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def merge(expected, books, previous, today):
    """expected: [(서점, 섹션)] 화면 순서. (합친 목록, {서점/섹션: 마지막으로 성공한 날}) 을 돌려준다."""
    prev_stale = previous.get("stale", {})
    merged, stale = [], {}
    for key in expected:
        fresh = [b for b in books if (b["store"], b["section"]) == key]
        if not fresh:
            label = "/".join(key)
            stale[label] = prev_stale.get(label) or previous.get("today") or today
            fresh = [
                b for b in previous.get("books", []) if (b["store"], b["section"]) == key
            ]
        merged.extend(fresh)
    return merged, stale


def save(name, js_var, expected, books, errors, extra):
    now = datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    previous = load_previous(name)
    merged, stale = merge(expected, books, previous, today)

    old = {(b["store"], b["title"]) for b in previous.get("books", [])}
    new = [b for b in merged if (b["store"], b["title"]) not in old]
    lines = [f"### {name}", f"총 {len(merged)}권, 새 책 {len(new)}권, 실패 {len(stale)}/{len(expected)}곳"]
    lines += [f"- 새 책: {b['store']} · {b['title']}" for b in new]
    lines += [f"- ⚠️ {label}: {since} 이후 수집 안 됨, 직전 목록 유지" for label, since in stale.items()]
    lines += [f"- 오류: {e}" for e in errors]
    no_cover = [b for b in merged if not b.get("cover")]
    if no_cover:
        lines.append(f"- 표지 없음 {len(no_cover)}권")
    report = "\n".join(lines) + "\n"
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report)

    if len(stale) * 2 > len(expected):
        print(f"::error::{name}: 절반 넘게 수집 실패 — 저장하지 않음")
        sys.exit(1)

    payload = {
        "updated_at": now.isoformat(),
        "today": today,
        "books": merged,
        "errors": errors,
        "total": len(merged),
        **extra,
        "stale": stale,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    (DATA_DIR / f"{name}.json").write_text(text, encoding="utf-8")
    (DATA_DIR / f"{name}.js").write_text(f"window.{js_var} = {text};\n", encoding="utf-8")


def check_stale(name):
    """저장·커밋이 끝난 뒤 부른다. 오래 빈 서점이 있으면 실행을 실패로 표시."""
    data = load_previous(name)
    today = date.fromisoformat(data["today"])
    bad = [
        label
        for label, since in data.get("stale", {}).items()
        if not (label.startswith("땡스북스/") and since == THANKSBOOKS_FROZEN)
        and (today - date.fromisoformat(since)).days >= STALE_LIMIT_DAYS
    ]
    for label in bad:
        print(f"::error::{label}: {STALE_LIMIT_DAYS}일 넘게 수집 안 됨 — 서점 사이트가 바뀌었는지 확인")
    return not bad


if __name__ == "__main__":
    ok = [check_stale(n) for n in ("indie_books", "overseas_books")]
    sys.exit(0 if all(ok) else 1)
