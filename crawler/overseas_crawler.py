#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
이은재서점 — 해외 서점 큐레이션 크롤러
- Shopify 서점: /products.json (published_at 최신순) — 표지·링크·출판사 그대로
- Daunt Books: WooCommerce(/shop?orderby=date), 장바구니 aria-label 에서 제목 추출
- 결과: data/overseas_books.json + data/overseas_books.js  (window.__OVERSEAS_BOOKS_DATA__)
"""

import re, time
from datetime import datetime, timezone, timedelta

import requests, urllib3
from bs4 import BeautifulSoup

import store

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

KST = timezone(timedelta(hours=9))
TODAY = datetime.now(KST).strftime("%Y-%m-%d")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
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

# WooCommerce (Daunt)
WOO = [
    {"store": "Daunt Books", "city": "런던", "section": "문학·신간", "url": "https://dauntbooks.co.uk/shop/?orderby=date", "base": "https://dauntbooks.co.uk", "max": 20},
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


def crawl_woocommerce(src):
    r = fetch(src["url"])
    if not r:
        return []
    soup = BeautifulSoup(r.text, "lxml")
    books, seen = [], set()
    for li in soup.select("li.product"):
        a = li.select_one("a.woocommerce-loop-product__link, a.woocommerce-LoopProduct-link")
        if not a:
            continue
        link = a.get("href", "")
        # 제목: 장바구니 버튼 aria-label "Add to basket: “제목”" 에서 추출
        title = ""
        cart = li.select_one("a.add_to_cart_button, a.ajax_add_to_cart")
        if cart and cart.get("aria-label"):
            m = re.search(r'[“"\'](.+?)[”"\']', cart.get("aria-label"))
            if m:
                title = m.group(1).strip()
        if not title:
            # 폴백: li 텍스트 첫 줄
            txt = li.get_text(" ", strip=True)
            title = re.split(r"\s+£", txt)[0].strip()[:80]
        if not title or link in seen:
            continue
        seen.add(link)
        # 표지: data-srcset 최대 해상도 또는 data-src
        img = li.select_one("img")
        cover = ""
        if img:
            ds = img.get("data-srcset") or ""
            if ds:
                cover = ds.split(",")[-1].strip().split(" ")[0]
            cover = cover or img.get("data-src") or img.get("src") or ""
        # 저자/가격 (있으면)
        author = ""
        full = li.get_text(" ", strip=True)
        m = re.search(re.escape(title) + r"\s+(.+?)\s*£", full)
        if m:
            author = m.group(1).strip()[:40]
        books.append({
            "title": title,
            "store": src["store"],
            "city": src["city"],
            "section": src["section"],
            "author": author,
            "store_cover": cover,
            "store_link": link,
        })
        if len(books) >= src["max"]:
            break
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

    for src in WOO:
        print(f"  - {src['store']} ({src['city']}): {src['url']}")
        try:
            got = crawl_woocommerce(src)
            print(f"    → {len(got)}건")
            all_books.extend(got)
        except Exception as e:
            errors.append(f"{src['store']}: {e}")
        time.sleep(0.5)

    for b in all_books:
        b["cover"] = b.get("store_cover", "")

    expected = [(s["store"], s["section"]) for s in SHOPIFY + WOO]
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
