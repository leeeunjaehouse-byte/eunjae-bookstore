"""시험용: 교보문고에서 표지·링크를 찾는지 확인"""
import re, sys
from urllib.parse import quote
import indie_crawler as c
for t, a in [("이니시모어의 중위","마틴 맥도나, 서민아 역"),("덮을 책","아침달"),("계절 쓰기","물결점"),("근거리 행복",""),("근거리 행복","푸른숲"),("전갈 a의 생애","고트"),("인스타 매거진 하는 마음","세미콜론"),("한겨울 체크리스트","디자인이음"),("밤사이","")]:
    m = c.kyobo_lookup(t, a)
    name = ""
    if m.get("buy_link"):
        r = c.fetch(m["buy_link"], verify=False)
        if r:
            r.encoding = "utf-8"
            g = re.search(r"<title>(.*?)</title>", r.text, re.S)
            name = g.group(1).strip()[:80] if g else "?"
    print("RESULT", t, "|", a, "→", name, m)
