"""시험용: 0권이 나온 서점이 어떤 화면을 돌려주는지 확인."""
import re
import indie_crawler as ic
import overseas_crawler as oc
from bs4 import BeautifulSoup

for url in [ic.SOURCES[0]["url"], ic.SOURCES[1]["url"], ic.SOURCES[5]["url"], ic.TB_FALLBACK_WEEKLY, "http://thanksbooks.com/robots.txt", "https://www.your-mind.com/robots.txt"]:
    r = ic.requests.get(url, headers=ic.HEADERS, timeout=20, verify=False)
    print("=====", url, r.status_code, r.url, len(r.content), {k: v for k, v in r.headers.items() if k.lower() in ("server", "content-type", "location", "x-cache", "cf-mitigated")})
    s = BeautifulSoup(r.text, "lxml")
    print("title:", s.title and s.title.get_text(strip=True), "| li ids:", len(s.select("li[id^=anchorBoxId_]")), "| prdList:", len(s.select(".prdList")), "| exhibit:", bool(s.find(id="exhibit")))
    print(re.sub(r"\s+", " ", r.text)[:700])
    el = s.select_one("li[id^=anchorBoxId_]")
    if el: print("ITEM:", re.sub(r"\s+", " ", str(el))[:1500]); print("PARENT:", el.parent.name, el.parent.get("class"), el.parent.parent.get("class"))
r = oc.requests.get("https://dauntbooks.co.uk/shop/?orderby=date", headers=oc.HEADERS, timeout=20)
print("===== daunt", r.status_code, re.sub(r"\s+", " ", r.text)[:500])
