"""Crawl official ministry and regulator websites for policy documents.

For each site in sources.json:
  1. Read robots.txt and respect it (and any Crawl-delay).
  2. From the homepage (plus optional extra start pages), follow same-site links whose text
     points at document sections (Acts, Rules, Guidelines, Circulars, Notifications, ...).
  3. On those pages, collect links to documents (PDF/DOC) and take a readable title from the
     surrounding table row / list item when the link text itself is generic ("Download").
  4. Keep only documents that look like policy instruments; skip tenders, recruitment, etc.
  5. Confirm each file really is a document on the same official domain, then upload.

Usage:
  SUPABASE_URL=... SUPABASE_ANON_KEY=... INGEST_TOKEN=... python3 crawl_sites.py [--only id1,id2] [--dry-run] [--report report.json]
"""
import gzip, hashlib, html, json, os, re, ssl, sys, threading, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from classify import sectors_for

UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
CTX = ssl.create_default_context(cafile=os.environ.get("CA_BUNDLE") or None)
MAX_PAGES = int(os.environ.get("MAX_PAGES", "80"))      # pages fetched per site
SITE_BUDGET = int(os.environ.get("SITE_BUDGET", "1500"))
ARCHIVE_MAX_AGE = int(os.environ.get("ARCHIVE_MAX_AGE_DAYS", "400"))   # older saved copies are not trusted to show the current page
ARCHIVE_GAP = float(os.environ.get("ARCHIVE_GAP", "4.5"))
ARCHIVE_FILES = int(os.environ.get("ARCHIVE_FILES", "400"))   # saved files opened per site per run (beyond those the page crawl found)              # seconds between requests to the Internet Archive (shared by all sites)
_archive_lock = threading.Lock()
_archive_last = [0.0]  # seconds per site for page crawling; file checks get 60% more
MAX_DOCS = int(os.environ.get("MAX_DOCS", "1500"))      # documents kept per site
DEFAULT_DELAY = float(os.environ.get("DELAY", "1.0"))   # seconds between requests to one site

SECTION_WORDS = re.compile(
    r"\b(acts?|rules?|regulations?|notifications?|circulars?|orders?|guidelines?|policy|policies|schemes?|"
    r"sops?|standard operating|manuals?|frameworks?|master directions?|master circulars?|advisor(?:y|ies)|"
    r"gazette|office memorand|memoranda|legislation|laws?|statutes?|codes?|directions?|documents?|"
    r"publications?|resources?|downloads?|whats? new|what's new|latest|updates?|press releases?|"
    r"amendments?|ordinances?|bye-?laws?|standards?|compendium|instructions?|faqs?)\b", re.I)
# Routine items that are not policies (found on regulator sites): forms, minutes, newsletters, price notices,
# data releases, profiles, audit lists, RTI disclosures, event news, court case papers.
QOS_FILE = re.compile(r"\b(audit|sur|q[1-4]|qe)\b.*\b(19|20)\d\d\b|\b(jan|feb|apr|may|jul|aug|oct|sep)\w* (mar|jun|sep|dec|nov|aug|may|feb)\w*[- ]?(19|20)?\d\d\b", re.I)   # quarterly service-quality audit files named by region and quarter
NOT_POLICY = re.compile(
    r"vacancy circular|notice of vacanc|\bminutes\b|\bagm\b|\bnews ?letter|^\s*(nl|ns\d)\b|^\s*issue\s*\d+\b|annual (performance |progress )?report|^\s*impact assessment|"
    r"^\s*form name\s*:|application form|^\s*(schedule \d+\s*[-–]\s*)?form [a-c]\b\s*[-–]|reporting format|^\s*format (of|for)\b|format of intimation|"
    r"quarterly certificate|half yearly reporting|replies to questions|\bparliament (question|q)|cag ?& ?pag|organi[sz]ational structure|"
    r"^\s*powers and duties of officers|^\s*particulars of|^\s*the particulars of|(?<=.)right to information|^\s*chapter \d{2}\s|internship|"
    r"\bconsultants?\b|live streaming|pariksha parv|hackathon|\blaunch(es|ed)?\b|\bannounces\b|outreach programme|campaign report|"
    r"\(profile\)|profile report|\bmou signed|monitoring stations|river rafting|expedition|invitees|wetland birds|crude basket|"
    r"natural gas production|natural gas price for the period|gas price ceiling for the period|original estimates|revised estimates|"
    r"consumption patterns|scen[ae]rio report|lessons learnt|^\s*pathways for|^\s*elements of|list of (companies|audit firms|dcs|invitees|energy efficient)|"
    r"audit quality review|\binspection report\b|^\s*updated till|^\s*(bee )?letter (from|dt)\b|annual accounts|research study|balance sheet|"
    r"bachat ke sitare|dictionary|assumes charge|disciplinary action|emoluments|foreign (&|and) domestic tours|details of contracts|"
    r"^\s*a statement of the|board of trustees|disclaimer|flash report|ready reckoner|snapshot of|consumption report|glaciers of|"
    r"ground water status|over exploited blocks|completed projects|^\s*about \w+ \d|rescued from|general procur|procure?ment plan|procurment manual|"
    r"changes in business allocation|compendium of prices|\bdigest\b|judge?ment\b|supreme court (of india )?(record|order)|"
    r"high court .{0,40}\border\b|order dated .{0,30} passed by|comprehensive report|review meetings?|^\s*year \d{4}|visitor no|trust deed|"
    r"project status|projects sanctioned|work distribution|^\s*the genesis|language in which|norms set for discharge|"
    r"organi[sz]ation.?functions|procedure followed in decision|manuals and records held|manner of executing of subsidy|budget allocated|"
    r"names, designations|information on points|third party audit|administrative terminology|rajbasha|speech delivered|special report|"
    r"energy efficiency index|ev digest|origin of rivers|river geography|trade data|\brsp of petrol|samadhan samaroh|invitation for|"
    r"market consultation|scope of work|^\s*(tweet|email) faq|\bwebinar|\bseminar\b|\bworkshop\b|\bconference\b|\breports?\b(?! format)|"
    r"\bsurvey\b|\bbrochure|booklet|leaflets?|^\s*[\d/ :.-]+\s*(am|pm)?\s*$", re.I)


LEGAL_TEXT = re.compile(r"\b(guidelines?|policy|regulations|rules|act|code|circular|sop)\b|^\s*notification\b|\((the )?(form|manner)\b|\b(rules|regulations|act|order),? \d{4}\b|\bg\.?s\.?r\.?\s*\d|\bs\.?o\.?\s*\d", re.I)


# never policies, whatever words they contain: vacancy notices, RTI disclosure pages, requests for comments on drafts
NOT_POLICY_HARD = re.compile(
    r"assign(ment|ing)( of)? (the )?(duties|charge)|allocation of departments|distribution of works|transfers? and postings|placement of ias|suspension order|(issuance of |issue of )retirement|retirement notification|retirement on superannuation|no demand certificate|study visit|visit of the (department|parliamentary)|tour programme|tables? of benefits|release order|re-?allocation order|nomination of officers|selection for the post|record note|sanction for purchase|\bretender|rsp of (diesel|petrol)|trai[- ]audit|\baudit (broadband|bihar|west|north|kolkata)|engagement of standing counsel|designation of nodal|deployment of (pg|venue|teachers)|plantation of|celebrations?-?\s*\d{4}|grant of accreditation to|withdrawa?l of cases|preparatory meeting|seeking of vigilance|notice inviting application|pib (note|release)|press ?rel[ea]+se|dearness allowance|^\W*(order:?\s*)?(re-?)?constitution of (the )?.{0,80}(committee|selection board|board of inspection|panel|task force|unit|communities)\b|vacancy circular|notice of vacanc|release of stipend|^\W*(the )?particulars of|manuals and records held|information on points|"
    r"review meeting|seeking comments|comments/views/suggestions|comments solicited|inviting comments|public comments on draft|"
    # case orders, staff matters and news found among ministries' saved files
    r"\bcgit\s*-?\d|\border\s+(dated|dt\.?)\b|\b(vrs|refusal|appointment|sanction|recognition|extension|extn|panel|allocation)\s+order\b|"
    r"^\W*(order|om|o\.m\.?)\s+(dated|dt|\d)|\bshri\b|\bsmt\.?\b|list of holidays|\bspeech\b|media coverage|\bfaqs?\b|frequently asked questions|"
    r"\b(wins|felicitates|medal table|named .* of the year|to host)\b|\bcontingent\b|\btrophy\b|kvi policy and establishment section|"
    r"citizens.?.?charter|at a glance|travelling allowance|housing loan|syllabus|\bfor the year \d{4}\b|^\W*circular \d+ documents?\W*$", re.I)


