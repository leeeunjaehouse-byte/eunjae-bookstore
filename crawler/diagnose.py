"""시험용: Daunt 새 책 페이지의 카드 구조."""
import re, requests
from bs4 import BeautifulSoup
from overseas_crawler import HEADERS
r = requests.get("https://dauntbooks.co.uk/new-releases/", headers=HEADERS, timeout=20)
s = BeautifulSoup(r.text, "lxml")
hs = [h for h in s.select("main h2, #content h2, h2") if "New" in h.text]
for h in hs[:2]:
    sec = h.parent.parent.parent
    print("=====", h.text.strip(), sec.name, sec.get("class"))
    print(re.sub(r"\s+", " ", str(sec))[:3500])
