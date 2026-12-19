"""Gazette of India (egazette.gov.in): every Act, rule, regulation and government resolution published by each
ministry, read from the Gazette's own search, one ministry and one year at a time.

The Gazette is the official record: a central Act, rule or regulation has legal force only once published in it.
Its search pages are ASP.NET forms, so they are read in a headless browser, the same way a person uses them:
home page -> Search -> Search by Ministry -> ministry, 'Date Wise', 1 Jan - 31 Dec -> Submit -> page through results.
The crawler names itself (AskGovIndiaBot) and pauses between pages.

Kept: Part I-Section 1 (resolutions: national policies are published here), Part II-Section 1 (Acts),
Part II-Section 3(i) (rules, regulations and statutory notifications), Part II-Section 4 (defence rules),
Part III-Section 4 (regulations of statutory bodies), and Part II-Section 3(ii) orders whose subject names rules,
regulations, a policy, a scheme or a code. Not kept: land acquisition, appointments, delegations, exchange rates,
tariff values, securities auctions, corrigenda, drafts and similar routine notices.

Usage: crawl_gazette.py --year 2025 [--part 0/3] [--only "Labour"] [--max-ministries N] [--dry-run] [--report r.json]
"""
import datetime, hashlib, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as C

HOME = "https://egazette.gov.in/"
PAUSE = float(os.environ.get("GAZETTE_PAUSE", "2.5"))
BUDGET = float(os.environ.get("GAZETTE_BUDGET", str(5.5 * 3600)))

KEEP_PARTS = re.compile(r"^Part I-Section 1$|^Part II-Section 1$|^Part II-Section 3-Sub-Section \(i\)$|^Part II-Section 4$|^Part III-Section 4$", re.I)
ORDERS_PART = re.compile(r"^Part II-Section 3-Sub-Section \(ii\)$|^Part II-Section 3$", re.I)
POLICY_WORDS = re.compile(r"\b(rules?|regulations?|policy|scheme|code|act,? (19|20)\d\d|amendment|order,? (19|20)\d\d|guidelines|standards?|bye-?laws?|framework|resolution)\b", re.I)
ROUTINE = re.compile(
    r"\bdraft\b|corrigend|errat|acquisition|acquire|\b3a\b|\b3d\b|\b3g\b|section 3\s?a|section 3\s?d|section 20\s?[ae]|\barul\b|right of user|"
    r"land (for|in|to be)|appoint|nominat|delegat|authoris|authoriz|exchange rate|tariff value|auction|government stock|\bg-?secs?\b|"
    r"commemorative coin|\bcoin\b|transfer of|posting|retire|vacanc|recruitment rules for the post|tribunal|\bpresiding officer|"
    r"holiday|exemption to m/s|in respect of m/s|\bm/s\b|extension of (term|tenure)|constitution of (the )?.{0,60}(committee|board|council)|"
    r"rescind|supersession of notification|publication of (the )?notification|notification under section|"
    r"election|bye-election|delimitation order|polling|nodal officer|"
    r"recruitment rules|\bposts?\b.*\brules\b|\bsamiti\b|hindi salahkar|"
    r"(coverage|implementation) of (the )?esi scheme in|extension of (the )?esi|"
    r"\bexempt|\bpus\b|declares? .{0,40}public utility|"
    # Finance: notices that apply to one taxpayer, one fund or one imported product
    r"in the case of|u/s 10\(23fe\)|u/s 80g|\b80g\b|\banti.?dumping\b|\badd on\b|\bmtr of\b|\bcvd\b|countervailing|safeguard duty|"
    r"special court|\bitr\b|form no\.?\s*\d|^\s*in exercise of the powers conferred|notification of securities|"
    r"seeks to (further )?amend notification|^\s*notif(ication)? \d+ of \d+|amending list|"
    r"\bgroup [abc]\b.{0,20}\bposts?\b|rule 10 ?\(4\)|official languages? \(use", re.I)