# Notices about a named person (appointments, awards, obituaries, orders against someone) are never kept:
# the index holds no personal names. Laws and places named after a person (temple Acts, universities,
# sanctuaries, commemorative-coin Rules) are kept.
HON = r"shri|sh|smt|sri|srimati|kumari|km|mr|mrs|dr|prof|col|lt|gen|capt"
PERSON = re.compile(r"\b(?i:" + HON + r")\.?\s*[A-Z][a-z]*\.?\s*[A-Z]"
                    r"|\bMs\.?\s*(?!No\b)[A-Z][a-z]+"
                    r"|\b(?i:late)\.?\s*(?i:shri|smt|sh)\b"
                    r"|\b(?i:justice)\.?\s*[A-Z]\."
                    r"|(?i:\b(in r/o|death of|passed away|passing away|obituary|condolence|medals?|awardees?|conferred upon|appointed as|appointment of)\b)")
PERSON_EVENT = re.compile(r"in r/o|death of|passed away|passing away|obituary|condolence|medals?|awardees?|conferred upon|appointed as"
                          r"|appoint|nominat|tenure|\bterm\b|\bcharge\b|director|chairman|chairperson|\bmember\b|retire|ex-gratia|widow"
                          r"|mother|profile|\bvisit\b|announc|resignation|secretary|officer|commissioner|\bceo\b|\bed\b|\bvs\b"
                          r"|in the matter of|minister|empower|detaining authority|magistrate|judge|tribunal consisting|against"
                          r"|in respect of|declaration of|case of|detenu|competent authority|alias|\s@", re.I)
NAMED_LAW = re.compile(r"\b(act|rules?|regulations?|scheme|policy|code|order|ordinance|foundation|university|trust|kshetra|yojana"
                       r"|abhiyan|mission|memorial|dham|mandir|temple|hospital|college|institute|sansthan|marg|sanctuary|park|nagar"
                       r"|corporation|society|wildlife|eco sensitive|gram panchayat|bhawan|bhavan|kendra|vidyalaya|school|museum"
                       r"|stadium|airport|chowk|setu|sagar)\b", re.I)
NAMED_AFTER = re.compile(r"\b(?:Shri|Sh|Smt|Dr|Prof|Bharat Ratna)\.?\s*(?:[A-Z][A-Za-z./]*\s+){0,5}(?:University|Scheme|Yojana|Sanctuary"
                         r"|Park|Hospital|College|Institute|Foundation|Memorial|Nagar|Marg|Corporation|Society|Wildlife|Bird|Trust"
                         r"|Stadium|Airport|Museum|Smarak|Bhawan|Bhavan|Setu|Sagar)\b|commemorative coin", re.I)


def names_person(t):
    """True when a title names a person (same rule as the 2026-12-19 database sweep)."""
    if not PERSON.search(t) or NAMED_AFTER.search(t):
        return False
    return not (NAMED_LAW.search(t) and not PERSON_EVENT.search(t))


def not_policy(t):
    if names_person(t):
        return True                               # names a person
    if SKIP_WORDS.search(t) or NOT_POLICY_HARD.search(t):
        return True
    if t.isupper() and len(t.split()) >= 3 and not DOC_WORDS.search(t) and not re.search(r"\b(convention|resolution|council|commission|authority|board)\b", t, re.I):   # capitalised address lists ("GEETA BAL BHARTI SR SEC SCHOOL ...")
        return True
    if (not re.search(r"[^\W\d_]{3,}", t) and not re.search(r"[\u0900-\u0dff]|\bg\.?\s?o\.?\b", t, re.I)) or re.match(r"^\s*(act under rules\s*\d*|image \d+|of officials|vopr|corrigendum( \d{4})?|(\d+ )*document \d+)\s*$|.*\bsummit", t, re.I):   # no real title ("2B", "vopr")
        return True
    return bool(NOT_POLICY.search(t) or QOS_FILE.search(t)) and not LEGAL_TEXT.search(t)   # "Energy Conservation (Form and manner of report) Rules" stays


DOC_WORDS = re.compile(
    r"\b(act|rules?|regulations?|notification|circular|order|guideline|policy|scheme|sop|standard operating|"
    r"manual|framework|master direction|master circular|advisory|gazette|office memorandum|o\.?m\.?|"
    r"amendment|ordinance|bye-?law|standard|procedure|instruction|direction|code|norms|charter|"
    r"g\.?s\.?r\.?|s\.?o\.?\s*\d|faq|handbook|guidance|protocol)\b", re.I)
SKIP_WORDS = re.compile(
    r"\b(tender|e-?tender|corrigendum to tender|bid|rfp|eoi|expression of interest|auction|recruitment|vacanc|"
    r"walk-?in|interview|result|admit card|answer key|merit list|shortlist|selection list|transfer(?! of property|\)? (and posting )?(policy|rules))|posting(?!\)? (policy|rules))|"
    r"(?<!investment )(?<!export )(?<!industrial )(?<!tourism )(?<!trade )promotion(?! (policy|act|rules|council|board))|seniority(?! rules)|deputation(?! rules)|apar|leave(?!\)? (rules|policy))|salary slip|photo|gallery|video|newsletter|annual report|"
    r"monthly report|minutes of|agenda|press note|brochure|calendar|holiday|telephone|directory|who'?s who|"
    r"citizen'?s charter|rti|award|felicitation|quiz|competition|hindi pakhwada|swachhta pakhwada|yoga day|"
    r"empanelment|pay bill|cash book|dak|condolence|obituary|office order|allocation of work|work allocation|"
    r"charge of the post|relieving|joining report|gigw|stqc|compliance statement|website policy|hyperlink|"
    r"copyright policy|privacy policy|accessibility|cyber security policy|sitemap|feedback|filling up|"
    r"advertisement|annual reports?|cpio|press releases? archived|faculty declaration|blacklist|magazine|coffee table book|summit|district industries cent(re|er)|meeting notice|type approval certificate|economic survey|budget (in brief|speech)|statistical? (hand ?book|report)|annual statistic|census (of|report)|[a-z]+ census report|annual administration report|economy in figures|price trends|input survey|minutes of (the )?meeting|annual progress report|revision petition|zoom meeting|rank ?list|request for proposals?|notice inviting tenders?|e-?tendering|press releases?|presentation by|presentation on|\bppt\b|workshop held|conference held|selected candidates|shortlisted)\b|^\s*mom of |^\s*(engagement of (retired|consultants?|young professionals?|legal|accountant)|hiring of) |^\s*(release order|annual accounts?|gia released|approval of resolution plan|annexures?\s*:|status of (implementation|approved)|state-wise numbers|do letter to|monthly summary)\b|prime minister.s speech|^\s*(apply online|no fees required|enclosures|fees required)\s*:|^\s*in the matter of |^\s*(construction|renovation|repair(ing)?) of |^\s*(\d+\.)?\s*(petition|application) (no\.|under|for)|^\s*approval under section \d|^\s*vc no\.? ?\d|^\s*download (shri|smt|ms|mr|dr|appointment order)\b|extension of (the )?term of (office of )?(shri|smt|ms|dr)|gramoday sankalp|^\s*review petition |^\s*petition seeking |^\s*nomination of (shri|smt|ms|mr|dr)\b|^\s*filling up ?the post|^\s*poster\b|hack[a-z]*thon winners|minister announces|^\s*update on indian port sector|^\s*citizen charter\b|list of resource (persons|institutes)|presentation made by|affidavit format|^\s*corrigendum\s*$|\buser manual\b|^\s*news\s*/\s*updates|^\s*project profile\s*$|^\W*([\w-]+\s+)?order(\s*no\.?)?\s*[\w/-]*,?\s+order(\s*no\.?)?\s*[\w/-]*\s*(secretariat\s*)?[(,]|citizen.?s? charter|^\s*appointment of (shri|smt|sh\.?|dr\.?)\s|vehicle allowance|^\s*notice\s*:-(?!.*(draft|comment|suggestion|objection))|document verification|waitlisted|medical advance|salary bills|monthly visit of|performance appraisal reports?|program schedule|duty in disaster control room|compulsory retirement|revision of fixed pay|ad-hoc bonus|productivity linked bonus|^\s*form [a-z0-9]{1,3}\s*$|_gp_\S*report|^\s*union minister|^\s*statistics of |(^|\s)m/s\b|^\s*(sch|ord)\(\d{4}\)|कार्यालय आदेश|स्थानांतरण"
    # policies only: no discussion or consultation material, drafts for comment, or individual case orders
    r"|discussion paper|consultation paper|explanatory memorandum|study material|statement of objects|"
    r"\bpetition no\.?\s*\d|\bresolution plan\b|\bcp\s*\(ib\)|civil appeal no|\bvs\.?\s|\bversus\b|students? admitted|provisional list|"
    r"^\s*draft\b|\bdraft (rules|regulations|policy|notification|amendment|guidelines|bill|scheme)\b|comments? (are )?(solicited|invited)", re.I)
GENERIC_LINK = re.compile(r"^\s*(download|view|click here|here|pdf|read more|more|details|open|link|\(?\d+(\.\d+)?\s*(kb|mb)\)?|english|hindi|file)\s*$", re.I)
FILE_HOST = re.compile(r"(^|\.)s3waas\.gov\.in$", re.I)   # NIC's shared file servers for ministry websites
DOC_EXT = re.compile(r"\.(pdf|docx?|odt)(\?|#|$)", re.I)
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


