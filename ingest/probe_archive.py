"""Read-only: ask the Internet Archive's index which official PDF addresses it has saved for national policies that
ministry sites block from abroad. Prints candidate official URLs with the date of their newest saved copy."""
import json, time, urllib.parse, urllib.request
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
Q = {
 "AMRUT": [("mohua.gov.in/upload/", "amrut"), ("amrut.gov.in/", "guideline")],
 "Drone Rules 2021": [("civilaviation.gov.in/", "drone"), ("dgca.gov.in/", "drone")],
 "HELP 2016": [("dghindia.gov.in/", "help"), ("mopng.gov.in/", "help")],
 "Jharkhand policies": [("jharkhand.gov.in/Home/StatePolicyDownload", ""), ("jharkhandindustry.gov.in/", "policy")],
 "MGNREGA guidelines 2013": [("nrega.nic.in/", "operational"), ("rural.gov.in/", "operational")],
 "MV Aggregator 2025": [("morth.gov.in/", "aggregator")],
 "Agroforestry 2014": [("agricoop.gov.in/", "agroforestry"), ("agriwelfare.gov.in/", "agroforestry"), ("agricoop.nic.in/", "agroforestry")],
 "Civil Aviation Policy 2016": [("civilaviation.gov.in/", "policy")],
 "Cooperation Policy 2025": [("cooperation.gov.in/", "ncp")],
 "NDSAP 2012": [("dst.gov.in/", "nsdi"), ("dst.gov.in/", "ndsap"), ("data.gov.in/", "ndsap")],
 "NDCP 2018": [("dot.gov.in/", "ndcp")],
 "NEMMP 2020": [("dhi.nic.in/", "nemmp"), ("heavyindustries.gov.in/", "nemmp")],
 "Geospatial 2022": [("dst.gov.in/", "geospatial")],
 "NMEP 2016": [("mines.gov.in/", "nmep"), ("mines.nic.in/", "nmep")],
 "Farmers 2007": [("agricoop.nic.in/", "npf"), ("agriwelfare.gov.in/", "npf"), ("agricoop.gov.in/", "npf")],
 "Pharma R&D 2023": [("pharma-dept.gov.in/", "research")],
 "Quantum start-ups": [("dst.gov.in/", "start")],
 "NSFI": [("rbi.org.in/", "nsfi"), ("website.rbi.org.in/", "nsfi")],
 "Tourism 2002": [("tourism.gov.in/", "policy")],
 "Wildlife Action Plan": [("moef.gov.in/", "wildlife"), ("moef.gov.in/", "nwap"), ("cza.nic.in/", "action")],
 "PMFBY 2020": [("pmfby.gov.in/", "guideline"), ("agricoop.nic.in/", "pmfby"), ("agriwelfare.gov.in/", "pmfby")],
 "PPP-MII 2024": [("dpiit.gov.in/", "ppp"), ("dipp.gov.in/", "ppp")],
 "STI Policy 2013": [("dst.gov.in/", "sti")],
 "SBM-U guidelines": [("swachhbharaturban.gov.in/", "guideline"), ("mohua.gov.in/upload/", "sbm")],
}
for name, qs in Q.items():
    seen = {}
    for prefix, kw in qs:
        params = [("url", prefix + "*"), ("output", "json"), ("collapse", "urlkey"), ("limit", "4000"),
                  ("filter", "statuscode:200"), ("filter", "mimetype:application/pdf"), ("fl", "original,timestamp")]
        if kw:
            params.append(("filter", f"original:(?i).*{kw}.*"))
        url = "https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(params)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=90) as r:
                    rows = json.load(r)[1:]
                for o, ts in rows:
                    seen[o] = max(ts, seen.get(o, ""))
                break
            except Exception as e:
                if attempt == 2:
                    print(f"   {name}: {prefix} {kw}: {type(e).__name__} {str(e)[:60]}", flush=True)
                time.sleep(10)
        time.sleep(4)
    print(f"== {name}: {len(seen)} saved PDFs", flush=True)
    for o, ts in sorted(seen.items(), key=lambda x: -int(x[1]))[:12]:
        print(f"   {ts[:8]} {o}", flush=True)
