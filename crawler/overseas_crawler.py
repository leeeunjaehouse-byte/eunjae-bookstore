#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
이은재서점 — 해외 서점 큐레이션 크롤러
- Shopify 서점: /products.json (published_at 최신순) — 표지·링크·출판사 그대로
- Daunt Books: 새 책 페이지(/new-releases)의 책 카드
- 결과: data/overseas_books.json + data/overseas_books.js  (window.__OVERSEAS_BOOKS_DATA__)
"""

import time
from datetime import datetime, timezone, timedelta

import requests, urllib3
from bs4 import BeautifulSoup

import store

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

KST = timezone(timedelta(hours=9))
TODAY = datetime.now(KST).strftime("%Y-%m-%d")

# 자기 이름을 밝힌다. 브라우저인 척하면 Cafe24 서점이 보안 확인 화면을 준다.
HEADERS = {
    "User-Agent": "eunjae-bookstore/1.0 (+https://book.lee-eunjae.com)",
    "Accept-Language": "en-US,en;q=0.9",
}

# Shopify 서점들 (store, 도시, 섹션, base)
SHOPIFY = [
    {"store": "Do you read me?!", "city": "베를린", "section": "잡지·아트북", "base": "https://www.doyoureadme.de", "max": 20},
    {"store": "Donlon Books", "city": "런던", "section": "아트·사진", "base": "https://donlonbooks.com", "max": 20},
    {"store": "Magma Books", "city": "런던", "section": "디자인·아트", "base": "https://magmabooks.com", "max": 20},
    {"store": "Mast Books", "city": "뉴욕", "section": "아트·희귀본", "base": "https://mastbooks.com", "max": 20},
    {"store": "Phaidon", "city": "출판사", "section": "아트·디자인", "base": "https://www.phaidon.com", "max": 20},
    {"store": "Gestalten", "city": "출판사", "section": "디자인", "base": "https://shop.gestalten.com", "max": 20},
]

# Daunt Books — 새 책 페이지 (/shop 목록은 2026-12 현재 서점 쪽 오류로 안 열림)
DAUNT = [
    {"store": "Daunt Books", "city": "런던", "section": "문학·신간", "url": "https://dauntbooks.co.uk/new-releases/", "max": 20},
]


def fetch(url):
    for attempt in range(2):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20, verify=False)
            if r.status_code == 200:
                return r
            print(f"  ! HTTP {r.status_code}: {url}")
        except Exception as e:
            print(f"  ! fetch 실패: {url} → {e}")
        if attempt == 0:
            time.sleep(5)
    return None


def crawl_shopify(src):
    r = fetch(src["base"].rstrip("/") + "/products.json?limit=50")
    if not r:
        return []
    try:
        products = r.json().get("products", [])
    except Exception:
        return []
    # 최신순 (published_at desc)
    products.sort(key=lambda p: p.get("published_at") or p.get("created_at") or "", reverse=True)
    books = []
    for p in products:
        title = (p.get("title") or "").strip()
        if not title:
            continue
        imgs = p.get("images") or []
        cover = (imgs[0].get("src") if imgs else "") or ""
        if cover.startswith("//"):
            cover = "https:" + cover
        books.append({
            "title": title,
            "store": src["store"],
            "city": src["city"],
            "section": src["section"],
            "author": (p.get("vendor") or "").strip(),
            "store_cover": cover,
            "store_link": src["base"].rstrip("/") + "/products/" + (p.get("handle") or ""),
            "published_at": p.get("published_at") or "",
        })
        if len(books) >= src["max"]:
            break
    return books


def crawl_daunt(src):
    r = fetch(src["url"])
    if not r:
        return []
    soup = BeautifulSoup(r.text, "lxml")
    books, seen = [], set()
    for card in soup.select(".archive-product"):
        box = card.select_one("[data-href]")
        title_el = card.select_one(".archive-product_product-title")
        if not box or not title_el or box["data-href"] in seen:
            continue
        seen.add(box["data-href"])
        author_el = card.select_one(".archive-product_product-author")
        img = card.select_one("img[data-src]")
        books.append({
            "title": title_el.get_text(" ", strip=True),
            "store": src["store"],
            "city": src["city"],
            "section": src["section"],
            "author": author_el.get_text(" ", strip=True) if author_el else "",
            "store_cover": img["data-src"] if img else "",
            "store_link": box["data-href"],
        })
        if len(books) >= src["max"]:
            break
    if not books:
        title = soup.title.get_text(strip=True) if soup.title else "제목 없음"
        print(f"  ! 책 카드 없음: {r.url} ({title}, {len(r.text)}자)")
    return books


def main():
    print(f"[해외 서점 큐레이션] 크롤링 시작 ({TODAY} KST)")
    all_books, errors = [], []

    for src in SHOPIFY:
        print(f"  - {src['store']} ({src['city']}): {src['base']}")
        try:
            got = crawl_shopify(src)
            print(f"    → {len(got)}건")
            all_books.extend(got)
        except Exception as e:
            errors.append(f"{src['store']}: {e}")
        time.sleep(0.5)

    for src in DAUNT:
        print(f"  - {src['store']} ({src['city']}): {src['url']}")
        try:
            got = crawl_daunt(src)
            print(f"    → {len(got)}건")
            all_books.extend(got)
        except Exception as e:
            errors.append(f"{src['store']}: {e}")
        time.sleep(0.5)

    for b in all_books:
        b["cover"] = b.get("store_cover", "")

    expected = [(s["store"], s["section"]) for s in SHOPIFY + DAUNT]
    store.save(
        "overseas_books",
        "__OVERSEAS_BOOKS_DATA__",
        expected,
        all_books,
        errors,
        {"stores": [name for name, _ in expected]},
    )


if __name__ == "__main__":
    main()