STRONG_TITLE = re.compile(r"\b(national|state)?\s*(policy|policies|act,? (19|20)\d\d|rules,? (19|20)\d\d|regulations,? (19|20)\d\d|code on|guidelines?|"
                          r"framework|standard operating procedure|scheme guidelines|operational guidelines|master circular|notification|amendment)\b", re.I)
GOOD_FILE_PATH = re.compile(r"act|rule|polic|notif|circular|guideline|gazette|regulat|code|order|sop|framework|amend|scheme", re.I)
BAD_FILE_PATH = re.compile(r"tender|annual.?report|recruit|result|advt|advertis|vacanc|minutes|newsletter|budget|photo|gallery|press|speech|"
                           r"brochure|calendar|telephone|contact|whos.?who|organogram|rti|award|quiz|poster|invitation|merit|interview", re.I)


SMALL_WORDS = {"of", "the", "and", "for", "in", "on", "to", "a", "an", "by", "with", "under", "or", "at", "from", "its", "as", "into"}
NOT_A_HEADING = re.compile(r"keywords?\s*:|\bsee rule|inter-?alia|\bcall\b|call for|report\b|\bregister|@|https?:|www\.|\bsection\b|\bpers\.|"
                           r"responsible for|has been|is hereby|shall\b|\bwhereas\b", re.I)


def heading_like(t):
    """True when a line reads like a document's title, not a sentence or fragment from its body."""
    t = t.strip()
    words = re.findall(r"[A-Za-z][\w'’&/-]*", t)
    if not (3 <= len(words) <= 22) or NOT_A_HEADING.search(t) or "__" in t or re.match(r"^(chapter|annex|appendix|table|part|schedule|no\b|\d+\s*[.)])", t, re.I):
        return False
    if not re.match(r"^[A-Z0-9\"“]", t) or re.search(r"[,;:(\-–]$", t) or words[-1].lower() in SMALL_WORDS:
        return False
    if t.count("(") != t.count(")"):
        return False
    big = [w for w in words if w.lower() not in SMALL_WORDS]
    return bool(big) and sum(1 for w in big if w[0].isupper() or w[0].isdigit()) / len(big) >= 0.7


def pdf_title(data):
    """A document's own title: its PDF metadata title, else a clear heading on its first page. None when neither reads like one."""
    try:
        import io
        from pypdf import PdfReader
        rd = PdfReader(io.BytesIO(data))
        meta = ((rd.metadata or {}).get("/Title") or "").strip()
        meta = re.sub(r"^(microsoft (word|powerpoint) - |untitled)", "", meta, flags=re.I).strip()
        if len(meta) >= 12 and len(meta.split()) >= 3 and re.search(r"[a-z]{3}", meta) and not looks_like_filename(meta) and not DOC_EXT.search(meta) and heading_like(meta) and STRONG_TITLE.search(meta):
            return tidy(meta)[:300]
        text = (rd.pages[0].extract_text() or "")[:3000] if rd.pages else ""
    except Exception:
        return None
    lines = [re.sub(r"\s+", " ", x).strip() for x in text.splitlines()]
    for i, ln in enumerate(lines[:40]):
        if 15 <= len(ln) <= 200 and STRONG_TITLE.search(ln) and heading_like(ln) and re.search(r"[a-z]{3}", ln, re.I) and not re.match(r"^(no\.|f\.? ?no|dated|to|subject\s*:?\s*$)", ln, re.I):
            t = ln
            if i + 1 < len(lines) and 3 <= len(lines[i + 1]) <= 60 and re.match(r"^[\(\[]?(19|20)\d\d|^\d{4}$|^[\w ,&-]+(19|20)\d\d\)?$", lines[i + 1]):
                t += " " + lines[i + 1]      # a heading broken over two lines ("National Policy on ..." / "2015")
            return tidy(re.sub(r"^\s*(subject|sub)\s*[:.-]\s*", "", t, flags=re.I))[:300]
    return None


