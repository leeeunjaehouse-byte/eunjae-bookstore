"""땡스북스 인스타그램 공개 글에서 책을 뽑는다.

Instagram 공식 API(Business Discovery)로 @thanksbooks 의 최근 글을 읽는다.
키는 GitHub Secrets 의 IG_TOKEN 하나면 되고, 코드·로그·데이터에는 남기지 않는다.
"""

import os
import re

import requests

API = "https://graph.facebook.com/v26.0"
HANDLE = "thanksbooks"
PAGES, PER_PAGE = 2, 50

WEEKLY, PAPER, ARRIVAL = "금주의 책", "땡스, 페이퍼!", "입고 안내"
MAX_BOOKS = {WEEKLY: 20, PAPER: 15, ARRIVAL: 20}

_BRACKETED = re.compile(r"[<〈《«『「]([^<>〈〉《》«»『』「」\n]+)[>〉》»』」](?:\s*\(([^)\n]{1,30})\))?")
_PAPER_NO = re.compile(r"\[\s*땡스\s*,?\s*페이퍼\s*!?\s*\]\s*no\.?\s*(\d+)", re.I)


def enabled():
    return bool(os.environ.get("IG_TOKEN"))


def _get(path, **params):
    # 키는 주소가 아니라 헤더로 보낸다 → 오류 문구에 섞여 나오지 않게
    r = requests.get(
        f"{API}/{path}",
        params=params,
        headers={"Authorization": f"Bearer {os.environ['IG_TOKEN'].strip()}"},
        timeout=30,
    )
    data = r.json()
    if "error" in data:
        e = data["error"]
        raise RuntimeError(f"인스타그램 연결 오류 (코드 {e.get('code')}/{e.get('error_subcode')}, {e.get('type')})")
    return data


def fetch_posts():
    accounts = _get("me/assigned_instagram_accounts", fields="id")["data"]
    if not accounts:
        raise RuntimeError("인스타그램 연결 오류: 키에 연결된 계정이 없음")
    posts, after = [], ""
    for _ in range(PAGES):
        cursor = f".after({after})" if after else ""
        fields = f"media{cursor}.limit({PER_PAGE}){{caption,permalink,timestamp}}"
        media = _get(accounts[0]["id"], fields=f"business_discovery.username({HANDLE}){{{fields}}}")[
            "business_discovery"
        ].get("media", {})
        posts += media.get("data", [])
        after = media.get("paging", {}).get("cursors", {}).get("after")
        if not after:
            break
    return posts


def _squash(s):
    return re.sub(r"[\W_]+", "", s).lower()


def parse_caption(caption):
    """글 하나 → 책 정보(dict) 또는 None(책 소개가 아닌 글)."""
    m = _PAPER_NO.search(caption)
    if m:
        lines = [l.strip() for l in caption[m.end():].split("\n") if l.strip()]
        if not lines or lines[0].startswith("#"):
            return None
        title, _, author = lines[0].partition(" / ")
        return {"section": PAPER, "title": title.strip(), "author": author.strip(),
                "publisher": "", "paper_no": m.group(1)}

    tags = [_squash(t) for t in re.findall(r"#(\S+)", caption)]
    if "금주의책" in tags:
        section = WEEKLY
    elif caption.lstrip().startswith("[입고 안내]"):
        section = ARRIVAL
    else:
        return None
    # 본문에 <제목>(출판사) 로 적고 같은 제목을 해시태그로도 단다 → 둘이 맞는 것만 책 제목으로 본다
    found = [(t.strip(), (p or "").strip()) for t, p in _BRACKETED.findall(caption) if _squash(t) in tags]
    if not found:
        return None
    title = found[0][0]
    publisher = next((p for t, p in found if t == title and _squash(p) in tags), "")
    return {"section": section, "title": title, "author": "", "publisher": publisher}


def collect(previous_books):
    """최근 글의 책을 앞에, 지난 목록을 뒤에 붙여 섹션별 상한까지."""
    fresh = []
    for p in sorted(fetch_posts(), key=lambda p: p.get("timestamp", ""), reverse=True):
        b = parse_caption(p.get("caption") or "")
        if b:
            fresh.append({**b, "store": "땡스북스", "posted": p["timestamp"][:10],
                          "tb_page": p["permalink"], "store_cover": ""})
    books = []
    for section, limit in MAX_BOOKS.items():
        new = [b for b in fresh if b["section"] == section]
        if not new:
            continue  # store.py 가 지난 목록을 유지하고 멈춘 날짜를 기록한다
        old = [b for b in previous_books if b["store"] == "땡스북스" and b["section"] == section]
        unique = {}
        for b in new + old:
            unique.setdefault(_squash(b["title"]), b)
        books += list(unique.values())[:limit]
    return books
