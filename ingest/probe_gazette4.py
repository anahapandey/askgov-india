"""Gazette of India: keep the site's session cookie (its pages need one), then read the home page's gazette lists and
the 'Bills & Acts' recent uploads, to see whether published notifications can be listed with title, ministry and PDF."""
import sys, re, os, time, html, http.cookiejar, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as C
s = C.Site({"id": "egazette", "url": "https://egazette.gov.in/"})
s.fetch("https://egazette.gov.in/")          # repairs the certificate chain if needed
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                                 urllib.request.HTTPSHandler(context=s.ctx))
UA = {"User-Agent": C.UA} if hasattr(C, "UA") else {}

def get(u, data=None):
    time.sleep(3)
    req = urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None, headers=UA)
    with op.open(req, timeout=120) as r:
        return r.geturl(), r.read().decode("utf-8", "replace")

def text(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()

def hidden(t):
    return {m.group(1): html.unescape(m.group(2)) for m in re.finditer(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', t)}

def show(label, u, t, n=40):
    print("\n==", label, u, len(t))
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S | re.I)[:n]:
        x = text(row)
        if len(x) > 20:
            print("  TR", x[:220])
    for m in list(re.finditer(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', t, re.S | re.I)):
        if re.search(r"pdf|WriteRead|ViewPDF|Gazette", m.group(1), re.I):
            print("  A", m.group(1)[:120], "|", text(m.group(2))[:80])

u, home = get("https://egazette.gov.in/")
show("home", u, home, 60)
for cat in (1, 5):
    try:
        u, t = get(f"https://egazette.gov.in/RecentUploads.aspx?Category={cat}")
        show(f"recent {cat}", u, t)
    except Exception as e:
        print("recent", cat, "ERR", e)
try:
    d = hidden(home); d.update({"__EVENTTARGET": "lnk_Week_All", "__EVENTARGUMENT": ""})
    u, t = get("https://egazette.gov.in/default.aspx", d)
    show("week all", u, t, 60)
    print("  inputs:", re.findall(r'<(?:input|select)[^>]*name="([^"]+)"', t)[:50])
except Exception as e:
    print("week ERR", e)