def norm_url(u):
    """Compare file addresses loosely: scheme, www., case of host and %-encoding do not matter."""
    p = urllib.parse.urlparse(u.strip())
    host = (p.hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    return host + urllib.parse.unquote(p.path).replace(" ", "%20").rstrip("/") + ("?" + p.query if p.query else "")


class Site:
    def __init__(self, src):
        self.src = src
        self.base = src["url"]
        self.host = urllib.parse.urlparse(self.base).hostname.lower()
        self.root = ".".join(self.host.split(".")[-3:]) if self.host.endswith((".gov.in", ".nic.in", ".org.in")) else ".".join(self.host.split(".")[-2:])
        self.delay = DEFAULT_DELAY
        self.last = 0.0
        self.robots = None
        self.lock = threading.Lock()
        self.log = []
        self.ctx = CTX
        self.chain_fixed = False
        self.render = bool(src.get("render"))
        self.archive = src.get("via") == "archive"   # site refuses servers outside India: read the Internet Archive's saved copies
        self.snaps = {}                                # official URL -> timestamp of the saved copy that was read
        self.cdx = None                                # official file URLs with a recent saved copy (one lookup per site)
        self.page = None

    def same_site(self, url):
        h = (urllib.parse.urlparse(url).hostname or "").lower()
        return h == self.root or h.endswith("." + self.root)

    def allowed(self, url):
        try:
            return self.robots is None or self.robots.can_fetch(UA, url)
        except Exception:
            return True

    def fetch(self, url, want_bytes=None, timeout=60):
        url = safe_url(url)
        if self.archive:
            return self.fetch_archived(url, want_bytes, timeout)
        if self.render and not want_bytes and not DOC_EXT.search(url):
            return self.fetch_rendered(url)
        try:
            return self._fetch(url, want_bytes, timeout)
        except urllib.error.URLError as e:
            if "UNSAFE_LEGACY_RENEGOTIATION" in str(e) and not getattr(self, "legacy_tls", False):
                # an old server that needs the legacy TLS handshake (certificate still fully verified)
                self.legacy_tls = True
                self.ctx = ssl.create_default_context(cafile=os.environ.get("CA_BUNDLE") or None)
                self.ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
                return self._fetch(url, want_bytes, timeout)
            if re.search(r"unable to get (local )?issuer", str(e)) and not self.chain_fixed:
                self.chain_fixed = True
                self.fix_chain(urllib.parse.urlparse(url).hostname)
                return self._fetch(url, want_bytes, timeout)
            raise

    def fix_chain(self, host):
        """The server sent an incomplete certificate chain. Download the missing intermediate
        certificate(s) from the address named in the site's own certificate (AIA), then verify the
        full chain against the normal trusted roots. Verification is never switched off."""
        try:
            from cryptography import x509
            from cryptography.hazmat.primitives import serialization
            from cryptography.x509.oid import AuthorityInformationAccessOID, ExtensionOID
            cert = x509.load_pem_x509_certificate(ssl.get_server_certificate((host, 443), timeout=30).encode())
            pems = []
            for _ in range(3):
                try:
                    aia = cert.extensions.get_extension_for_oid(ExtensionOID.AUTHORITY_INFORMATION_ACCESS).value
                except x509.ExtensionNotFound:
                    break
                urls = [d.access_location.value for d in aia if d.access_method == AuthorityInformationAccessOID.CA_ISSUERS]
                if not urls:
                    break
                with urllib.request.urlopen(urls[0], timeout=30) as r:
                    raw = r.read()
                cert = None
                for loader in (x509.load_der_x509_certificate, x509.load_pem_x509_certificate):
                    try:
                        cert = loader(raw)
                        break
                    except ValueError:
                        pass
                if cert is None:                     # .p7c / .p7b bundle
                    from cryptography.hazmat.primitives.serialization import pkcs7
                    try:
                        bundle = pkcs7.load_der_pkcs7_certificates(raw)
                    except ValueError:
                        bundle = pkcs7.load_pem_pkcs7_certificates(raw)
                    if not bundle:
                        break
                    cert = bundle[0]
                if cert.issuer == cert.subject:
                    break                       # a root: it must already be trusted, never add it
                pems.append(cert.public_bytes(serialization.Encoding.PEM).decode())
            if pems:
                ctx = ssl.create_default_context(cafile=os.environ.get("CA_BUNDLE") or None)
                ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_PARTIAL_CHAIN", 0)   # chain must reach a trusted root
                ctx.load_verify_locations(cadata="".join(pems))
                self.ctx = ctx
                self.log.append(f"added {len(pems)} missing intermediate certificate(s) for {host}")
        except Exception as e:
            self.log.append(f"could not repair certificate chain for {host}: {e}")

    def fetch_rendered(self, url):
        """For sites whose pages are drawn by JavaScript: load the page in headless Chromium
        (same honest user-agent, same politeness delay) and return the rendered HTML."""
        with self.lock:
            wait = self.last + self.delay - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
        if self.page is None:
            from playwright.sync_api import sync_playwright
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
            self.page = self._browser.new_page(user_agent=UA, locale="en-IN")
        resp = self.page.goto(url, wait_until="load", timeout=60000)
        if resp is not None and resp.status >= 400:
            raise urllib.error.HTTPError(url, resp.status, "rendered page error", None, None)
        try:
            self.page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass
        return self.page.url, "text/html", self.page.content().encode("utf-8")

    def _archive_get(self, path, timeout):
        """One polite request to the Internet Archive (shared pace across all sites in this job)."""
        for attempt in range(4):
            with _archive_lock:
                wait = _archive_last[0] + ARCHIVE_GAP - time.time()
                if wait > 0:
                    time.sleep(wait)
                _archive_last[0] = time.time()
            try:
                return urllib.request.urlopen(urllib.request.Request("https://web.archive.org" + path,
                                              headers={"User-Agent": UA, "Accept-Language": "en"}), timeout=timeout, context=CTX)
            except (TimeoutError, ConnectionResetError) as e:
                if attempt < 3:
                    self.log.append("Internet Archive was slow to answer; waiting before trying again")
                    with _archive_lock:
                        time.sleep(120 * (attempt + 1))
                        _archive_last[0] = time.time()
                    continue
                raise
            except urllib.error.HTTPError as e:
                if e.code in (429, 503) and attempt < 3:      # the Archive asks us to slow down
                    with _archive_lock:
                        time.sleep(int(e.headers.get("Retry-After") or 0) or 60 * (attempt + 1))
                    continue
                raise
            except urllib.error.URLError as e:
                if re.search(r"refused|timed out|reset by peer", str(e), re.I) and attempt < 3:   # the Archive pauses or stalls clients that ask too often: wait, all sites together
                    self.log.append("Internet Archive paused us; waiting before continuing")
                    with _archive_lock:
                        time.sleep(180 * (attempt + 1))
                        _archive_last[0] = time.time()
                    continue
                raise

    def _newest_good_capture(self, url):
        """Timestamp of the newest saved copy of this exact address that loaded normally (status 200), within ARCHIVE_MAX_AGE."""
        since = time.strftime("%Y%m%d", time.gmtime(time.time() - ARCHIVE_MAX_AGE * 86400))
        q = "/cdx/search/cdx?" + urllib.parse.urlencode({"url": url, "filter": "statuscode:200", "from": since,
                                                         "fl": "timestamp", "limit": "-1", "output": "json"})
        with self._archive_get(q, 90) as r:
            rows = json.loads(r.read() or b"[]")[1:]
        return rows[-1][0] if rows else None

    def fetch_archived(self, url, want_bytes=None, timeout=90, _hops=0):
        """Read the newest saved copy of an official page or file from the Internet Archive (original bytes, id_ mode).
        Returns the official URL, so links and the site check work as if read directly; refuses copies older than ARCHIVE_MAX_AGE.
        If the newest copy is an error page (the site refused the Archive that day), the newest copy that loaded is used instead."""
        stamp = time.strftime("%Y%m%d%H%M%S", time.gmtime())
        try:
            r = self._archive_get(f"/web/{stamp}id_/{url}", timeout)
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                raise
            ts = self._newest_good_capture(url)
            if not ts:
                raise urllib.error.HTTPError(url, 404, f"no recent saved copy that loaded (newest was {e.code})", None, None)
            r = self._archive_get(f"/web/{ts}id_/{url}", timeout)
        with r:
            final = r.geturl()
            m = re.match(r"https?://web\.archive\.org/web/(\d{14})id_/(.*)$", final)
            if not m:
                raise urllib.error.URLError(f"unexpected archive address {final[:120]}")
            ts, orig = m.group(1), m.group(2)
            age = (time.time() - time.mktime(time.strptime(ts[:8], "%Y%m%d"))) / 86400
            if age > ARCHIVE_MAX_AGE:
                raise urllib.error.HTTPError(url, 404, f"newest saved copy is {int(age)} days old", None, None)
            ctype = r.headers.get("Content-Type", "")
            data = r.read(want_bytes or 3_000_000)
        if data[:2] == b"\x1f\x8b" and not want_bytes:     # saved exactly as the site sent it: compressed
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        # a tiny page that only forwards the visitor elsewhere on the site (meta refresh or script): follow it once or twice
        if not want_bytes and len(data) < 3000 and _hops < 2 and "html" in ctype:
            m2 = re.search(rb"http-equiv=[\"']?refresh[^>]*url=['\"]?([^'\">\s]+)|(?:window\.|document\.)?location(?:\.href)?\s*=\s*['\"]([^'\"]+)", data, re.I)
            if m2:
                nxt = urllib.parse.urljoin(orig, (m2.group(1) or m2.group(2)).decode("latin-1"))
                if self.same_site(nxt) and nxt != orig:
                    self.log.append(f"saved home page forwards to {nxt}")
                    return self.fetch_archived(safe_url(nxt), want_bytes, timeout, _hops + 1)
        self.snaps[orig] = ts
        self.snaps[url] = ts
        return orig, ctype, data

    def archived_files(self):
        """All document files on this site with a recent, successful saved copy: {normalised url: (timestamp, url)}."""
        if self.cdx is not None:
            return self.cdx
        self.cdx = {}
        since = time.strftime("%Y%m%d", time.gmtime(time.time() - ARCHIVE_MAX_AGE * 86400))
        def query(url, match, mime, days):
            frm = time.strftime("%Y%m%d", time.gmtime(time.time() - days * 86400))
            return "/cdx/search/cdx?" + urllib.parse.urlencode({
                "url": url, "matchType": match, "filter": ["statuscode:200", "mimetype:" + mime],
                "from": frm, "collapse": "urlkey", "fl": "timestamp,original", "output": "json", "limit": "50000"}, doseq=True)
        # Big sites time out on the widest question, so ask narrower ones in turn: whole domain, then this host's PDFs only,
        # then this host's PDFs from the last 200 days.
        tries = [query(self.root, "domain", "application/(pdf|msword|vnd.openxmlformats.*)", ARCHIVE_MAX_AGE),
                 query(self.host, "host", "application/pdf", ARCHIVE_MAX_AGE),
                 query(self.host, "host", "application/pdf", 200)]
        for attempt, q in enumerate(tries):
            try:
                with self._archive_get(q, 240) as r:
                    rows = json.loads(r.read() or b"[]")[1:]
                for ts, orig in rows:
                    k = norm_url(orig)
                    if k not in self.cdx or ts > self.cdx[k][0]:
                        self.cdx[k] = (ts, orig)
                self.log.append(f"Internet Archive has {len(self.cdx)} recent saved document files for {self.root}")
                break
            except Exception as e:
                self.log.append(f"archive file list attempt {attempt + 1} failed: {e}")
                time.sleep(60)
        return self.cdx

    def close(self):
        if self.page is not None:
            try:
                self._browser.close()
                self._pw.stop()
            except Exception:
                pass

    def _fetch(self, url, want_bytes=None, timeout=60):
        with self.lock:
            wait = self.last + self.delay - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
        headers = {"User-Agent": UA, "Accept-Language": "en"}
        if want_bytes:
            headers["Range"] = f"bytes=0-{want_bytes - 1}"
        req = urllib.request.Request(url, headers=headers)
        try:
            r = urllib.request.urlopen(req, timeout=timeout, context=self.ctx)
        except urllib.error.HTTPError as e:
            if e.code != 416 or "Range" not in headers:
                raise
            headers.pop("Range")   # some servers refuse partial downloads; ask for the file normally
            r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout, context=self.ctx)
        with r:
            ctype = r.headers.get("Content-Type", "")
            data = r.read(want_bytes or 3_000_000)
            return r.geturl(), ctype, data

    def load_robots(self):
        rp = urllib.robotparser.RobotFileParser()
        try:
            _, _, data = self.fetch(urllib.parse.urljoin(self.base, "/robots.txt"), timeout=30)
            rp.parse(data.decode("utf-8", "replace").splitlines())
            cd = rp.crawl_delay(UA) or rp.crawl_delay("*")
            if cd:
                self.delay = max(self.delay, min(float(cd), 15.0))
            self.robots = rp
        except Exception:
            self.robots = None


def safe_url(url):
    """Percent-encode non-ASCII characters (e.g. Hindi words in a link) so the request is valid."""
    return urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%~")


def can_render():
    try:
        import playwright  # noqa: F401
        return os.environ.get("NO_BROWSER") != "1"
    except ImportError:
        return False


def text_of(fragment):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\s+", " ", t).strip()


