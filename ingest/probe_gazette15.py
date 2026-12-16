"""Probe: can we read Gazette PDFs directly with full TLS verification, by adding the
intermediate certificate the server leaves out (found via the leaf certificate's AIA field)?
Then print the first-page text of a few PDFs, to design title extraction."""
import io, re, socket, ssl, tempfile, urllib.request

import certifi
from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding
from cryptography.x509.oid import AuthorityInformationAccessOID, ExtensionOID
from pypdf import PdfReader

HOST = "egazette.gov.in"
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
URLS = ["https://egazette.gov.in/WriteReadData/2020/220156.pdf",
        "https://egazette.gov.in/WriteReadData/2020/220809.pdf",
        "https://egazette.gov.in/WriteReadData/2020/220679.pdf",
        "https://egazette.gov.in/WriteReadData/2020/219905.pdf",
        "https://egazette.gov.in/WriteReadData/2020/220364.pdf",
        "https://egazette.gov.in/WriteReadData/2020/216031.pdf",
        "https://egazette.gov.in/WriteReadData/2005/E_1370_2012_006.pdf"]

# Read the server's leaf certificate (no trust decision is made from it; we only read its AIA URL).
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
with socket.create_connection((HOST, 443), timeout=60) as s, ctx.wrap_socket(s, server_hostname=HOST) as t:
    leaf = x509.load_der_x509_certificate(t.getpeercert(binary_form=True))
print("leaf:", leaf.subject.rfc4514_string(), "| issuer:", leaf.issuer.rfc4514_string())
aia = leaf.extensions.get_extension_for_oid(ExtensionOID.AUTHORITY_INFORMATION_ACCESS).value
issuers = [d.access_location.value for d in aia if d.access_method == AuthorityInformationAccessOID.CA_ISSUERS]
print("AIA issuers:", issuers)

pems = []
url = issuers[0] if issuers else None
for _ in range(3):                       # walk up until a cert that certifi already trusts
    if not url:
        break
    der = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()
    try:
        c = x509.load_der_x509_certificate(der)
    except ValueError:
        c = x509.load_pem_x509_certificate(der)
    print("got intermediate:", c.subject.rfc4514_string())
    pems.append(c.public_bytes(Encoding.PEM).decode())
    try:
        a = c.extensions.get_extension_for_oid(ExtensionOID.AUTHORITY_INFORMATION_ACCESS).value
        url = next((d.access_location.value for d in a if d.access_method == AuthorityInformationAccessOID.CA_ISSUERS), None)
    except x509.ExtensionNotFound:
        url = None

bundle = tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False)
bundle.write(open(certifi.where()).read() + "\n" + "\n".join(pems))
bundle.close()
vctx = ssl.create_default_context(cafile=bundle.name)   # full verification, hostname checked

for u in URLS:
    try:
        data = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=120, context=vctx).read()
        r = PdfReader(io.BytesIO(data))
        txt = "\n".join((r.pages[i].extract_text() or "") for i in range(min(2, len(r.pages))))
        print("=" * 20, u, len(data), "bytes", len(r.pages), "pages")
        print(re.sub(r"[ \t]+", " ", txt)[:2500])
    except Exception as e:
        print("FAIL", u, type(e).__name__, e)
