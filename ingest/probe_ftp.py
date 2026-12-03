"""Read-only: print the opening text of each Foreign Trade Policy 2023 chapter on DGFT's file server, to title them correctly."""
import io, re, ssl, subprocess, sys, tempfile, urllib.request
d = tempfile.mkdtemp()
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", d, "pypdf"], check=True)
sys.path.insert(0, d)
from pypdf import PdfReader
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
ctx = ssl.create_default_context()
for n in range(1, 12):
    u = f"https://content.dgft.gov.in/Website/Chapter_{n}_Revised_FTP_v1.2.2.pdf"
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60, context=ctx) as r:
            pdf = PdfReader(io.BytesIO(r.read()))
        t = re.sub(r"\s+", " ", " ".join((p.extract_text() or "") for p in pdf.pages[:1]))
        print(f"CH{n} pages={len(pdf.pages)} :: {t[:260]}", flush=True)
    except Exception as e:
        print(f"CH{n} -- {e}", flush=True)