CASED = re.compile(r"\bADD\b|\bCustoms ADD\b")       # "ADD" = anti-dumping duty, in capitals
ROUTINE2 = re.compile(
    r"^in pursuance of sub ?-?rule|bureau of indian standards hereby makes|^in partial modification"
    r"|final finding|sunset review|\bssr\b|minimum import price|\bmip\b|anti.?subsid"
    r"|cadre strength|\b(ias|ips|ifs)\b.*(pay|cadre|fixation)|officer.*(service|amendment) regulation|stenographer"
    r"|library and information officer|standard input output norm|\bsions?\b|^amendment to public notice"
    r"|^this gazette may contain|^(in pursuance of|in terms of|in exercise of the powers vested|whereas,|regulatory fssai in exercise)"
    r"|^notification of o/o|^notifying offices|\bOL Act\b|^rrs? for|\bldce\b|balance sheets?|secretary to coal controller|unscr"
    r"|^publication of extra ordinary notifi|list of officers|shall exercise the powers?|report of (the )?inquiry"
    r"|constitutes? an? .{0,60}(committee|board|council)"
    r"|having considered the application|^in (the )?exercise of (the )?powers|^in the notification of|^published in the gazette"
    r"|^submission of documents|examination rules|\bexam(ination)?\b.{0,30}(notification|rules)|\bldce\b|^addendum to|\brrs?\b for the post"
    r"|redesignation of|\bposts? as\b|adjudicating officers?|\baward\b|salah?akar|interest rate on|abeyance of public notice"
    r"|preliminary findings?|safeguard investigation"
    r"|passing away|obituary|correction is hereby made|^publication of extra ?ordinary notifi|initiation.{0,30}investigation"
    r"|examiner of electronic evidence|designating officers|permanent mission of india|competitive examination"
    r"|^the .{0,80}, constituted under|^having regard to|hereinafter (also )?referred|^(the |whereas the )?designated authority \(?hereinafter|^m ?/? ?s\b|^ms\b"
    r"|mid.?term review|^(and )?whereas|government securities|stock will be sold|notifies the (sale|issue)|\bmedals?\b"
    r"|death of|profound sorrow|^an? application (was|has been)", re.I)
BARE_ACT = re.compile(r"^the (?!.*\b(notification|under|commencement|regarding|modification|amendment in|extension|schedule|section|"
                      r"notice|rules|order)\b)[\w'’ ,()&-]+ act,? \d{4}( \(\d+ of \d{4}\))?,?$", re.I)
NOT_GOVT = re.compile(r"university|institute of technology|\biit\b|\biim\b|\bnit\b", re.I)
RAIL_LAND = re.compile(r"level crossing|\blc no|\b(7a|20 ?e|20 ?f|20a)\b|land schedule|\brob\b|special railway project|railway land", re.I)
COMMITTEE = re.compile(r"\bcommittee\b|\bcommission\b|\btask force\b|\bworking group\b|\bboard\b|\bcouncil\b", re.I)
RULE_WORDS = re.compile(r"\b(rules?|regulations?|policy|code|act|scheme|guidelines)\b", re.I)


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


def clean(t):
    return re.sub(r"\s+", " ", t or "").strip()


def title_of(subject):
    """'Wage Rules ( , , , ...)' or 'X (New Gazette, Impacted Rule : ...)' -> 'Wage Rules' / 'X'."""
    t = re.split(r"\s*\((New Gazette|Change in Substance|Amendment Gazette|\s*,)", subject)[0]
    return clean(t).rstrip(" .")[:400]


def pdf_url(gid, issued):
    """CG-DL-E-31122025-268946 issued 30-Dec-2025 -> https://egazette.gov.in/WriteReadData/2025/268946.pdf.
    The folder is the year of the ISSUE date (checked by pressing the site's own Download button)."""
    m = re.search(r"-(\d{8})-(\d+)$", gid)
    if not m:
        return None
    year = issued[-4:] if re.search(r"\d{4}$", issued or "") else m.group(1)[-4:]
    return f"https://egazette.gov.in/WriteReadData/{year}/{m.group(2)}.pdf"