def links_in(page_html, page_url):
    """Yield (absolute_url, link_text, container_text, nearest_heading) for every link on a page."""
    heads = [(m.start(), text_of(m.group(2))) for m in re.finditer(r"<(h[1-5]|caption|legend|strong|b|th)[^>]*>(.*?)</\1>", page_html, re.S | re.I)]
    blocks = []
    for m in re.finditer(r"<(tr|li|p|div class=\"[^\"]*(?:item|row|card|list)[^\"]*\")[^>]*>(.*?)</(?:tr|li|p|div)>", page_html, re.S | re.I):
        blocks.append((m.start(), m.end(), m.group(2)))
    for m in re.finditer(r"<a\b[^>]*href\s*=\s*[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", page_html, re.S | re.I):
        href = html.unescape(m.group(1)).strip()
        if href.lower().startswith(("javascript:", "mailto:", "tel:")):
            continue
        if "#" in href and not re.search(r"#!?/", href):      # in-page anchor: drop the fragment
            href = href.split("#")[0]
            if not href:
                continue
        url = urllib.parse.urljoin(page_url, href)
        ctx = ""
        for s, e, inner in blocks:
            if s <= m.start() < e and len(inner) < 6000:
                ctx = text_of(inner)
        title_attr = re.search(r"title\s*=\s*[\"']([^\"']{6,300})[\"']", m.group(0), re.I)
        ta = title_attr.group(1) if title_attr else ""
        if NOISE_TITLE.search(ta):
            ta = ""
        lt = text_of(m.group(2)) or ta
        head = ""
        for hs, ht in heads:
            if hs < m.start() and m.start() - hs < 20000 and 4 <= len(ht) <= 160 and not LABEL.match(ht) and not TOOLBAR.search(ht):
                head = ht
        yield url, lt, ctx, head


def mostly_hindi(t):
    dev = len(re.findall(r"[\u0900-\u097F]", t or ""))
    lat = len(re.findall(r"[A-Za-z]", t or ""))
    return dev > lat


TOOLBAR = re.compile(r"screen reader|skip to (main )?content|\[at\]|\[dot\]|@\w+\.(com|in|org)|\+A\b|\s-A\s|\blog ?in\b|sign ?in\b|toll free|helpline", re.I)  # site header, not a section heading
LABEL = re.compile(r"^\s*(uploaded|upload date|date|dated|size|file size|download|s\.?\s*no|sr\.?\s*no|sl\.?\s*no|title|subject|description|language|type|year|action|view|details?|archive|new)\b.{0,25}$|:\s*$", re.I)
NOISE_TITLE = re.compile(r"opens? in (a )?new (window|tab)|external (web)?site|file that opens|help section|will open|file size", re.I)
FRAGMENT = re.compile(r"^\s*(\(|first|second|third|fourth|fifth|sixth|\d+(st|nd|rd|th)|amendment|corrigendum|addendum|notification|order|circular|rules?|annexure|part|vol)", re.I)


def looks_like_filename(t):
    t = re.sub(r"[()\[\]\s]+$", "", (t or "").strip())
    return (" " not in t and "_" in t) or bool(re.fullmatch(r"[\w.\-()]+\.(pdf|docx?)", t, re.I))


def tidy(t):
    t = re.sub(r"\(\s*\)|\[\s*\]", " ", t or "")
    return re.sub(r"\s+", " ", t).strip(" -|:,")


