"""시험용: 땡스북스가 기계에게 공개한 주소(RSS 등)가 열리는지 한 번씩만 확인."""
import re, time, requests
H = {"User-Agent": "eunjae-bookstore/1.0 (+https://book.lee-eunjae.com)"}
B = "http://www.thanksbooks.com/site/thanksbooks/index.php"
for u in [B + "/selection/thanks/", B + "/feed/", "http://www.thanksbooks.com/site/thanksbooks/?feed=rss2", "http://www.thanksbooks.com/robots.txt", "https://www.thanksbooks.com/"]:
    try:
        r = requests.get(u, headers=H, timeout=20)
        print("=====", u, r.status_code, r.url, len(r.content), r.headers.get("content-type"), "확인화면" if "cupid" in r.text else "열림")
        if "cupid" not in r.text: print(re.sub(r"\s+", " ", r.text)[:900])
        else: print(re.sub(r"\s+", " ", r.text)[-700:])
    except Exception as e:
        print("=====", u, type(e).__name__, str(e)[:200])
    time.sleep(3)