def to_iso(d):
    try:
        return time.strftime("%Y-%m-%d", time.strptime(d, "%d-%b-%Y"))
    except Exception:
        return None


def keep(row):
    part, title = row["part"], row["title"]
    if names_person(title):
        return False                              # names a person
    if not title or ROUTINE.search(title) or CASED.search(title) or (len(re.findall(r"[A-Za-z]{2,}", title)) < 3 and not RULE_WORDS.search(title)):
        return False                              # routine notice, or a subject too short to name the document ("COW")
    if ROUTINE2.search(title) or NOT_GOVT.search(row.get("ministry", "")) or ("ailway" in row.get("ministry", "") and RAIL_LAND.search(title)):
        return False                              # standards lists, trade-remedy cases, staff pay/cadre, railway land
    if COMMITTEE.search(title) and not RULE_WORDS.search(title):
        return False                              # a committee or board being set up, not a rule or policy
    if KEEP_PARTS.search(part):
        return True
    return bool(ORDERS_PART.search(part) and POLICY_WORDS.search(title))


class Gazette:
    def __init__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch()
        self.page = self.browser.new_page(user_agent=C.UA)
        self.dialogs = []
        self.page.on("dialog", lambda d: (self.dialogs.append(d.message), d.accept()))
        self.page.set_default_timeout(120000)

    def close(self):
        self.browser.close()
        self._pw.stop()

    def nav(self, action):
        try:
            with self.page.expect_navigation(timeout=240000):
                action()
        except Exception:
            pass                                 # a search with no result shows a dialog and stays on the page
        time.sleep(PAUSE)

    def open_ministry_search(self):
        self.page.goto(HOME, timeout=180000)
        time.sleep(PAUSE)
        self.nav(lambda: self.page.click("#sgzt"))
        self.nav(lambda: self.page.click("#btnMinistry"))

    def ministries(self):
        self.open_ministry_search()
        return [clean(o.inner_text()) for o in self.page.query_selector_all("#ddlMinistry option")][1:]

    def rows_on_page(self):
        out = []
        for tr in self.page.query_selector_all("#gvGazetteList tr"):
            cells = [clean(td.inner_text()) for td in tr.query_selector_all("td")]
            if len(cells) < 9 or not re.match(r"^\d+\.?$", cells[0]):
                continue
            gid = next((c for c in cells if re.search(r"^C[GS]-[A-Z]{2}-[EW]-\d{8}-\d+$", c)), None)
            old = next((c for c in cells if re.search(r"^NOT available \(\s*\d+\s*\)$", c)), None)
            if not (gid or old):
                continue
            i = cells.index(gid or old)
            if old:                                # older gazettes have no gazette ID, only the site's own number
                gid = "Gazette no. " + re.search(r"\d+", old).group(0)
            # columns: S.No, Ministry, Department, Office, Subject, [Category], Part & Section, Issue Date, Publish Date, Gazette ID, Download
            part = next((c for c in cells[4:i] if re.match(r"^(Part|CSL|No Part)", c)), "")
            out.append({"ministry": cells[1], "department": cells[2], "office": cells[3], "subject": cells[4],
                        "title": title_of(cells[4]), "part": part, "issued": cells[i - 2], "published": cells[i - 1],
                        "gid": gid, "category": cells[5] if cells[5] in ("Extra Ordinary", "Weekly") else "",
                        "button": f"#gvGazetteList_imgbtndownload_{len(out)}", "url": None})
        return out

    def next_page(self, n, first_gid):
        """Click the pager link for page n (or the '...' link that shows the next block of pages), then wait until
        the table shows different gazettes. False when there is no such link or the table did not change."""
        links = self.page.query_selector_all("#gvGazetteList a")
        target = next((a for a in links if clean(a.inner_text()) == str(n)), None)
        if target is None:
            dots = [a for a in links if clean(a.inner_text()) == "..."]
            target = dots[-1] if dots else None
        if target is None:
            return False
        self.nav(lambda: target.click())
        for _ in range(60):
            rows = self.rows_on_page()
            if rows and rows[0]["gid"] != first_gid:
                return True
            time.sleep(1)
        return False

    def download_url(self, button):
        """Older gazettes: press the row's Download button, as a reader would, and note the PDF address it opens."""
        seen = []
        grab = lambda rq: seen.append(rq.url) if "/WriteReadData/" in rq.url else None
        self.page.context.on("request", grab)
        try:
            with self.page.context.expect_page(timeout=45000) as pop:
                self.page.click(button)
            pg = pop.value
            for _ in range(20):
                if seen:
                    break
                time.sleep(0.5)
            pg.close()
        except Exception:
            pass
        finally:
            self.page.context.remove_listener("request", grab)
        time.sleep(PAUSE)
        return seen[0] if seen else None

    def search_year(self, ministry, year, deadline):
        """All gazettes of one ministry in one year, every result page."""
        self.dialogs.clear()
        self.open_ministry_search()
        self.page.select_option("#ddlMinistry", label=ministry)
        time.sleep(PAUSE)
        self.page.check("#rdb_Option_1")
        time.sleep(PAUSE)
        self.page.wait_for_selector("#txtDateFrom", state="attached", timeout=60000)
        self.page.evaluate("([a,b]) => {document.getElementById('txtDateFrom').value=a; document.getElementById('txtDateTo').value=b;}",
                           [f"01-Jan-{year}", min(datetime.date(year, 12, 31), datetime.date.today()).strftime("%d-%b-%Y")])
        self.nav(lambda: self.page.click("#ImgSubmitDetails"))
        body = clean(self.page.inner_text("body"))
        m = re.search(r"Total No\.? of Gazettes?\s*:?\s*(\d+)", body)
        if not m:
            if self.dialogs:
                print(f"  [{ministry}] {year}: site said: {' | '.join(self.dialogs)[:200]}", flush=True)
            return 0, []
        total, rows, page_no = int(m.group(1)), [], 1
        while True:
            got = self.rows_on_page()
            for r in got:
                if r["gid"].startswith("Gazette no.") and keep(r):
                    r["url"] = self.download_url(r["button"])
            rows += got
            if len(rows) >= total or not got or time.time() > deadline:
                break
            page_no += 1
            if page_no > 400 or not self.next_page(page_no, got[0]["gid"]):
                break
        return total, rows