def clean_row(ctx):
    c = NOISE_TITLE.sub(" ", ctx or "")
    c = re.sub(r"\(?\s*\d+(\.\d+)?\s*(kb|mb|bytes)\s*\)?", " ", c, flags=re.I)
    c = re.sub(r"\b(download|view|click here|pdf|english|hindi|read more)\b", " ", c, flags=re.I)
    c = re.sub(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\s*$", " ", tidy(c))       # trailing upload date column
    c = re.sub(r"^\s*\d{1,4}[.)]?\s+", "", tidy(c))                        # leading serial number
    return tidy(c)


JUNK_TITLE = re.compile(
    r"^\s*((what'?s new|latest|downloads?|read more|more|view|visibility|public notice|notice|notices|publish(ed)? date|"
    r"published on|post date|regulations?|regulation and amendment|reports?|press release( no\.? ?\d+)?|view details|"
    r"archives?|documents?|others?|miscellaneous|year\s*\d{4}(\s*-\s*\d{2,4})?|\d{4}(\s*-\s*\d{2,4})?)"
    r"[\s:,.\-]*)+$", re.I)
PEOPLE_ORDER = re.compile(
    r"\b(appointment|nomination|re-?appointment|extension of (the )?tenure|additional charge|interim charge|"
    r"assignment of (interim )?charge|upgradation|empanel|consultants?)\b.{0,120}\b(shri|smt|sh\.|ms\.|mr\.|dr\.|director|"
    r"chairman|ceo|md\b|managing director|board|posts?)\b", re.I)


def scrub(t):
    t = re.sub(r"[\"']\s*>.*$", " ", t or "")                       # leaked HTML attribute text
    t = re.sub(r"\b(click here( to)?\s*)?(download|view)\s*(report|file|pdf)?\s*\(\s*[\d.]+\s*(kb|mb)\s*\)", " ", t, flags=re.I)
    t = re.sub(r"\bclick here( to)?( download| view)?( report| file)?\b|\s+'\s*$|\bpdf\s*$", " ", t, flags=re.I)
    t = re.sub(r"\bvisibility\b|\b(view|download)\s*$", " ", t, flags=re.I)
    t = re.sub(r"\(\s*(pdf|doc|docx)?\s*,?\s*[\d.]*\s*(kb|mb)\s*\)", " ", t, flags=re.I)
    t = re.sub(r"साईज\s*:.*$|आकार\s*:.*$", " ", t)
    t = re.sub(r"\s*:\s*-+\s*", ": ", t)
    t = re.sub(r"^\s*acts?\s*&\s*rules?\s*:\s*", "", t, flags=re.I)      # section label stuck to the title
    t = t.strip().strip("'\"‘’“”").strip()                              # quote marks around the whole title          # "Notification:-S.O:257:-Levy" -> "Notification: S.O:257: Levy"
    t = re.sub(r"\(?\s*[\d.]+\s*(किलोबाइट|मेगा\s*बाइट|kb|mb|bytes)\s*\)?", " ", t, flags=re.I)
    t = re.sub(r"\b(accessible version|view details|download)\s*$", " ", t, flags=re.I)
    t = re.sub(r"^\s*(post(ed)? date|publish(ed)?( date| on)?|date of (issue|upload)|uploaded on)\s*:?\s*", "", t, flags=re.I)
    t = re.sub(r"^\s*(language\s*(hindi|english)\s*|digital knowledge corner\s*:\s*)", "", t, flags=re.I)   # state portal labels
    # Delhi portal filing codes: "Act(2026)/8/15 F. 14 (111)/LA-2026/ala1/76-86 THE DELHI ..." -> "THE DELHI ..."
    t = re.sub(r"^\s*(act|egaz|cir|not|ord|sch)\(\d{4}\)/\S*\s+((no\.|f\.|no\.\s*f\.)\s*|\S*[\d/]\S*\s+)*", "", t, flags=re.I)
    t = re.sub(r"^\s*department\s+i/\d+/\d{4}\s+", "", t, flags=re.I)
    t = re.sub(r"\s+(acts|circulars|e-gazette|notifications?|orders)\s+[a-z]+\s*$", "", t, flags=re.I)   # listing category label
    t = re.sub(r"^[“\"]+|[”\"]+$", "", t.strip())
    t = re.sub(r"\s*(:\s*download (policy|act)|pdf\s*·\s*view the document)\s*$", "", t, flags=re.I)   # listing button text
    t = re.sub(r"^\s*(subjects?|navigation|main navigation|document|what's new|all documents|forms|name|circulars/notifications)\s*:\s*", "", t, flags=re.I)
    t = re.sub(r"^\s*\d{4}\.\d{2}\.\d{2}\s+(?=\S)", "", t)   # "2024.05.24 Gazette Notification ..." (date kept separately)
    t = re.sub(r"^\s*(other acts|acts (&|and) policies)\s+", "", t, flags=re.I)
    t = re.sub(r"\s*(-->|»)\s*$|^(form \S+)\s+word$", r"\2", t, flags=re.I)
    t = re.sub(r"\s*(read more\b|\(?\s*(english|hindi)?\s*language\)?\s*size\s*:|size\s*:|last updated on|uploading updated on|updated on\s*[–-]).*$", "", t, flags=re.I)
    # trailing listing date (kept separately as date_issued), unless the title needs it ("... dated 12.03.2024", "up to 31.3.2026")
    m = re.search(r"\s+\d{1,2}[./-]\d{1,2}[./-]\d{4}\s*$", t)
    if m and not re.search(r"\b(dated|dt|date|on|up ?to|upto|as on|of|from|till|to|w\.?e\.?f|effective|for|in|-|–|:)\.?\s*$", t[:m.start()], re.I):
        t = t[:m.start()]
    if "%20" in t and t.count(" ") < 3:
        t = ""
    # "... 2026-10-23 signed-notification-xyz." trailing date + URL-ish filename
    t = re.sub(r"(\b\d{4}-\d{2}-\d{2})\s+\S*(%20|[-_])\S*\.?\s*$", r"\1", t)
    # listing leftovers seen on regulator sites
    t = re.sub(r"^\s*\d{9,}\s*", "", t)                                       # upload timestamp glued to the file name
    t = re.sub(r"^\s*((\d{2} [A-Za-z]{3} \d{4})\s+(notification\s+)?)+-->\s*\d{2} [A-Za-z]{3} \d{4}\s+(notification\s+)?", "", t, flags=re.I)
    t = re.sub(r"^\s*\d{1,2}/\d{1,2}/\d{4}\s+(?=[A-Za-z])", "", t)          # leading listing date
    t = re.sub(r"^\s*(notification\s*/\s*circular number|resources)\s*:\s*", "", t, flags=re.I)
    t = re.sub(r"\(\s*to\s*\)\s*\d{1,2}/\d{1,2}/\d{4}\s+[\d:]+\s*(am|pm)?", " ", t, flags=re.I)
    t = re.sub(r"\(\s*link is external\s*\)|\(\s*[,/]?\s*[,/]\s*\)|\[\s*pdf\s*\]|\(\s*(docx?|pdf)\s*,?\s*\)|\(\s*english\s*/\s*hindi\s*\)", " ", t, flags=re.I)
    t = re.sub(r"(\s/)+\s*$|\(\s*(format|pdf\s*[–-])?\s*$|\s+\d{2}-\d{2}-\d{2}\s*$", "", t.strip(), flags=re.I)
    t = re.sub(r"\(\s*\)", " ", t)
    t = re.sub(r"\s*(\b[A-Z][a-z]{2,4}\.? \d{1,2}, \d{4}\s*)?(general\s+)?open document\s*$", "", t, flags=re.I)   # ICMR listing date + button
    t = re.sub(r"^\s*(([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\s+)+((hindi\s+)?1 \d{1,4} 1\s+)?", "", t, flags=re.I)   # file-store ids (dfpd)
    t = re.sub(r"^\s*\d{4} \d{2} \d{2}\s+|^\s*\d{2}-\d{2}-\d{4}\s+|^\s*\d{2}/[A-Za-z]{3}/\d{4}\s+", "", t)   # leading listing dates
    t = re.sub(r"^\s*(gas projects|exploration and production|other notifications|announcements)\s*:?\s+(?=[A-Z])", "", t, flags=re.I)   # MoPNG section labels
    t = re.sub(r"\s+[—–-]\s*document\s*$|\s*accessible version\s*:.*$|(\s+0)+(\s+1)?\s*$|\s*\(1\)\s*$|\s*\(\s*1,\s*\)", "", t, flags=re.I)
    return tidy(t)


GENERIC_HEAD = re.compile(r"^\s*(policy name|policy|policies|title|subject|description|name|document( name)?|particulars|details|file|view|download)\s*$", re.I)


def title_from_filename(url):
    """Readable title from a descriptive file name ('.../ViewFile?file=4. Jharkhand Electric Vehicle Policy 2022.pdf').
    Returns None for codes like 'PN170224.pdf' or 'doc2024827.pdf'."""
    q = urllib.parse.urlparse(url)
    vals = [v for vs in urllib.parse.parse_qs(q.query).values() for v in vs] + [q.path.rsplit("/", 1)[-1]]
    for v in vals:
        v = urllib.parse.unquote(v)
        if not DOC_EXT.search(v):
            continue
        t = re.sub(r"\.(pdf|docx?|odt)$", "", v.rsplit("/", 1)[-1], flags=re.I)
        t = re.sub(r"[_+]+|%20", " ", t)
        t = re.sub(r"^\s*\d{1,3}\s*[.)-]\s*", "", t).strip()
        if len(t) >= 12 and len(t.split()) >= 3 and re.search(r"[a-z]{3}", t) and not mostly_hindi(t):
            return tidy(t)
    return None


def best_title(link_text, ctx, head=""):
    t = _best_title(link_text, ctx, head)
    for _ in range(3):
        t = scrub(t) if t else t
    if not t or len(t) < 10 or JUNK_TITLE.match(t) or PEOPLE_ORDER.search(t) or mostly_hindi(t):
        return None
    return t[:300]


def _best_title(link_text, ctx, head=""):
    lt = tidy(link_text)
    row = clean_row(ctx)
    # link text is only part of the row's title (title split across links): use the whole row
    if row and lt and lt.lower() in row.lower() and len(row) <= 260 and (len(lt) < 45 or FRAGMENT.match(lt)) and not looks_like_filename(row):
        lt = row
    ctx = tidy(ctx)
    if NOISE_TITLE.search(lt) or looks_like_filename(lt):
        lt = ""
    if not (lt and not GENERIC_LINK.match(lt) and len(lt) >= 8):
        c = NOISE_TITLE.sub(" ", ctx or "")
        c = re.sub(r"\b(download|view|click here|pdf|\(?\d+(\.\d+)?\s*(kb|mb)\)?|english|hindi)\b", " ", c, flags=re.I)
        c = re.sub(r"^\s*\d{1,4}[.)]?\s+", "", re.sub(r"\s+", " ", c)).strip(" -|:")
        lt = c[:300] if len(c) >= 8 and not looks_like_filename(c) else ""
    if not lt:
        return None
    # fragments like "First Amendment Rules, 2023" get the section heading they sit under
    h = re.sub(r"\s+", " ", head or "").strip(" :-")
    if h and (len(lt) < 45 or FRAGMENT.match(lt)) and h.lower() not in lt.lower() and not SKIP_WORDS.search(h) and not mostly_hindi(h):
        lt = f"{h}: {lt}"
    return tidy(lt)[:300]


def find_date(*texts):
    for t in texts:
        if not t:
            continue
        m = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b", t)
        if m:
            d, mo, y = map(int, m.groups())
            if 1 <= mo <= 12 and 1 <= d <= 31 and 1950 <= y <= time.gmtime().tm_year + 1:
                return f"{y:04d}-{mo:02d}-{d:02d}"
        m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[,.]?\s+(\d{4})\b", t, re.I)
        if m:
            d, mo, y = int(m.group(1)), MONTHS[m.group(2).lower()[:3]], int(m.group(3))
            if 1 <= d <= 31 and 1950 <= y <= time.gmtime().tm_year + 1:
                return f"{y:04d}-{mo:02d}-{d:02d}"
    return None


def find_year(*texts):
    for t in texts:
        for m in re.finditer(r"(?<!\d)(19[5-9]\d|20[0-4]\d)(?!\d)", t or ""):
            if int(m.group(1)) <= time.gmtime().tm_year + 1:     # a future year is a typo, not a date
                return int(m.group(1))
    return None


ACT_NAME = re.compile(r"^(the\s+)?[^,]{3,160}\bact\b[\s,.]*(\(.*\))?[\s,.]*(no\.?\s*\d+\s*of\s*)?(\d{4})?[\s.)]*$", re.I)
REFERS_TO_ACT = re.compile(r"\b(under|of|u/s|section|notification|order|appointment|penalty|amendment|rules|regulations)\b.*\bact\b", re.I)


def doc_type(title):
    t = re.sub(r"^\s*\d{1,2}\.\s+|[\s(]+$", "", title.lower())     # "3. Himachal ... Act 1968 (" -> list number and stray bracket
    if re.match(r"^\s*(\d+[/(][\w()./-]*/\d{4}|no\.?\s*f\.|f\.\s*no)", t) or re.search(r"\b(d\.?\s?o\.?\s+letter|do letter)\b", t):
        return "Order"                                          # an office file number or a D.O. letter
    if ACT_NAME.match(t) and not REFERS_TO_ACT.search(t.split(" act")[0] + " act"):
        return "Act"
    for pat, typ in [(r"master direction", "Guidelines"), (r"master circular|circular", "Circular"), (r"\bsop\b|standard operating", "SOP"),
                     (r"amendment", "Amendment"), (r"\bregulations?\b", "Regulations"), (r"\brules?\b", "Rules"), (r"adhiniyam", "Act"),
                     (r"notification|gazette|g\.?s\.?r|s\.?o\.?\s*\d", "Notification"), (r"office memorandum|\bo\.?m\.?\b|\border\b", "Order"),
                     (r"guideline|guidance|advisory|direction|instruction|norms|protocol", "Guidelines"), (r"\bpolicy\b", "Policy"),
                     (r"scheme|yojana|mission|abhiyan", "Scheme"), (r"manual|handbook", "Manual"), (r"framework", "Framework"), (r"faq", "FAQ"),
                     (r"draft", "Draft")]:
        if re.search(pat, t):
            return typ
    return "Other"


def type_with_page_hint(title, page_url):
    """The title's own words first; if they say nothing, the website section it was listed in."""
    t = doc_type(title)
    if t != "Other":
        return t
    p = (page_url or "").lower()
    for pat, typ in [(r"government-orders?|/g\.?o\.?s?[/-]|office-orders?|/orders?([/?#-]|$)", "Order"), (r"circular", "Circular"),
                     (r"notification|gazet", "Notification"), (r"guideline", "Guidelines"), (r"/polic(y|ies)", "Policy")]:
        if re.search(pat, p):
            return typ
    return "Other"


def is_document_url(url, ctype=""):
    return bool(DOC_EXT.search(url)) or "pdf" in ctype or "msword" in ctype or "officedocument" in ctype


def crawl(src, dry=False):
    site = Site(src)
    for alt in src.get("alt", []):                       # the ministry moved to a new address
        try:
            site._fetch(safe_url(site.base), timeout=30)
            break
        except urllib.error.HTTPError:
            break
        except Exception as e:
            if not re.search(r"Name or service not known|No address associated|nodename|getaddrinfo", str(e)):
                break
            site.log.append(f"{site.base} does not resolve; trying {alt}")
            site = Site(dict(src, url=alt))
    site.load_robots()
    try:
        return _crawl(site, src, dry)
    finally:
        site.close()


def _crawl(site, src, dry):
    seeds = [site.base] + src.get("start", [])
    queue, seen_pages, docs = [(u, 0, True) for u in seeds], set(), {}
    dl_by_row = {}   # table row text -> its "download" links that carry no file extension (e.g. Download?id=15)
    max_pages = int(src.get("max_pages", MAX_PAGES))
    skip_pages = re.compile(src["skip_pages"], re.I) if src.get("skip_pages") else None
    skip_titles = re.compile(src["skip_titles"], re.I) if src.get("skip_titles") else None
    t_start = time.time()
    while queue and len(seen_pages) < max_pages and len(docs) < MAX_DOCS:
        if time.time() - t_start > SITE_BUDGET:   # slow sites must not hold up the whole weekly run
            site.log.append(f"stopped page crawl after {SITE_BUDGET}s time budget")
            break
        url, depth, relevant = queue.pop(0)
        if url in seen_pages or not site.same_site(url) or not site.allowed(url):
            continue
        if skip_pages and skip_pages.search(url):     # sections of this site that hold news, staff or budget records
            continue
        seen_pages.add(url)
        try:
            final, ctype, data = site.fetch(url)
            if depth == 0 and data.count(b"<a ") < 10:
                time.sleep(5)
                final, ctype, data = site.fetch(url)
            if depth == 0 and data.count(b"<a ") < 10 and not site.render and can_render():
                site.render = True                   # page is drawn by JavaScript: use a real browser
                site.log.append("homepage has almost no links; switching to headless browser")
                final, ctype, data = site.fetch(url)
        except Exception as e:
            site.log.append(f"page error {url}: {e}")
            continue
        if depth == 0 and url == site.base:
            js = bool(re.search(rb"<noscript>[^<]*(enable|javascript)|id=\"(root|app|__next)\"", data[:200000], re.I))
            site.log.append(f"home {final} type={ctype.split(';')[0]} bytes={len(data)} links={data.count(b'<a ')} js_app={js}")
        if "html" not in ctype and not data[:200].lstrip().lower().startswith((b"<!doctype", b"<html")):
            continue
        page = data.decode("utf-8", "replace")
        page_title = text_of((re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I) or [None, ""])[1])
        page_is_docs = bool(SECTION_WORDS.search(page_title)) or relevant
        for link, lt, ctx, head in links_in(page, final):
            if not (site.same_site(link) or (DOC_EXT.search(link) and FILE_HOST.search(urllib.parse.urlparse(link).hostname or ""))):
                continue
            if (not DOC_EXT.search(link) and site.same_site(link) and "?" in link and re.search(r"download", link, re.I)
                    and len(ctx) >= 10 and re.match(r"^\s*(download|click here.*|view|)\s*$", lt or "", re.I)):
                dl_by_row.setdefault(ctx, [])
                if link not in dl_by_row[ctx]:
                    dl_by_row[ctx].append(link)
            if DOC_EXT.search(link):
                title = best_title(lt, ctx, head)
                if (not title or GENERIC_HEAD.match(title) or title.strip().lower() == (page_title or "").strip().lower()
                        or (head and title == head and GENERIC_LINK.match(re.sub(r"^click here to ", "", lt or "", flags=re.I)))):
                    # an eye icon under a "Policy Name" column, or the page's own heading reused for every file
                    title = title_from_filename(link) or title
                if not title or not_policy(title) or mostly_hindi(title):
                    continue
                if skip_titles and skip_titles.search(title):     # this site's own routine items (e.g. office circulars)
                    continue
                if not (DOC_WORDS.search(title) or (page_is_docs and depth > 0)):
                    continue
                key = re.sub(r"^(https?://[^/:]+):443/", r"\1/", link.split("#")[0])   # same file with an explicit port
                if key not in docs:
                    docs[key] = {"title": title, "url": key, "page": final, "context": ctx[:1200], "page_title": page_title, "row": ctx}
            elif depth < 2 and link not in seen_pages:
                label = lt or ""
                rel = bool(SECTION_WORDS.search(label)) or bool(SECTION_WORDS.search(urllib.parse.urlparse(link).path.replace("-", " ").replace("_", " ")))
                if rel and not SKIP_WORDS.search(label):
                    queue.append((link, depth + 1, True))
        # simple pagination: follow "next" / page=N links on document pages
        if page_is_docs:
            for link, lt, _, _ in links_in(page, final):
                if site.same_site(link) and re.match(r"^\s*(next|›|»|>|\d{1,2})\s*$", lt or "") and re.search(r"page|pg|p=|start=|offset", link, re.I):
                    if link not in seen_pages and len(seen_pages) + len(queue) < max_pages * 2:
                        queue.append((link, depth, True))
    # a "title" shared by many documents on one site is really a section heading or label:
    # use the document's own table row instead, or drop it
    counts = {}
    for d in docs.values():
        counts[d["title"].lower()] = counts.get(d["title"].lower(), 0) + 1
    for k, d in list(docs.items()):
        if counts[d["title"].lower()] >= 3:
            row = scrub(clean_row(d["context"]))
            if len(row) >= 15 and row.lower() != d["title"].lower() and not JUNK_TITLE.match(row) and not mostly_hindi(row) and not not_policy(row):
                d["title"] = row[:300]
            else:
                del docs[k]
    files_listed = []
    if site.archive:
        files_listed = archived_file_docs(site, docs, t_start, dry)
    # verify files (first bytes) — official domain only
    verified = []
    todo = list(docs.values())[:MAX_DOCS]
    k = (time.gmtime().tm_yday // 7) * max(len(todo) // 4, 1) % max(len(todo), 1)   # start at a different point each week, so a time-limited site still gets every file checked over a few weeks
    for d in todo[k:] + todo[:k]:
        if time.time() - t_start > SITE_BUDGET * 1.6:
            site.log.append("stopped file checks at time budget; the rest wait for next week")
            break
        # the link itself first; then, if it opens a viewer page instead of the file,
        # the same table row's own "download" link
        for cand in [d["url"]] + dl_by_row.get(d.pop("row", ""), [])[:2]:
            if not site.allowed(cand):
                continue
            if site.archive:
                hit = site.archived_files().get(norm_url(cand))
                if hit:
                    d["url"], d["snap"] = cand, hit[0]
                    verified.append(d)
                    break
            try:
                final, ctype, head = site.fetch(cand, want_bytes=8, timeout=45)
                ok = head[:5] == b"%PDF-" or head[:4] == b"PK\x03\x04" or head[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
            except urllib.error.HTTPError as e:
                ok = e.code == 416  # range not satisfiable still means the file exists
            except Exception:
                ok = False
            if ok:
                d["url"] = cand
                if site.archive:
                    d["snap"] = site.snaps.get(cand) or site.snaps.get(final)
                verified.append(d)
                break
        if dry and len(verified) >= 15:
            break
    verified += files_listed
    return site, seen_pages, docs, verified


def archived_file_docs(site, docs, t_start, dry):
    """Files the Internet Archive saved from this site recently that the page crawl did not reach (most of these sites are
    JavaScript apps whose saved pages are empty shells). Each file is opened and kept only if its own title reads like a
    policy, Act, rule or guideline."""
    have = {norm_url(d["url"]) for d in docs.values()}
    files = [(ts, orig) for k, (ts, orig) in site.archived_files().items()
             if k not in have and site.same_site(orig) and site.allowed(orig) and not BAD_FILE_PATH.search(urllib.parse.unquote(orig))]
    files.sort(key=lambda f: (not GOOD_FILE_PATH.search(urllib.parse.unquote(f[1])), f[1]))
    limit = 25 if dry else ARCHIVE_FILES
    k = (time.gmtime().tm_yday // 7) * limit % max(len(files), 1)     # a different slice each week, so every file is reached over time
    todo = (files[k:] + files[:k])[:limit]
    out, opened = [], 0
    site.log.append(f"{len(files)} saved files not reached by the page crawl; opening {len(todo)} this run")
    seen_titles = {re.sub(r"[^a-z0-9]+", " ", d["title"].lower()).strip() for d in docs.values()}
    for ts, orig in todo:
        if time.time() - t_start > SITE_BUDGET * 2:
            site.log.append("stopped opening saved files at time budget; the rest wait for next week")
            break
        fname = title_from_filename(orig)
        title = fname if fname and STRONG_TITLE.search(fname) else None
        if not title:
            try:
                with site._archive_get(f"/web/{ts}id_/{orig}", 120) as r:
                    data = r.read(12_000_000)
                opened += 1
            except Exception as e:
                site.log.append(f"saved file error {orig[:100]}: {str(e)[:80]}")
                continue
            if data[:5] != b"%PDF-":
                continue
            title = pdf_title(data) or fname
        key = re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()
        if not title or key in seen_titles or re.search(r"\bhindi\b", title, re.I) or not DOC_WORDS.search(title) or not_policy(title) or mostly_hindi(title) or JUNK_TITLE.match(title):
            continue
        seen_titles.add(key)
        out.append({"title": title, "url": orig, "page": site.base, "context": "", "page_title": "", "snap": ts, "how": "file"})
    site.log.append(f"opened {opened} saved files; {len(out)} read as policies, Acts, rules or guidelines")
    return out


def to_rows(src, verified):
    rows = []
    for d in verified:
        title = re.sub(r"\s+", " ", d["title"]).strip()[:500]
        if src.get("title_from") == "path":       # sites whose link text is only "Amendment of <date>"; folder names the regulation
            parts = [urllib.parse.unquote(x) for x in urllib.parse.urlparse(d["url"]).path.split("/") if x]
            if len(parts) >= 2:
                folder = re.sub(r"^[A-Z]\.?\d+[._]\s*", "", parts[-2]).replace("_", " ")
                stem = re.sub(r"\.\w+$", "", parts[-1]).replace("_", " ")
                title = f"{src.get('title_prefix', '')}{folder} – {stem}".strip()[:500]
        if type_with_page_hint(title, d["page"]) == "Draft":     # drafts for comment are not policies in force
            continue
        date = find_date(title, d["context"], d["url"])
        year = int(date[:4]) if date else find_year(title, d["url"])
        sectors = list(dict.fromkeys(src.get("sectors", []) + [s for s in sectors_for(src["name"], title) if s != "governance-law" or not src.get("sectors")]))
        rows.append({
            "policy_id": "cr-" + hashlib.sha1(d["url"].encode()).hexdigest()[:20],
            "title": title,
            "instrument_type": type_with_page_hint(title, d["page"]),
            "sector_ids": sectors,
            "ministry": src["name"],
            "issuing_body": src["name"],
            "gazette_ref": None,
            "year": year,
            "date_issued": date,
            "status": "Unknown",
            "summary": None,
            "keywords": [src["name"]],
            "official_url": d["url"],
            "trust_level": "official_listing",
            "verification": ({"source": f"{src['name']} ({urllib.parse.urlparse(src['url']).hostname})",
                             "listed_on": d["page"], "listed_on_title": d["page_title"][:200],
                             "content_checked": True, "check_method": "Listed on the official website under this title; file confirmed to be a document"}
                             if not d.get("snap") else
                             {"source": f"{src['name']} ({urllib.parse.urlparse(src['url']).hostname})",
                              "listed_on": d["page"], "listed_on_title": d["page_title"][:200], "content_checked": True,
                              "confirmed_by": "archive", "archive_date": f"{d['snap'][:4]}-{d['snap'][4:6]}-{d['snap'][6:8]}",
                              "archive_copy": f"https://web.archive.org/web/{d['snap']}/{d['url']}",
                              "check_method": ("This ministry's website does not answer servers outside India. The listing and the file were read "
                                               "from the Internet Archive's saved copy of the official site, dated "
                                               f"{d['snap'][6:8]}-{d['snap'][4:6]}-{d['snap'][:4]}; the link opens the official website.")
                                              if d.get("how") != "file" else
                                              ("This ministry's website does not answer servers outside India. The Internet Archive saved this file "
                                               f"from the official website on {d['snap'][6:8]}-{d['snap'][4:6]}-{d['snap'][:4]}; the title was read from "
                                               "the document itself. The link opens the official website.")}),
            "source_system": "crawler",
            "source_record_id": d["url"],
            "jurisdiction": src.get("jurisdiction", "Central"),
        })
    return rows


ALT_ROUTE = ("This ministry's Acts and Rules are still in AskGov from India Code. Its circulars and guidelines "
             "can be read directly on its website; we are adding PIB press releases and the e-Gazette as further sources.")


def site_status(src, rep):
    """Plain-language coverage status for the public Coverage page."""
    errs = " | ".join(rep.get("errors") or []) + " " + (rep.get("error") or "")
    up = rep.get("uploaded", 0) or 0
    row = {"source_id": src["id"], "name": src["name"], "url": src["url"], "sectors": src.get("sectors", []),
           "pages": rep.get("pages"), "candidates": rep.get("candidates"), "uploaded": up, "detail": errs.strip()[:500] or None,
           "alternative": None}
    if up and rep.get("via_archive"):
        row.update(status="covered" if up >= 20 else "partial",
                   reason="This website does not answer servers outside India, so every week we read the Internet Archive's recent saved "
                          "copies of it (never older than about a year). Each document links to the official website; the date of the "
                          "saved copy we checked is shown with it.")
    elif up >= 20:
        row.update(status="covered", reason="Documents are collected from this site automatically every week.")
    elif up > 0:
        row.update(status="partial", reason="Only a few documents could be collected; most of this site's lists are in a format our crawler can't read yet.")
    elif re.search(r"HTTP Error 403|Forbidden", errs):
        row.update(status="blocked", reason="The site refuses automated requests from our servers (it returns 'access forbidden'). We respect that and do not disguise our crawler.", alternative=ALT_ROUTE)
    elif re.search(r"expired|self-signed|self signed", errs):
        row.update(status="certificate", reason="The site's security certificate is expired or self-signed, so we cannot confirm that its files are genuine.", alternative=ALT_ROUTE)
    elif rep.get("pages") == 0:
        row.update(status="robots", reason="The site asks automated tools not to index it (robots.txt). We respect that.", alternative=ALT_ROUTE)
    elif re.search(r"timed out|unreachable|reset by peer|refused|Name or service not known|No address|getaddrinfo|50[234]", errs):
        row.update(status="unreachable", reason="The site did not respond to our servers. Many government sites block traffic from outside India.", alternative=ALT_ROUTE)
    else:
        row.update(status="needs_work", reason="The site loads, but its document lists are built in a way our crawler can't read yet. We are working on it.", alternative=ALT_ROUTE)
    return row


def main():
    args = sys.argv[1:]
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    dry = "--dry-run" in args
    report_path = args[args.index("--report") + 1] if "--report" in args else None
    cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))
    sources = [s for s in cfg["sources"] if not only or s["id"] in only]
    if "--archive-part" in args:       # "i/n": the i-th of n parallel jobs that read blocked sites from saved copies
        i, n = map(int, args[args.index("--archive-part") + 1].split("/"))
        sources = [s for s in sources if s.get("via") == "archive"][i::n]
    elif not only:
        sources = [s for s in sources if s.get("via") != "archive"]   # those run in their own job
    if not dry:
        import load_indiacode as L
    report = {}

    def run(src):
        t0 = time.time()
        try:
            site, pages, docs, verified = crawl(src, dry)
        except Exception as e:
            report[src["id"]] = {"error": str(e)}
            print(f"[{src['id']}] FAILED: {e}", flush=True)
            return
        rows = to_rows(src, verified)
        uploaded = 0
        if not dry and rows:
            for i in range(0, len(rows), 50):
                L.rpc("ingest_policies", {"token": L.env("INGEST_TOKEN"), "rows": rows[i:i + 50], "source": "crawler"})
            uploaded = len(rows)
        report[src["id"]] = {"via_archive": site.archive, "pages": len(pages), "candidates": len(docs), "verified": len(verified), "uploaded": uploaded,
                             "seconds": round(time.time() - t0), "errors": site.log[:5],
                             "sample": [r["title"] for r in rows[:5]]}
        if not uploaded:
            for line in site.log[:4]:
                print(f"  [{src['id']}] {line[:300]}", flush=True)
        print(f"[{src['id']}] pages={len(pages)} candidates={len(docs)} verified={len(verified)} uploaded={uploaded} ({round(time.time() - t0)}s)", flush=True)
        if dry:
            for r in rows[:8]:
                print(f"     {r['instrument_type']:<12} {r['date_issued'] or r['year'] or '':<10} {r['title'][:90]}")

    with ThreadPoolExecutor(max_workers=int(os.environ.get("SITE_WORKERS", "6"))) as ex:
        list(ex.map(run, sources))
    if report_path:
        json.dump(report, open(report_path, "w"), indent=1, ensure_ascii=False)
    if not dry:
        rows = [site_status(src, report[src["id"]]) for src in sources if src["id"] in report]
        try:
            L.rpc("ingest_source_status", {"token": L.env("INGEST_TOKEN"), "rows": rows})
        except SystemExit as e:
            print("could not save coverage status:", e, flush=True)
    total = sum(v.get("uploaded", 0) for v in report.values())
    print("TOTAL uploaded:", total, "| sites with documents:", sum(1 for v in report.values() if v.get("verified")), "/", len(report))


if __name__ == "__main__":
    main()
