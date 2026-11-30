"""Read-only: show how the Jharkhand State Policy page links its documents (honest UA, retries)."""
import re, ssl, time, urllib.request, html
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
U = "https://www.jharkhand.gov.in/Home/StatePolicy"
for i in range(3):
    try:
        b = urllib.request.urlopen(urllib.request.Request(U, headers={"User-Agent": UA}), timeout=40, context=ssl.create_default_context()).read().decode("utf-8", "replace"); break
    except Exception as e:
        print("retry", e); time.sleep(15)
i = b.find("ViewStatePolicyFile")
print("CTX:", re.sub(r"\s+", " ", b[max(0, i-1800):i+700]))
print("onclick/window.open:", len(re.findall(r"onclick|window\.open", b, re.I)), "iframes:", len(re.findall(r"<iframe", b, re.I)))