def to_rows(items):
    rows = []
    for r in items:
        url = r.get("url") or pdf_url(r["gid"], r["issued"])
        if not url:
            continue
        date = to_iso(r["issued"]) or to_iso(r["published"])
        ministry = r["ministry"]
        body = r["department"] if r["department"] not in ("", "Not Applicable") else ministry
        title = r["title"]
        if r["part"] != "Part II-Section 1" and BARE_ACT.match(title):
            # a notification listed only by the Act it is made under: never let it look like the Act itself
            title = f"Notification under {re.sub(r'^the ', 'the ', title.rstrip(' ,'), flags=re.I)} ({ministry}, Gazette of India, {r['published']})"
        elif len(re.findall(r"[A-Za-z]{2,}", title)) < 4:      # a bare subject such as "Wage Rules": say whose and when
            title = f"{title} ({ministry}, Gazette of India, {r['published']})"
        itype = "Notification" if title.startswith("Notification under ") else C.type_with_page_hint(title, "")
        if r["part"] == "Part II-Section 1" and re.search(r"\bact\b", title, re.I):
            itype = "Amendment" if re.search(r"amendment", title, re.I) else "Act"
        elif r["part"] == "Part III-Section 4" and itype == "Other":
            itype = "Regulations"
        elif itype == "Other":
            itype = "Notification"
        sectors = [s for s in C.sectors_for(ministry, title)] or ["governance-law"]
        rows.append({
            "policy_id": "gz-" + hashlib.sha1(r["gid"].encode()).hexdigest()[:20],
            "title": title, "instrument_type": itype, "sector_ids": sectors,
            "ministry": ministry, "issuing_body": body, "gazette_ref": f"{r['gid']} ({r['part']})",
            "year": int(date[:4]) if date else None, "date_issued": date, "status": "Unknown", "summary": None,
            "keywords": [ministry, "Gazette of India"], "official_url": url, "trust_level": "official_listing",
            "verification": {"source": "Gazette of India (egazette.gov.in)", "listed_on": "https://egazette.gov.in/SearchMenu.aspx",
                             "gazette_id": r["gid"], "gazette_part": r["part"], "published": to_iso(r["published"]),
                             "content_checked": False,
                             "check_method": f"Listed in the Gazette of India search under {ministry}, {r['part']}, "
                                             f"{'gazette ' if r['gid'].startswith('C') else ''}{r['gid']}, "
                                             f"published {r['published']}. The link opens the Gazette's own PDF."},
            "source_system": "gazette", "source_record_id": r["gid"], "jurisdiction": "Central",
        })
    return rows


