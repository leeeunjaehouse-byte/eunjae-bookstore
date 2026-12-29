"""시험용: 자기 이름을 밝히고 접속하면 열리는지, Daunt 새 책 페이지는 어떤지 확인."""
import re, requests
from bs4 import BeautifulSoup
H = {"User-Agent": "eunjae-bookstore/1.0 (+https://book.lee-eunjae.com)"}
def show(u):
    r = requests.get(u, headers=H, timeout=20)
    s = BeautifulSoup(r.text, "lxml")
    print("=====", u.split("?")[0], r.status_code, r.url.split("?")[0], len(r.content), "prdList", len(s.select("ul.prdList > li")))
    return r, s
r, s = show("https://www.your-mind.com/robots.txt"); print(re.sub(r"\s*\n\s*", " / ", r.text)[-420:])
show("https://www.your-mind.com/product/list.html?cate_no=27")
r, s = show("http://thanksbooks.com/robots.txt"); print("cupid" in r.text)
r, s = show("https://dauntbooks.co.uk/robots.txt"); print(re.sub(r"\s*\n\s*", " / ", r.text)[:400])
for u in ["https://dauntbooks.co.uk/shop/", "https://dauntbooks.co.uk/new-releases/", "https://dauntbooks.co.uk/category/books/"]:
    r, s = show(u); print("title", s.title and s.title.text.strip(), "li.product", len(s.select("li.product")))
    a = next((a for a in s.select("main a[href*='/shop/books/']")), None)
    if a: print("CARD", re.sub(r"\s+", " ", str(a.parent.parent))[:1800])
