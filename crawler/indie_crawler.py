#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
이은재서점 — 독립서점 큐레이션 크롤러
- 작동 확인된 서점들의 추천 카테고리 페이지를 긁어와서 책 제목/표지 추출
- 추출된 책은 알라딘에서 메타데이터(저자·출판사·알라딘 링크) 보강
- 결과: data/indie_books.json + data/indie_books.js
"""

import json, re, sys, time, urllib3
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin, quote

import store
import thanksbooks_instagram as tb_instagram

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("pip3 install --break-system-packages requests beautifulsoup4 lxml")
    sys.exit(1)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

KST = timezone(timedelta(hours=9))
TODAY = datetime.now(KST).strftime("%Y-%m-%d")

# 자기 이름을 밝힌다. 브라우저인 척하면 Cafe24 서점이 보안 확인 화면을 준다.
HEADERS = {
    "User-Agent": "eunjae-bookstore/1.0 (+https://book.lee-eunjae.com)",
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
}

# 정찰로 확인된 서점·카테고리. 추가는 여기서.
SOURCES = [
    {
        "store": "유어마인드",
        "section": "BOOKS",
        "url": "https://www.your-mind.com/product/list.html?cate_no=27",
        "platform": "cafe24",
        "base": "https://www.your-mind.com",
        "max": 30,
    },
    {
        "store": "소심한책방",
        "section": "신간",
        "url": "https://www.sosimbook.com/product/list.html?cate_no=24",
        "platform": "cafe24",
        "base": "https://www.sosimbook.com",
        "max": 30,
    },
    {
        "store": "소심한책방",
        "section": "숨겨둔 책",
        "url": "https://www.sosimbook.com/product/list.html?cate_no=131",
        "platform": "cafe24",
        "base": "https://www.sosimbook.com",
        "max": 20,
    },
    {
        "store": "소심한책방",
        "section": "동네서점에디션&사인본",
        "url": "https://www.sosimbook.com/product/list.html?cate_no=115",
        "platform": "cafe24",
        "base": "https://www.sosimbook.com",
        "max": 20,
    },
    {
        "store": "북앤스페이스",
        "section": "신간·추천",
        "url": "https://www.bookandspace.com/product/list.html?cate_no=24",
        "platform": "cafe24",
        "base": "https://www.bookandspace.com",
        "max": 30,
    },
    {
        "store": "고요서사",
        "section": "소설",
        "url": "https://www.goyoseosa.co.kr/product/list.html?cate_no=24",
        "platform": "cafe24",
        "base": "https://www.goyoseosa.co.kr",
        "max": 20,
    },
    {
        "store": "고요서사",
        "section": "에세이",
        "url": "https://www.goyoseosa.co.kr/product/list.html?cate_no=26",
        "platform": "cafe24",
        "base": "https://www.goyoseosa.co.kr",
        "max": 20,
    },
    {
        "store": "고요서사",
        "section": "시",
        "url": "https://www.goyoseosa.co.kr/product/list.html?cate_no=25",
        "platform": "cafe24",
        "base": "https://www.goyoseosa.co.kr",
        "max": 20,
    },
    {
        "store": "사적인서점",
        "section": "사적인 베스트·추천",
        "url": "https://www.sajeokin-bookshop.com/product/list.html?cate_no=42",
        "platform": "cafe24",
        "base": "https://www.sajeokin-bookshop.com",
        "max": 30,
    },
]

# imweb 플랫폼 서점 (data-product-properties JSON 으로 상품 추출)
IMWEB_SOURCES = [
    {
        "store": "더북소사이어티",
        "section": "큐레이션",
        "url": "https://thebooksociety.org/",
        "base": "https://thebooksociety.org",
        "max": 30,
    },
]


def fetch(url, verify=True):
    for attempt in range(2):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20, verify=verify)
            if r.status_code == 200:
                r.encoding = r.apparent_encoding if r.encoding == "ISO-8859-1" else r.encoding
                return r
            print(f"  ! HTTP {r.status_code}: {url}")
        except Exception as e:
            print(f"  ! fetch 실패: {url} → {e}")
        if attempt == 0:
            time.sleep(5)
    return None


# === 땡스북스 (워드프레스 기반, #exhibit 본문 텍스트 파싱) ===
TB_BASE = "http://thanksbooks.com/site/thanksbooks/index.php"
TB_HOME = TB_BASE + "/selection/"
# 연도별 슬러그가 불규칙해서(예: weeklttb2026 / tp-2026) 네비에서 자동 탐색하고,
# 못 찾으면 아래 폴백 URL을 쓴다.
TB_FALLBACK_WEEKLY = TB_BASE + "/selection/weeklttb2026/"
TB_FALLBACK_PAPER = TB_BASE + "/selection/tp-2026/"


def _clean_author(a):
    a = (a or "").strip()
    a = re.sub(r"\s*(지음)\s*$", "", a)
    a = re.sub(r"\s*(공저|저)(?=$|,)", "", a)  # '저'/'공저' 역할표시 제거(역/글/만화는 유지)
    return a.strip().strip(",").strip()


def _tb_exhibit_lines(url):
    r = fetch(url, verify=False)
    if not r:
        return []
    r.encoding = "utf-8"
    soup = BeautifulSoup(r.text, "lxml")
    ex = soup.find(id="exhibit")
    if not ex:
        return []
    return [l.strip() for l in ex.get_text("\n", strip=True).split("\n") if l.strip()]


def _tb_discover_urls():
    """선택 네비에서 최신 연도의 '금주의 땡스, 북스!' / '땡스, 페이퍼!' 링크를 찾는다."""
    weekly = paper = None
    r = fetch(TB_FALLBACK_WEEKLY, verify=False)
    if r:
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "lxml")
        for a in soup.select("li.exhibit_title > a"):
            t = a.get_text(strip=True)
            href = a.get("href") or ""
            if "/selection/" not in href:
                continue
            if weekly is None and t == "금주의 땡스, 북스!":
                weekly = href
            elif paper is None and t == "땡스, 페이퍼!":
                paper = href
            if weekly and paper:
                break
    return (weekly or TB_FALLBACK_WEEKLY, paper or TB_FALLBACK_PAPER)


def _parse_tb_weekly(lines, max_books=20):
    books, seen = [], set()
    date_re = re.compile(r"^\d{4}년")
    started = False
    week = None
    for l in lines:
        if date_re.match(l):
            week = l
            started = True
            continue
        if not started or "│" not in l:
            continue
        parts = [p.strip() for p in l.split("│") if p.strip() != ""]
        if len(parts) < 2:
            continue
        pi = None
        for i, p in enumerate(parts):
            if re.search(r"\d", p) and ("원" in p or re.fullmatch(r"[\d,]+\s*원?", p)):
                pi = i
        title = parts[0]
        pub = parts[1] if (pi and pi >= 2) else ""
        author = _clean_author(parts[pi + 1]) if (pi is not None and pi + 1 < len(parts)) else ""
        if not title or title in seen:
            continue
        seen.add(title)
        books.append({
            "title": title, "store": "땡스북스", "section": "금주의 책",
            "publisher": pub, "author": author, "week": week,
        })
        if len(books) >= max_books:
            break
    return books


def _parse_tb_paper(lines, max_books=15):
    books, seen = [], set()
    no_re = re.compile(r"땡스,?\s*페이퍼!?_no\.?\s*(\d+)")
    i = 0
    while i < len(lines) and len(books) < max_books:
        m = no_re.search(lines[i])
        if m and i + 1 < len(lines):
            t = lines[i + 1]
            title, auth = (t.split(" / ", 1) + [""])[:2]
            title = title.strip()
            auth = _clean_author(auth)
            if title and title not in seen:
                seen.add(title)
                books.append({
                    "title": title, "store": "땡스북스", "section": "땡스, 페이퍼!",
                    "publisher": "", "author": auth, "paper_no": m.group(1),
                })
            i += 2
            continue
        i += 1
    return books


def kyobo_lookup(title, author=""):
    """교보문고 검색(서버 렌더링) → 첫 상품의 표지(ISBN 기반)·실제 상품링크.
    알라딘/예스24 검색이 JS로 바뀐 뒤 표지·링크를 안정적으로 얻는 경로.
    동명이서/에디션 오매칭을 줄이려 괄호 suffix 제거 + 저자 첫 이름을 쿼리에 붙임."""
    q = re.sub(r"[\(\[].*?[\)\]]", "", title).strip()  # (동네서점 에디션) 등 제거
    if author:
        first = re.split(r"[,/]", author)[0].strip()
        first = re.sub(r"\s*(저|글|지음|역|옮김|만화|그림)$", "", first).strip()
        if first and first not in q:
            q = q + " " + first
    url = "https://search.kyobobook.co.kr/search?target=total&keyword=" + quote(q)
    r = fetch(url, verify=False)
    if not r:
        return {}
    r.encoding = "utf-8"
    html = r.text
    # 첫 상품 상세 링크(S코드) — buy_link 용
    m = re.search(r"/detail/(S\d{9,})", html)
    if not m:
        return {}
    code = m.group(1)
    # 표지는 상품코드가 아니라 ISBN13 기반. 첫 상세링크 근처의 ISBN 추출.
    pos = m.start()
    window = html[max(0, pos - 3000): pos + 3000]
    isbns = re.findall(r"\b(97[89]\d{10})\b", window)
    out = {"buy_link": f"https://product.kyobobook.co.kr/detail/{code}"}
    if isbns:
        out["cover"] = f"https://contents.kyobobook.co.kr/sih/fit-in/458x0/pdt/{isbns[0]}.jpg"
    return out


def crawl_thanksbooks():
    if tb_instagram.enabled():
        print("  - 땡스북스 / 인스타그램")
        books = tb_instagram.collect(store.load_previous("indie_books").get("books", []))
        print(f"    → {len(books)}건")
        for b in books:
            b["author"] = _clean_author(b["author"])
        return books
    weekly_url, paper_url = _tb_discover_urls()
    print(f"  - 땡스북스 / 금주의 책: {weekly_url}")
    weekly = _parse_tb_weekly(_tb_exhibit_lines(weekly_url))
    print(f"    → {len(weekly)}건")
    time.sleep(1.0)
    print(f"  - 땡스북스 / 땡스, 페이퍼!: {paper_url}")
    paper = _parse_tb_paper(_tb_exhibit_lines(paper_url))
    print(f"    → {len(paper)}건")
    books = weekly + paper
    for b in books:
        # 땡스북스 출처 페이지(주간/페이퍼)는 provenance 로만 보관.
        # 카드 클릭은 아래 메인에서 만들어지는 책별 알라딘 검색(aladin_search)으로 연결된다.
        b["tb_page"] = weekly_url if b["section"] == "금주의 책" else paper_url
        b["store_cover"] = ""  # 텍스트 기반이라 표지 없음 → 제목 카드로 표시
    return books


def crawl_cafe24(src):
    """Cafe24 플랫폼 카테고리 페이지에서 상품 추출"""
    r = fetch(src["url"])
    if not r:
        return []
    soup = BeautifulSoup(r.text, "lxml")
    base = src["base"]

    # Cafe24 표준 컨테이너 — 여러 가능성
    items = (
        soup.select(".xans-product-listnormal > li")
        or soup.select(".xans-product-normalpackage li")
        or soup.select("ul.prdList > li")
        or soup.select(".prdList > li")
    )

    books = []
    seen = set()
    for it in items[: src["max"] * 2]:
        try:
            a = it.select_one("a[href*='/product/']")
            if not a:
                continue
            href = a.get("href", "")
            m = re.search(r"/product/[^/]+/(\d+)/", href)
            if not m:
                continue
            pid = m.group(1)
            if pid in seen:
                continue
            seen.add(pid)

            # 제목: span.title 또는 .name
            title_el = it.select_one("span.name, .description .name, p.name strong, .prdName")
            title = title_el.get_text(strip=True) if title_el else ""
            # Cafe24의 "상품명:XXX" prefix 제거
            title = re.sub(r"^상품명\s*:\s*", "", title)
            if not title or len(title) < 2:
                # 폴백: img alt
                img = it.find("img")
                if img:
                    title = (img.get("alt") or "").strip()
            if not title or "개인결제" in title:  # 손님 이름이 든 개인 결제창은 책이 아님
                continue

            # 표지 — 여러 lazy-loading 패턴
            cover = ""
            img = it.find("img")
            if img:
                cover = (
                    img.get("src")
                    or img.get("ec-data-src")
                    or img.get("data-src")
                    or img.get("data-original")
                    or ""
                )
                if cover and not cover.startswith("http"):
                    cover = (
                        "https:" + cover
                        if cover.startswith("//")
                        else urljoin(base, cover)
                    )

            books.append(
                {
                    "title": title,
                    "store": src["store"],
                    "section": src["section"],
                    "store_link": urljoin(base, href),
                    "store_cover": cover,
                }
            )
            if len(books) >= src["max"]:
                break
        except Exception:
            continue
    return books


def crawl_imweb(src):
    """imweb 쇼핑몰: 상품 블록의 data-product-properties JSON 에서 제목·이미지·링크 추출."""
    r = fetch(src["url"], verify=False)
    if not r:
        return []
    soup = BeautifulSoup(r.text, "lxml")
    base = src["base"]
    books, seen = [], set()
    for el in soup.select("[data-product-properties]"):
        raw = el.get("data-product-properties", "")
        try:
            d = json.loads(raw)
        except Exception:
            continue
        idx = str(d.get("idx") or "")
        title = (d.get("name") or "").strip()
        if not title or idx in seen:
            continue
        seen.add(idx)
        cover = (d.get("image_url") or "").strip()
        if cover.startswith("//"):
            cover = "https:" + cover
        books.append({
            "title": title,
            "store": src["store"],
            "section": src["section"],
            "store_link": urljoin(base, f"/shop_view/?idx={idx}") if idx else base,
            "store_cover": cover,
        })
        if len(books) >= src["max"]:
            break
    return books


def aladin_lookup(title):
    """알라딘 검색 → 첫 상품 ItemId → 상품 페이지 og:image 로 표지·메타 확보.
    (알라딘이 검색결과 레이아웃을 바꿔 .ss_book_box 가 사라져서 상품 페이지 방식 사용)"""
    url = (
        "https://www.aladin.co.kr/search/wsearchresult.aspx?"
        "SearchTarget=Book&SearchWord=" + quote(title) + "&SortOrder=11"
    )
    r = fetch(url)
    if not r:
        return {}
    soup = BeautifulSoup(r.text, "lxml")
    a = soup.select_one("a[href*='wproduct.aspx?ItemId=']")
    if not a:
        # 구 레이아웃 폴백
        box = soup.select_one(".ss_book_box")
        if box:
            img = box.find("img")
            return {"aladin_cover": img.get("src", "") if img else ""}
        return {}
    href = a.get("href", "")
    link = href if href.startswith("http") else "https://www.aladin.co.kr" + href

    out = {"aladin_link": link}
    pr = fetch(link)
    if pr:
        psoup = BeautifulSoup(pr.text, "lxml")
        og = psoup.find("meta", property="og:image")
        if og and og.get("content"):
            out["aladin_cover"] = og["content"]
        ogt = psoup.find("meta", property="og:title")
        if ogt and ogt.get("content"):
            out["aladin_title"] = ogt["content"]
        # 저자/출판사 보조 추출 (있을 때만)
        au = psoup.select_one("a[href*='AuthorSearch'], a[href*='PersonSearch']")
        pu = psoup.select_one("a[href*='PublisherSearch']")
        if au:
            out["author"] = au.get_text(strip=True)
        if pu:
            out["publisher"] = pu.get_text(strip=True)
    return out


def main():
    print(f"[독립서점 큐레이션] 크롤링 시작 ({TODAY} KST)")
    all_books = []
    errors = []

    for src in SOURCES:
        print(f"  - {src['store']} / {src['section']}: {src['url']}")
        try:
            if src["platform"] == "cafe24":
                got = crawl_cafe24(src)
            else:
                got = []
            print(f"    → {len(got)}건")
            all_books.extend(got)
        except Exception as e:
            errors.append(f"{src['store']}/{src['section']}: {e}")
        time.sleep(1.5)

    # imweb 서점 (더북소사이어티 등)
    for src in IMWEB_SOURCES:
        print(f"  - {src['store']} / {src['section']}: {src['url']}")
        try:
            got = crawl_imweb(src)
            print(f"    → {len(got)}건")
            all_books.extend(got)
        except Exception as e:
            errors.append(f"{src['store']}/{src['section']}: {e}")
        time.sleep(1.0)

    # 땡스북스 — 워드프레스 텍스트 본문(#exhibit) 파싱
    tb_books = []
    try:
        tb_books = crawl_thanksbooks()
        all_books.extend(tb_books)
    except Exception as e:
        errors.append(f"땡스북스: {e}")

    # 땡스북스는 표지·링크가 없으므로 교보문고에서 표지+실제 상품링크 보강 (병렬)
    if tb_books:
        print(f"\n땡스북스 교보 표지·링크 보강 중… ({len(tb_books)}건, 병렬)")
        from concurrent.futures import ThreadPoolExecutor

        def _kyobo(b):
            try:
                meta = kyobo_lookup(b["title"], b.get("author") or b.get("publisher", ""))
                if meta.get("cover"):
                    b["cover"] = meta["cover"]
                if meta.get("buy_link"):
                    b["buy_link"] = meta["buy_link"]
            except Exception:
                pass

        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(_kyobo, tb_books))
        # 이번에 교보에서 못 찾은 책은 지난번에 찾아 둔 표지·링크를 쓴다
        known = {b["title"]: b for b in store.load_previous("indie_books").get("books", [])
                 if b["store"] == "땡스북스"}
        for b in tb_books:
            for field in ("cover", "buy_link"):
                if not b.get(field) and known.get(b["title"], {}).get(field):
                    b[field] = known[b["title"]][field]
        hit = sum(1 for b in tb_books if b.get("cover"))
        print(f"    → 표지 {hit}/{len(tb_books)}건 확보")

    # 표지는 서점 페이지 그대로 사용 (알라딘 메타 보강은 인자로 켤 때만)
    enrich = "--enrich" in sys.argv
    if enrich:
        print(f"\n알라딘 메타데이터 보강 중… (총 {len(all_books)}건)")
        for i, b in enumerate(all_books):
            if i % 10 == 0:
                print(f"  {i}/{len(all_books)}")
            meta = aladin_lookup(b["title"])
            b.update(meta)
            b["cover"] = meta.get("aladin_cover") or b.get("store_cover") or ""
            time.sleep(0.3)
    else:
        for b in all_books:
            if not b.get("cover"):  # 땡스북스는 위에서 이미 보강됨 → 유지
                b["cover"] = b.get("store_cover", "")
            # 알라딘 검색 URL만 미리 만들어둠 (사용자가 클릭하면 가는 곳)
            b["aladin_search"] = (
                "https://www.aladin.co.kr/search/wsearchresult.aspx?SearchTarget=Book&SearchWord="
                + quote(b["title"])
            )

    expected = [(s["store"], s["section"]) for s in SOURCES + IMWEB_SOURCES]
    expected += [("땡스북스", "금주의 책"), ("땡스북스", "땡스, 페이퍼!")]
    if tb_instagram.enabled():
        expected.append(("땡스북스", tb_instagram.ARRIVAL))
    store.save(
        "indie_books",
        "__INDIE_BOOKS_DATA__",
        expected,
        all_books,
        errors,
        {"stores_attempted": list(dict.fromkeys(name for name, _ in expected))},
    )


if __name__ == "__main__":
    main()