def main(args):
    year = int(args[args.index("--year") + 1])
    dry = "--dry-run" in args
    only = args[args.index("--only") + 1].lower() if "--only" in args else None
    report_path = args[args.index("--report") + 1] if "--report" in args else None
    max_m = int(args[args.index("--max-ministries") + 1]) if "--max-ministries" in args else None
    t0 = time.time()
    deadline = t0 + BUDGET
    g = Gazette()
    report = {"year": year, "ministries": {}, "kept": 0, "seen": 0, "uploaded": 0, "unfinished": []}
    try:
        names = g.ministries()
        if only:
            names = [n for n in names if only in n.lower()]
        if "--part" in args:
            i, n = map(int, args[args.index("--part") + 1].split("/"))
            names = names[i::n]
        if max_m:
            names = names[:max_m]
        print(f"{len(names)} ministries for {year}", flush=True)
        if not dry:
            import load_indiacode as L
        for k, name in enumerate(names):
            if time.time() > deadline:
                report["unfinished"] = names[k:]
                print(f"time budget reached; {len(names) - k} ministries wait for the next run", flush=True)
                break
            try:
                try:
                    total, items = g.search_year(name, year, deadline)
                except Exception:
                    time.sleep(10)                       # one retry: the form sometimes redraws slowly
                    total, items = g.search_year(name, year, deadline)
            except Exception as e:
                print(f"[{name}] error: {str(e)[:150]}", flush=True)
                report["ministries"][name] = {"error": str(e)[:200]}
                try:
                    g.close()
                except Exception:
                    pass
                g = Gazette()
                continue
            kept = [r for r in items if keep(r)]
            seen = set()
            kept = [r for r in kept if not (r["gid"] in seen or seen.add(r["gid"]))]
            rows = to_rows(kept)
            if total and "--show-all" in args:
                for r in items:
                    print(f"   {'KEEP' if keep(r) else 'drop'} {r['part'][:36]:<36} {r['title'][:120]}", flush=True)
            if total:
                print(f"[{name}] {year}: {total} gazettes, read {len(items)}, kept {len(rows)}", flush=True)
                for r in rows[:4 if dry else 0]:
                    print(f"     {r['instrument_type']:<12} {r['gazette_ref'][:45]:<45} {r['title'][:110]}", flush=True)
            if rows and not dry:
                for j in range(0, len(rows), 50):
                    L.rpc("ingest_policies", {"token": L.env("INGEST_TOKEN"), "rows": rows[j:j + 50], "source": "gazette"})
                report["uploaded"] += len(rows)
            report["seen"] += len(items)
            report["kept"] += len(rows)
            if total:
                report["ministries"][name] = {"total": total, "read": len(items), "kept": len(rows),
                                              "sample": [r["title"][:120] for r in rows[:5]]}
    finally:
        try:
            g.close()
        except Exception:
            pass
    report["seconds"] = round(time.time() - t0)
    print(f"YEAR {year}: read {report['seen']} gazettes, kept {report['kept']}, uploaded {report['uploaded']} ({report['seconds']}s)", flush=True)
    if report_path:
        json.dump(report, open(report_path, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1:])
