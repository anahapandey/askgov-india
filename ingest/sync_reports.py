"""Turn website issue reports into GitHub issues, and mark reports resolved when their issue is closed.

Runs daily in GitHub Actions (free). Each new report becomes one issue labelled "website-report", so the
maintainer is notified by GitHub and can comment, label and close it there. Reports that look like spam
(several links to non-government sites) are held and not published.

Env: SUPABASE_URL, SUPABASE_ANON_KEY, INGEST_TOKEN, GH_TOKEN, GITHUB_REPOSITORY
"""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_indiacode as L

SITE = "https://askgov-india.netlify.app"
TYPES = {"broken_link": "Broken link", "wrong_document": "Link opens the wrong document", "outdated": "Outdated / amended / repealed",
         "wrong_category": "Wrong sector", "missing_policy": "Missing official policy", "other": "Other"}
LABEL = "website-report"


def gh(*args, input=None, retries=0):
    """Run a gh command. Read-only calls pass retries>0 so a brief GitHub outage (502/503/504) doesn't fail the job;
    issue creation is never retried, so a slow-but-successful create can't make a duplicate issue."""
    import time
    for attempt in range(retries + 1):
        r = subprocess.run(["gh", *args], input=input, capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
        transient = re.search(r"\b(502|503|504)\b|timed? ?out|connection reset", r.stderr, re.I)
        if attempt == retries or not transient:
            raise RuntimeError(r.stderr.strip()[:300])
        time.sleep(30 * (attempt + 1))


def looks_like_spam(msg):
    links = re.findall(r"https?://([^/\s]+)", msg or "")
    foreign = [h for h in links if not re.search(r"\.(gov|nic)\.in$|(^|\.)(sansad|rbi\.org|pfrda\.org|nabard)\.", h.lower())]
    return len(foreign) >= 2 or bool(re.search(r"(casino|crypto|loan offer|viagra|betting)", msg or "", re.I))


def main():
    token = L.env("INGEST_TOKEN")
    repo = os.environ["GITHUB_REPOSITORY"]
    try:
        gh("label", "create", LABEL, "--repo", repo, "--color", "0b5cab", "--description", "Report sent from the AskGov website")
    except RuntimeError:
        pass  # label exists

    new = L.rpc("reports_to_sync", {"token": token}) or []
    for r in new:
        if looks_like_spam(r["message"]):
            L.rpc("mark_report", {"token": token, "p_report_id": r["report_id"], "p_github_issue": None, "p_status": "held"})
            print(f"held report {r['report_id']} (looks like spam)")
            continue
        kind = TYPES.get(r["issue_type"], r["issue_type"] or "Report")
        doc = f"[{r['policy_title'] or r['policy_id']}]({SITE}/#/p/{r['policy_id']})" if r.get("policy_id") else "—"
        msg = (r["message"] or "").replace("@", "@​")   # never notify GitHub users from report text
        body = (f"**Type:** {kind}\n**Document:** {doc}\n**Sent:** {r['created_at'][:16].replace('T', ' ')} UTC\n\n"
                f"**Report:**\n> " + msg.replace("\n", "\n> ") +
                f"\n\n---\nReport #{r['report_id']} from the website. Close this issue when it has been dealt with; "
                "the report is then marked resolved automatically.")
        title = f"[{kind}] " + (r["policy_title"] or r["message"] or "")[:80]
        url = gh("issue", "create", "--repo", repo, "--title", title, "--label", LABEL, "--body-file", "-", input=body).strip()
        num = int(url.rstrip("/").split("/")[-1])
        L.rpc("mark_report", {"token": token, "p_report_id": r["report_id"], "p_github_issue": num, "p_status": "open"})
        print(f"report {r['report_id']} -> issue #{num}")

    closed = json.loads(gh("issue", "list", "--repo", repo, "--label", LABEL, "--state", "closed", "--limit", "200", "--json", "number", retries=3))
    for i in closed:
        L.rpc("mark_report", {"token": token, "p_report_id": None, "p_github_issue": i["number"], "p_status": "resolved"})
    print(f"synced: {len(new)} new, {len(closed)} closed issues checked")


if __name__ == "__main__":
    main()
