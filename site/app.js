/* AskGov India — static front end (no build step).
   Reads public data from Supabase's REST API. All data is escaped before rendering. */
(function () {
  "use strict";
  const CFG = window.ASKGOV_CONFIG;
  const view = document.getElementById("view");
  const TYPES = ["Act", "Rules", "Amendment", "Regulations", "Notification", "Order", "Circular", "Guidelines", "SOP", "Scheme", "Policy", "Ordinance", "Draft", "FAQ", "Framework", "Other"];
  const STATUSES = ["In force", "Amended", "Superseded", "Repealed", "Draft", "Unknown"];
  const TRUST = {
    verified: { label: "Verified copy", icon: "✔", text: "We fetched this document from an official government website, checked that it is the document named, and keep a saved copy in case the original link moves." },
    official_listing: { label: "Official source", icon: "🏛", text: "Listed on an official government database (such as India Code) or a ministry or regulator's own website. The link opens the government's own copy of this document." },
    needs_review: { label: "Being verified", icon: "⏳", text: "We know this document exists, but we have not yet confirmed an exact official link for it. Treat details here as provisional and check the official source." }
  };
  const TRUSTED_SUFFIX = [".gov.in", ".nic.in"];
  const TRUSTED_EXACT = ["sansad.in", "rbi.org.in", "pfrda.org.in", "nabard.org", "sci.gov.in"];
  let sectorsCache = null;

  /* ---------- helpers ---------- */
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const enc = encodeURIComponent;
  const fmtNum = (n) => (n == null ? "–" : Number(n).toLocaleString("en-IN"));
  function fmtDate(d) {
    if (!d) return "";
    const t = new Date(d + (d.length === 10 ? "T00:00:00" : ""));
    return isNaN(t) ? esc(d) : t.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  }
  function hostOf(url) { try { return new URL(url).hostname.toLowerCase(); } catch (e) { return ""; } }
  function isTrustedUrl(url) {
    const h = hostOf(url);
    if (!h) return false;
    if (TRUSTED_EXACT.some((d) => h === d || h.endsWith("." + d))) return true;
    return TRUSTED_SUFFIX.some((s) => h.endsWith(s));
  }
  function isHomepage(url) { try { const u = new URL(url); return (u.pathname === "/" || u.pathname === "") && !u.search; } catch (e) { return true; } }
  function statusLabel(s, src) {
    if (s !== "Unknown") return s;
    return src === "indiacode" ? "Not marked repealed on India Code" : "Status not yet confirmed";
  }
  const hl = (s) => esc(s || "").replace(/&lt;&lt;/g, "<mark>").replace(/&gt;&gt;/g, "</mark>");
  let lastQuery = "";
  let navSeq = 0;              // increases on every page change; stale async work checks it and stops
  const stale = (n) => n !== navSeq;
  const clip = (s, n) => (s && s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s);

  async function api(path, opts = {}) {
    const headers = { apikey: CFG.supabaseKey, Accept: "application/json" };
    if (opts.count) headers.Prefer = "count=exact";
    if (opts.body) { headers["Content-Type"] = "application/json"; headers.Prefer = "return=minimal"; }
    if (opts.rpc) headers["Content-Type"] = "application/json";
    const payload = opts.body || opts.rpc;
    const res = await fetch(`${CFG.supabaseUrl}/rest/v1/${path}`, {
      method: payload ? "POST" : "GET", headers, body: payload ? JSON.stringify(payload) : undefined
    });
    if (!res.ok) throw new Error(`Request failed (${res.status})`);
    if (opts.body) return null;
    const data = await res.json();
    if (opts.count) {
      const cr = res.headers.get("content-range") || "";
      const total = parseInt(cr.split("/")[1], 10);
      return { data, total: isNaN(total) ? data.length : total };
    }
    return data;
  }

  async function getSectors() {
    if (!sectorsCache) sectorsCache = await api("v_sector_counts?select=*&order=sort_order.asc");
    return sectorsCache;
  }

  function parseHash() {
    const h = location.hash.replace(/^#/, "") || "/";
    const [path, qs] = h.split("?");
    const params = new URLSearchParams(qs || "");
    return { parts: path.split("/").filter(Boolean).map(decodeURIComponent), params };
  }
  function setHashParams(base, params) {
    const p = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) if (v !== "" && v != null) p.set(k, v);
    const s = p.toString();
    location.hash = base + (s ? "?" + s : "");
  }
  function setTitle(t) { document.title = t ? `${t} · AskGov India` : "AskGov India — Every official policy, in one place"; }
  function showError(e) {
    view.innerHTML = `<div class="empty pad"><p><strong>Something went wrong loading this page.</strong></p><p>${esc(e.message || e)}</p><p><button class="btn secondary" type="button" data-reload>Try again</button></p></div>`;
  }

  function badge(trust) {
    const t = TRUST[trust];
    return t ? `<span class="badge ${esc(trust)}" title="${esc(t.text)}">${t.icon} ${esc(t.label)}</span>` : "";
  }
  function card(p) {
    const date = p.date_issued ? fmtDate(p.date_issued) : (p.year || "");
    const secs = Array.isArray(p.sections) ? p.sections : [];
    return `<a class="card" href="#/p/${enc(p.policy_id)}${lastQuery ? "?q=" + enc(lastQuery) : ""}">
      <div class="tags"><span class="tag">${esc(p.instrument_type)}</span>${p.jurisdiction && p.jurisdiction !== "Central" ? `<span class="tag state">${esc(p.jurisdiction)}</span>` : ""}${badge(p.trust_level)}${p.status === "Repealed" || p.status === "Superseded" ? `<span class="badge status-${esc(p.status)}">${esc(p.status)}</span>` : ""}</div>
      <h3>${esc(p.title)}</h3>
      ${p.parent_act_name && p.parent_act_name !== p.title ? `<p class="under">Under ${esc(p.parent_act_name)}</p>` : ""}
      <div class="meta">${p.ministry ? `<span>${esc(p.ministry)}</span>` : ""}${date ? `<span>${esc(String(date))}</span>` : ""}${p.gazette_ref && p.gazette_ref !== p.title ? `<span>${esc(clip(p.gazette_ref, 70))}</span>` : ""}</div>
      ${p.status === "Repealed" && p.repealed_by ? `<p class="under">Repealed by ${esc(p.repealed_by)}</p>` : ""}
      ${secs.length ? `<ul class="hits">${secs.map((x) => `<li><strong>${/^pp?\. /.test(x.no || "") ? esc(x.no) : "Section " + esc(x.no || "")}${x.heading ? ": " + esc(clip(x.heading, 80)) : ""}</strong>${x.snippet ? `<span class="snip">…${hl(x.snippet)}…</span>` : ""}</li>`).join("")}${p.section_hits > secs.length ? `<li class="muted">+ ${fmtNum(p.section_hits - secs.length)} more matching sections</li>` : ""}</ul>` : ""}
    </a>`;
  }
  function topicBox(t) {
    return `<details class="topic" ${window.innerWidth > 860 ? "open" : ""}>
      <summary class="topic-label">Topic: <strong>${esc(t.label)}</strong> <span class="muted">· what applies</span></summary>
      ${t.note ? `<p>${esc(t.note)}</p>` : ""}
      ${t.related && t.related.length ? `<div class="tags">${t.related.map((r) => `<a class="chip" href="#/search?q=${enc(r)}">${esc(r)}</a>`).join("")}</div>` : ""}
    </details>`;
  }
  const LIST_COLS = "policy_id,title,instrument_type,ministry,year,date_issued,status,trust_level,gazette_ref,jurisdiction,parent_act_name:verification->>parent_act_name,repealed_by:verification->>repealed_by";

  function searchBox(q = "", big = false) {
    return `<form class="search" role="search" data-search>
      <label for="q" class="skip">Search policies</label>
      <input id="q" name="q" type="search" value="${esc(q)}" placeholder="Search e.g. plastic waste, GST, startup, labour codes" autocomplete="off" ${big ? "autofocus" : ""}>
      <button class="btn" type="submit">Search</button>
    </form>`;
  }

  /* ---------- pages ---------- */
  async function home() {
    setTitle("");
    view.innerHTML = `<section class="hero">
        <h1>Every official policy,<br>in one place.</h1>
        <p class="lead">Find Government of India Acts, Rules, Notifications and Guidelines by sector, with a direct link to the official source.</p>
        ${searchBox("", true)}
        <div class="suggest">
          ${["Frontline workers", "Start a business", "GST", "Labour codes", "Farmers", "Women's safety", "Plastic waste", "Data privacy"].map((s) => `<a class="chip" href="#/search?q=${enc(s)}">${esc(s)}</a>`).join("")}
        </div>
      </section>
      <h2 class="section">I want to…</h2>
      <div class="intents">
        <a class="intent" href="#/search?q=gig%20workers"><b>Find every law and rule on a topic</b><span>Central and state laws, with the exact sections that mention it. Example: gig workers</span></a>
        <a class="intent" href="#/search?state=Maharashtra"><b>See what applies in my state</b><span>Laws, rules and plans for any state or UT. Pick a state below</span></a>
        <a class="intent" href="#/search?status=Repealed"><b>Check if a law is still in force</b><span>Repealed laws are flagged with the Act that replaced them</span></a>
        <a class="intent" href="#/coverage"><b>Find a ministry's guidelines and circulars</b><span>See which ministry and regulator websites are covered</span></a>
      </div>
      <div class="stats" id="stats"></div>
      <h2 class="section">Browse by sector</h2>
      <div class="sector-grid" id="sectors"><p class="muted">Loading sectors…</p></div>
      <h2 class="section">Browse by state</h2>
      <div class="suggest" id="states" style="justify-content:flex-start"></div>
      <h2 class="section">Recently issued</h2>
      <div class="list" id="recent"><p class="muted">Loading…</p></div>`;
    try {
      const [stats, sectors, recent] = await Promise.all([
        api("v_coverage_summary?select=*"),
        getSectors(),
        api(`policies?select=${LIST_COLS}&date_issued=lte.${new Date().toISOString().slice(0, 10)}&order=date_issued.desc.nullslast&limit=6`)
      ]);
      if (!document.getElementById("stats")) return;
      const s = stats[0] || {};
      document.getElementById("stats").innerHTML = `
        <div class="stat"><b>${fmtNum(s.total_documents)}</b><span>official documents</span></div>
        <div class="stat"><b>${fmtNum((s.states || 0) - 0)}</b><span>states and UTs, plus central laws</span></div>
        <div class="stat"><b>${fmtNum(s.sections)}</b><span>law sections searchable word by word</span></div>
        <div class="stat"><b>${fmtNum(s.sites_covered)} of ${fmtNum(s.sites_total)}</b><span>ministry and regulator websites readable</span></div>
        <p class="stats-note"><a href="#/coverage">See exactly which sources are covered, and which aren't yet →</a></p>`;
      document.getElementById("sectors").innerHTML = sectorGrid(sectors);
      document.getElementById("recent").innerHTML = recent.map(card).join("") || `<div class="empty">Nothing yet.</div>`;
      api("v_jurisdictions?select=jurisdiction,n&jurisdiction=neq.Central&order=jurisdiction.asc").then((js) => {
        document.getElementById("states").innerHTML = js.map((j) => `<a class="chip" href="#/search?state=${enc(j.jurisdiction)}">${esc(j.jurisdiction)} <span class="muted">${fmtNum(j.n)}</span></a>`).join("") || `<p class="muted">State documents are being added.</p>`;
      }).catch(() => {});
    } catch (e) { showError(e); }
  }

  function sectorGrid(sectors) {
    return sectors.map((s) => `<a class="sector" href="#/sector/${enc(s.sector_id)}">
        <span class="ico" aria-hidden="true">${esc(s.icon || "📄")}</span>
        <span><h3>${esc(s.name)}</h3><p>${esc(s.description || "")}</p><span class="count">${fmtNum(s.policy_count)} documents</span></span>
      </a>`).join("");
  }

  async function sectorsPage() {
    setTitle("All sectors");
    view.innerHTML = `<p class="crumbs"><a href="#/">Home</a> › Sectors</p><h1 class="page-title">All sectors</h1>
      <p class="muted">A document can belong to more than one sector, for example a rule on battery waste sits under both Waste Management and Environment.</p>
      <div class="sector-grid" id="sectors" style="margin-top:16px"><p class="muted">Loading…</p></div>`;
    try { document.getElementById("sectors").innerHTML = sectorGrid(await getSectors()); } catch (e) { showError(e); }
  }

  async function listing(mode, id, params) {
    const my = navSeq;
    const page = Math.max(1, parseInt(params.get("page") || "1", 10));
    const f = {
      q: params.get("q") || "", type: params.get("type") || "", ministry: params.get("ministry") || "",
      status: params.get("status") || "", trust: params.get("trust") || "", state: params.get("state") || "", sub: params.get("sub") || "", sort: params.get("sort") || (params.get("q") ? "relevance" : "newest")
    };
    let sector = null, subs = [], ministries = [], states = [];
    try {
      states = await api(mode === "sector"
        ? `v_sector_jurisdictions?select=jurisdiction,n&sector_id=eq.${enc(id)}&order=jurisdiction.asc`
        : "v_jurisdictions?select=jurisdiction,n&order=jurisdiction.asc").catch(() => []);
      if (mode === "sector") {
        const sectors = await getSectors();
        sector = sectors.find((s) => s.sector_id === id);
        if (!sector) { view.innerHTML = `<div class="empty pad">Sector not found. <a href="#/sectors">See all sectors</a></div>`; return; }
        [subs, ministries] = await Promise.all([
          api(`sub_sectors?select=*&sector_id=eq.${enc(id)}&order=sort_order.asc`),
          api(`v_sector_ministries?select=ministry,n&sector_id=eq.${enc(id)}&order=n.desc&limit=60`)
        ]);
      }
    } catch (e) { if (!stale(my)) showError(e); return; }
    if (stale(my)) return;

    const base = mode === "sector" ? `#/sector/${enc(id)}` : "#/search";
    setTitle(mode === "sector" ? sector.name : (f.q ? `Search: ${f.q}` : (f.state || "Search")));
    const heading = mode === "sector"
      ? `<p class="crumbs"><a href="#/">Home</a> › <a href="#/sectors">Sectors</a> › ${esc(sector.name)}</p><h1 class="page-title">${esc(sector.icon || "")} ${esc(sector.name)}</h1><p class="muted">${esc(sector.description || "")}</p>`
      : `<p class="crumbs"><a href="#/">Home</a> › ${f.state && !f.q ? "States" : "Search"}</p><h1 class="page-title">${f.q ? `Results for “${esc(f.q)}”${f.state ? ` in ${esc(f.state)}` : ""}` : (f.state ? (f.state === "Central" ? "Central government documents" : `${esc(f.state)}: laws, rules and plans`) : "Search all policies")}</h1>`;

    const opt = (vals, cur, all) => `<option value="">${all}</option>` + vals.map((v) => {
      const val = typeof v === "string" ? v : v.value, lab = typeof v === "string" ? v : v.label;
      return `<option value="${esc(val)}" ${val === cur ? "selected" : ""}>${esc(lab)}</option>`;
    }).join("");

    view.innerHTML = `${heading}
      <div style="margin-top:14px">${searchBox(f.q)}</div>
      ${subs.length ? `<div class="suggest" style="justify-content:flex-start">${[{ sub_sector_id: "", name: "All" }, ...subs].map((s) => `<button class="chip" data-sub="${esc(s.sub_sector_id)}" aria-pressed="${s.sub_sector_id === f.sub}">${esc(s.name)}</button>`).join("")}</div>` : ""}
      <div class="layout">
        <details class="filters" aria-label="Filters" ${window.innerWidth > 860 || f.type || f.ministry || f.status || f.trust || f.state ? "open" : ""}>
          <summary>Filters &amp; sorting</summary>
          ${states.length > 1 ? `<label for="f-state">Central or state</label><select id="f-state" data-f="state">${opt(states.sort((a, b) => (a.jurisdiction === "Central" ? -1 : b.jurisdiction === "Central" ? 1 : a.jurisdiction.localeCompare(b.jurisdiction))).map((j) => ({ value: j.jurisdiction, label: `${j.jurisdiction === "Central" ? "Central government" : j.jurisdiction} (${Number(j.n).toLocaleString("en-IN")})` })), f.state, "All (central and states)")}</select>` : ""}
          <label for="f-type">Document type <a class="hint" href="#/about">what do these mean?</a></label><select id="f-type" data-f="type">${opt(TYPES, f.type, "All types")}</select>
          ${ministries.length ? `<label for="f-ministry">Ministry</label><select id="f-ministry" data-f="ministry">${opt(ministries.map((m) => ({ value: m.ministry, label: `${m.ministry} (${m.n})` })), f.ministry, "All ministries")}</select>` : ""}
          <label for="f-status">Status</label><select id="f-status" data-f="status">${opt(STATUSES.map((s) => ({ value: s, label: statusLabel(s) })), f.status, "Any status")}</select>
          <label for="f-trust">Verification</label><select id="f-trust" data-f="trust">${opt(Object.entries(TRUST).map(([k, v]) => ({ value: k, label: v.label })), f.trust, "Any")}</select>
          <label for="f-sort">Sort by</label><select id="f-sort" data-f="sort">${opt([...(f.q ? [{ value: "relevance", label: "Most relevant" }] : []), { value: "newest", label: "Newest first" }, { value: "oldest", label: "Oldest first" }, { value: "az", label: "Title A–Z" }], f.sort, "").replace('<option value=""></option>', "")}</select>
          <p style="margin:14px 0 0"><a href="${base}${f.q ? "?q=" + enc(f.q) : ""}">Clear filters</a></p>
        </details>
        <section>
          <div id="topic"></div>
          <div class="results-head"><p class="muted" id="count" style="margin:0">Loading…</p></div>
          <div class="list" id="results"></div>
          <div class="pager" id="pager"></div>
        </section>
      </div>`;

    const go = (changes) => setHashParams(base, Object.assign({}, f, { page: "" }, changes));
    view.querySelectorAll("[data-f]").forEach((el) => el.addEventListener("change", () => go({ [el.dataset.f]: el.value })));
    view.querySelectorAll("[data-sub]").forEach((el) => el.addEventListener("click", () => go({ sub: el.dataset.sub })));

    const q = [`select=${LIST_COLS}`];
    if (mode === "sector") q.push(`sector_ids=cs.${enc("{" + id + "}")}`);
    if (f.sub) q.push(`sub_sector_ids=cs.${enc("{" + f.sub + "}")}`);
    if (f.type) q.push(`instrument_type=eq.${enc(f.type)}`);
    if (f.ministry) q.push(`ministry=eq.${enc(f.ministry)}`);
    if (f.status) q.push(`status=eq.${enc(f.status)}`);
    if (f.trust) q.push(`trust_level=eq.${enc(f.trust)}`);
    if (f.state) q.push(`jurisdiction=eq.${enc(f.state)}`);
    q.push("order=" + ({ newest: "date_issued.desc.nullslast,year.desc.nullslast", oldest: "date_issued.asc.nullslast,year.asc.nullslast", az: "title.asc" }[f.sort] || "date_issued.desc.nullslast"));
    q.push(`limit=${CFG.pageSize}`, `offset=${(page - 1) * CFG.pageSize}`);

    try {
      let res;
      lastQuery = f.q;
      if (f.q) {
        const [rows, topic] = await Promise.all([
          api("rpc/search_policies_v4", { rpc: {
            q: f.q, p_sector: mode === "sector" ? id : null, p_sub: f.sub || null, p_type: f.type || null,
            p_ministry: f.ministry || null, p_status: f.status || null, p_trust: f.trust || null, p_jurisdiction: f.state || null,
            p_sort: f.sort, p_limit: CFG.pageSize, p_offset: (page - 1) * CFG.pageSize } }),
          page === 1 ? api("rpc/match_topic_strict", { rpc: { q: f.q } }).catch(() => []) : Promise.resolve([])
        ]);
        if (stale(my)) return;
        res = { data: rows, total: rows.length ? Number(rows[0].total) : 0 };
        if (topic && topic[0]) document.getElementById("topic").innerHTML = topicBox(topic[0]);
      } else {
        res = await api(`policies?${q.join("&")}`, { count: true });
      }
      if (stale(my)) return;
      const { data, total } = res;
      const from = total ? (page - 1) * CFG.pageSize + 1 : 0, to = Math.min(total, page * CFG.pageSize);
      document.getElementById("count").textContent = total ? `Showing ${fmtNum(from)}–${fmtNum(to)} of ${fmtNum(total)} documents` : "No documents found";
      const firstRelated = data.findIndex((x) => x.match_kind === "related");
      const relNote = `<div class="related-note"><strong>${firstRelated === 0 && page === 1 ? `No document matches all the words in “${esc(f.q)}”.` : "Related documents"}</strong>
          These match only some of your words, so check that they are what you need.${firstRelated === 0 && page === 1 ? ` If an official document is missing, <a href="#/report?type=missing_policy">tell us</a>.` : ""}</div>`;
      document.getElementById("results").innerHTML = data.map((x, i) => (i === firstRelated ? relNote : "") + card(x)).join("") ||
        `<div class="empty"><p><strong>No documents found${f.q ? ` for “${esc(f.q)}”` : ""}.</strong></p>
          <p>Try a simpler word (for example “wages” instead of “minimum wage rules”), remove filters, or browse a <a href="#/sectors">sector</a>.</p>
          <p>Know of an official policy we are missing? <a href="#/report?type=missing_policy">Tell us</a> and we will add it.</p></div>`;
      const pages = Math.ceil(total / CFG.pageSize);
      if (pages > 1) {
        const link = (p, label, dis) => dis ? `<button class="btn secondary" disabled>${label}</button>` : `<a class="btn secondary" href="${base}?${new URLSearchParams(Object.fromEntries(Object.entries(Object.assign({}, f, { page: String(p) })).filter(([, v]) => v)))}">${label}</a>`;
        document.getElementById("pager").innerHTML = `${link(page - 1, "← Previous", page <= 1)}<span class="muted">Page ${page} of ${fmtNum(pages)}</span>${link(page + 1, "Next →", page >= pages)}`;
      }
    } catch (e) { if (!stale(my)) showError(e); }
  }

  async function policyPage(id, params) {
    const my = navSeq;
    const q = (params && params.get("q")) || "";
    view.innerHTML = `<p class="muted pad">Loading…</p>`;
    let p;
    try {
      const rows = await api(`policies?policy_id=eq.${enc(id)}&select=*`);
      p = rows[0];
    } catch (e) { if (!stale(my)) showError(e); return; }
    if (stale(my)) return;
    if (!p) { view.innerHTML = `<div class="empty pad">This document was not found. <a href="#/">Go home</a></div>`; return; }
    setTitle(p.title);
    const sectors = await getSectors().catch(() => []);
    if (stale(my)) return;
    const secNames = (p.sector_ids || []).map((s) => sectors.find((x) => x.sector_id === s)).filter(Boolean);
    const v = p.verification || {};
    const trusted = p.official_url && isTrustedUrl(p.official_url);
    const homepageOnly = trusted && isHomepage(p.official_url);
    const t = TRUST[p.trust_level] || TRUST.needs_review;

    let linkHtml = "";
    if (trusted && !homepageOnly) {
      linkHtml += `<a class="btn" href="${esc(p.official_url)}" target="_blank" rel="noopener noreferrer">Open official source ↗</a>
        <p class="muted" style="font-size:13px;margin:0">Opens ${esc(hostOf(p.official_url))}${p.trust_level === "needs_review" ? " · this link is still being confirmed" : ""}</p>`;
    } else {
      linkHtml += `<p style="margin:0">${homepageOnly ? "We have only found the issuing body's main website for this document so far." : "The only copy we have found so far is on a non-government website, so we do not link to it."} We are locating the official copy.</p>
        <a class="btn secondary" href="https://egazette.gov.in/" target="_blank" rel="noopener noreferrer">Search the Gazette of India ↗</a>`;
    }
    if (p.saved_copy_url && p.trust_level === "verified") {
      linkHtml += `<a class="btn secondary" href="${esc(p.saved_copy_url)}" target="_blank" rel="noopener noreferrer">Open saved copy</a>`;
    }

    view.innerHTML = `
      <p class="crumbs"><a href="#/">Home</a> › ${secNames[0] ? `<a href="#/sector/${enc(secNames[0].sector_id)}">${esc(secNames[0].name)}</a> › ` : ""}Document</p>
      <div class="tags"><span class="tag">${esc(p.instrument_type)}</span>${badge(p.trust_level)}</div>
      <h1 class="page-title" style="margin-top:8px">${esc(p.title)}</h1>
      <div class="doc">
        <div>
          <div class="panel">
            <h2>Key facts</h2>
            <dl class="facts">
              <dt>Type</dt><dd>${esc(p.instrument_type)}</dd>
              <dt>Applies to</dt><dd>${p.jurisdiction && p.jurisdiction !== "Central" ? `${esc(p.jurisdiction)} (state/UT)` : "Central government (all of India unless stated)"}</dd>
              <dt>Status</dt><dd class="status-${esc(p.status)}">${esc(statusLabel(p.status, p.source_system))}</dd>
              ${p.ministry ? `<dt>Ministry</dt><dd>${esc(p.ministry)}</dd>` : ""}
              ${p.issuing_body && p.issuing_body !== p.ministry ? `<dt>Issued by</dt><dd>${esc(p.issuing_body)}</dd>` : ""}
              ${p.gazette_ref ? `<dt>Reference no.</dt><dd>${esc(p.gazette_ref)}</dd>` : ""}
              ${p.date_issued ? `<dt>Date issued</dt><dd>${fmtDate(p.date_issued)}</dd>` : (p.year ? `<dt>Year</dt><dd>${esc(p.year)}</dd>` : "")}
              ${p.effective_date ? `<dt>In force from</dt><dd>${fmtDate(p.effective_date)}</dd>` : ""}
              ${secNames.length ? `<dt>Sectors</dt><dd>${secNames.map((s) => `<a href="#/sector/${enc(s.sector_id)}">${esc(s.name)}</a>`).join(", ")}</dd>` : ""}
              <dt>Made under</dt><dd id="parent">${p.parent_policy_id ? "Loading…" : (v.parent_act_name ? esc(v.parent_act_name) : "—")}</dd>
            </dl>
          </div>
          ${v.repealed_by ? `<div class="panel repealed"><h2>This law has been repealed</h2><p style="margin:0">Repealed by ${v.repealed_by_id ? `<a href="#/p/${enc(v.repealed_by_id)}">${esc(v.repealed_by)}</a>` : esc(v.repealed_by)}${v.repeal_section ? `, Section ${esc(v.repeal_section)}` : ""}${v.repeal_section_url ? ` (<a href="${esc(v.repeal_section_url)}" target="_blank" rel="noopener noreferrer">read the repeal section on India Code ↗</a>)` : ""}.</p><p class="muted" style="font-size:13px;margin:8px 0 0">Some rules, notices and actions taken under a repealed law can continue under its "savings" clause. Check the repealing law for details.</p></div>` : ""}
          ${p.summary ? `<div class="panel"><h2>${p.source_system === "indiacode" && /^an act|^to /i.test(p.summary) ? "What this law is for" : "Summary"}</h2><p class="summary" style="margin:0">${esc(p.summary)}</p><p class="muted" style="font-size:13px;margin:10px 0 0">${p.source_system === "indiacode" ? (/^an act|^to /i.test(p.summary) ? "The law's long title, as enacted (from India Code)." : "Summary as published on India Code. Rely on the official text.") : "Summary prepared for this index. Rely on the official text."}</p></div>` : ""}
          <div class="panel" id="sections-panel" hidden><h2 id="sections-title">Sections</h2>
            <form class="search small" data-insearch><input type="search" name="sq" value="${esc(q)}" placeholder="Search within this law" aria-label="Search within this law"><button class="btn" type="submit">Find</button></form>
            <div id="sections"></div></div>
          <div class="panel" id="children-panel" hidden><h2 id="children-title">Rules, notifications and amendments under this</h2><div class="list" id="children"></div></div>
        </div>
        <aside>
          <div class="panel"><h2>Read the document</h2><div class="actions">${linkHtml}</div></div>
          <div class="panel">
            <h2>How much can I trust this?</h2>
            <div class="trust-box ${esc(p.trust_level)}"><strong>${t.icon} ${esc(t.label)}.</strong> ${esc(t.text)}
              ${v.review_note ? `<p style="margin:8px 0 0"><strong>Note:</strong> ${esc(v.review_note)}</p>` : ""}</div>
            ${v.check_method ? `<p style="font-size:14px;margin:10px 0 0"><strong>How we confirmed this:</strong> ${esc(v.check_method)}${v.archive_copy ? ` <a href="${esc(v.archive_copy)}" target="_blank" rel="noopener noreferrer">See the archived copy ↗</a>` : ""}</p>` : ""}
            <p class="muted" style="font-size:13px">Source: ${esc(v.source || (p.source_system === "pilot" ? "Researched for the waste-management pilot" : p.source_system || ""))}${p.last_checked_at ? ` · Last checked ${fmtDate(p.last_checked_at.slice(0, 10))}` : ""}</p>
            <a class="btn secondary" href="#/report?id=${enc(p.policy_id)}">Report a problem with this page</a>
          </div>
        </aside>
      </div>`;

    try {
      const tasks = [api(`policies?parent_policy_id=eq.${enc(p.policy_id)}&select=${LIST_COLS}&order=date_issued.desc.nullslast&limit=50`, { count: true })];
      if (p.parent_policy_id) tasks.push(api(`policies?policy_id=eq.${enc(p.parent_policy_id)}&select=policy_id,title`));
      const [kids, parent] = await Promise.all(tasks);
      if (stale(my)) return;
      if (p.parent_policy_id) {
        document.getElementById("parent").innerHTML = parent && parent[0] ? `<a href="#/p/${enc(parent[0].policy_id)}">${esc(parent[0].title)}</a>` : esc(v.parent_act_name || "—");
      }
      if (kids.total > 0) {
        document.getElementById("children-panel").hidden = false;
        document.getElementById("children-title").textContent = `Rules, notifications and amendments made under this (${kids.total.toLocaleString("en-IN")})`;
        document.getElementById("children").innerHTML = kids.data.map(card).join("") + (kids.total > 50 ? `<p class="muted">Showing the 50 most recent.</p>` : "");
      }
    } catch (e) { /* non-critical */ }
    if (stale(my)) return;
    loadSections(p, q, my);
    const form = view.querySelector("[data-insearch]");
    if (form) form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const sq = new FormData(form).get("sq").toString().trim();
      location.hash = `#/p/${enc(p.policy_id)}${sq ? "?q=" + enc(sq) : ""}`;
    });
  }

  async function loadSections(p, q, my) {
    try {
      const all = await api(`policy_sections?policy_id=eq.${enc(p.policy_id)}&select=section_id&limit=1`, { count: true });
      if (!all.total || stale(my)) return;
      document.getElementById("sections-panel").hidden = false;
      let rows, heading;
      if (q) {
        rows = await api(`policy_sections?policy_id=eq.${enc(p.policy_id)}&search=wfts(english).${enc(q)}&select=section_number,heading,body,official_url,sort_order&order=sort_order.asc.nullslast&limit=200`);
        heading = rows.length ? `${rows.length} of ${fmtNum(all.total)} sections mention “${q}”` : `No sections mention “${q}”. All ${fmtNum(all.total)} sections:`;
        if (!rows.length) rows = null;
      }
      if (!rows) {
        rows = await api(`policy_sections?policy_id=eq.${enc(p.policy_id)}&select=section_number,heading,body,official_url,sort_order&order=sort_order.asc.nullslast&limit=1000`);
        heading = heading || `All ${fmtNum(all.total)} sections`;
      }
      if (stale(my)) return;
      const words = q ? q.toLowerCase().split(/\s+/).filter((w) => w.length > 2) : [];
      const mark = (txt) => {
        let h = esc(txt || "");
        for (const w of words) h = h.replace(new RegExp(`(${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\w*)`, "gi"), "<mark>$1</mark>");
        return h;
      };
      document.getElementById("sections-title").textContent = heading;
      document.getElementById("sections").innerHTML = `<div class="sections">${rows.map((r) => `<details ${q && rows.length <= 5 ? "open" : ""}><summary><span class="secno">${esc(r.section_number || "")}</span> ${mark(r.heading || "")}</summary>
        <div class="secbody">${mark(r.body || "").replace(/\n/g, "<br>")}</div>
        <p class="muted" style="font-size:13px;margin:6px 0 0">${r.official_url ? `<a href="${esc(r.official_url)}" target="_blank" rel="noopener noreferrer">Official text of this section on India Code ↗</a>` : ""}</p></details>`).join("")}</div>
        <p class="muted" style="font-size:13px">Section text from India Code. Rely on the official text for legal purposes.</p>`;
    } catch (e) { /* sections are optional */ }
  }

  function aboutPage() {
    setTitle("How we verify");
    view.innerHTML = `<div class="prose">
      <p class="crumbs"><a href="#/">Home</a> › How we verify</p>
      <h1 class="page-title">How we verify</h1>
      <p>AskGov India is an independent, free index of official Government of India policies. It is not a government website and does not replace the official text. Its job is to help you find the right official document quickly and see whether it is current.</p>
      <h2>Where listings come from</h2>
      <ul>
        <li><strong>India Code</strong> (indiacode.gov.in), the Legislative Department's official repository. We import every central and state Act with its Rules, Regulations, Notifications, Orders and Circulars, and the full text of each Act section by section, so a search finds the exact section that mentions your topic.</li>
        <li><strong>Ministry and regulator websites</strong> for guidelines, SOPs, circulars and office memoranda that are not on India Code. Our crawler visits each official site once a week.</li>
        <li><strong>The Gazette of India</strong> (egazette.gov.in) for rules, regulations, amendments and notifications that set rules, 2020 onward. Notices about individual people (appointments, transfers, awards, obituaries) are left out.</li>
        <li><strong>Planned:</strong> myScheme for government schemes.</li>
      </ul>
      <p>The <a href="#/coverage">Coverage page</a> lists every source, how many documents it gives, and which sites we can't read yet and why.</p>
      <h2>How the crawler checks a document</h2>
      <ol>
        <li>It only visits official sites (.gov.in, .nic.in and a short named list), identifies itself honestly as "AskGovIndiaBot", follows each site's robots.txt and waits between requests.</li>
        <li>It only keeps links that point to an actual file (PDF or Word). It opens the start of each file to confirm that it really is a document, not an error page.</li>
        <li>The title is taken from how the ministry lists the document. Button text ("Download", "View"), recruitment and tender notices, and staff orders are filtered out.</li>
        <li>If a site blocks automated access, we don't try to get around it. We record it on the Coverage page instead.</li>
      </ol>
      <h2>Key national policies</h2>
      <p>Some ministry websites block automated checks, including some that hold major national policies. For a hand-picked list of these documents we confirm each official link in one of three ways, in this order:</p>
      <ol>
        <li>We open the official link and confirm it is the file.</li>
        <li>If the ministry's site blocks us, we check the Internet Archive's saved copy of that exact official address. We still link to the official address, which opens normally in a web browser.</li>
        <li>Or we find the same document on another official government website, and confirm that its first pages name the document.</li>
      </ol>
      <p>Each document's page says which method was used. A document we can't confirm is not shown.</p>
      <h2>Repealed laws</h2>
      <p>We flag a law as repealed only when two things are both true: an Act in force says, in its repeal section, that the law is "hereby repealed", and India Code no longer lists the law as in force. The repealed law's page names the Act that repealed it and links to that section.</p>
      <h2>Summaries</h2>
      <p>We don't write our own summaries of laws. Where India Code gives the law's official long title ("An Act to provide for…"), we show it. Machine-generated abstracts are withheld, because we found many that described the wrong Act.</p>
      <h2>Our rules</h2>
      <ol>
        <li><strong>Government sources only.</strong> We only link to government websites (addresses ending in .gov.in or .nic.in, plus a short named list such as rbi.org.in and sansad.in). If the only copy we have found is on a private website, we say so and do not link to it.</li>
        <li><strong>The exact document.</strong> A link has to open the document named, not an FAQ, a press release or a homepage. Links that don't yet meet this are marked <span class="badge needs_review">⏳ Being verified</span>.</li>
        <li><strong>Visible status.</strong> Each document shows whether it is in force, amended, superseded or repealed, or that its status is not yet confirmed.</li>
        <li><strong>Public corrections.</strong> Anyone can report a broken link, a wrong document or a missing policy. Reports are reviewed before anything changes.</li>
      </ol>
      <h2>Types of documents</h2>
      <dl class="glossary">
        <dt>Act</dt><dd>A law passed by Parliament or a state legislature. It sets out the main rights, duties and powers.</dd>
        <dt>Rules and Regulations</dt><dd>Detailed provisions made by the government or a regulator under an Act, using powers the Act gives them. They have the force of law.</dd>
        <dt>Notification</dt><dd>A formal announcement in the Gazette, for example bringing an Act into force, appointing an authority or amending rules.</dd>
        <dt>Order and Circular</dt><dd>Instructions issued by a ministry, department or regulator, usually to explain or apply a law or policy.</dd>
        <dt>Policy</dt><dd>A government statement of goals and approach (for example a national policy). It guides action but is not itself a law.</dd>
        <dt>Guidelines and SOPs</dt><dd>Practical instructions on how a scheme, law or programme should be carried out.</dd>
        <dt>Scheme</dt><dd>A government programme that provides benefits or support, with its own eligibility rules.</dd>
      </dl>
      <h2>What the badges mean</h2>
      ${Object.entries(TRUST).map(([k, v]) => `<p>${badge(k)} ${esc(v.text)}</p>`).join("")}
      <h2>How it stays up to date</h2>
      <p>Automated jobs check India Code and the ministry and state websites every week. They add newly published documents, update status changes and refresh the Coverage page. The date of the last check appears at the bottom of every page.</p>
      <h2>Open data</h2>
      <p>This is a digital public good: the code is open source and the index is free to reuse with attribution. The official documents remain the property of the Government of India.</p>
      <h2>Not legal advice</h2>
      <p>Summaries and tags are there to help you find documents. Always read the official text, and consult a qualified professional before acting on it.</p>
    </div>`;
  }

  function reportPage(params) {
    setTitle("Report an issue");
    const id = params.get("id") || "";
    const type = params.get("type") || (id ? "broken_link" : "missing_policy");
    view.innerHTML = `<div class="prose">
      <p class="crumbs"><a href="#/">Home</a> › Report an issue</p>
      <h1 class="page-title">Report an issue</h1>
      <p class="muted">Tell us about a broken link, a wrong document, an outdated status, or an official policy we are missing. Reports are published openly as a public corrections log (on GitHub) so anyone can follow what was fixed. Please don't include your name, phone number or other personal information.</p>
      <form id="report" class="panel" novalidate>
        <div class="form-row"><label for="r-type">What is the problem?</label>
          <select id="r-type" name="issue_type">
            ${[["broken_link", "The link is broken"], ["wrong_document", "The link opens the wrong document"], ["outdated", "It is outdated, amended or repealed"], ["wrong_category", "It is in the wrong sector"], ["missing_policy", "An official policy is missing"], ["other", "Something else"]].map(([v, l]) => `<option value="${v}" ${v === type ? "selected" : ""}>${l}</option>`).join("")}
          </select></div>
        <div class="form-row"><label for="r-id">Document (if any)</label><input id="r-id" name="policy_id" type="text" value="${esc(id)}" placeholder="Filled in automatically from a document page"></div>
        <div class="form-row"><label for="r-msg">Details</label><textarea id="r-msg" name="message" maxlength="2000" required placeholder="For a missing policy, include its name and, if you have it, the official link or notification number."></textarea></div>
        <div style="position:absolute;left:-9999px" aria-hidden="true"><label>Leave empty<input name="website" tabindex="-1" autocomplete="off"></label></div>
        <button class="btn" type="submit">Send report</button>
        <div id="r-out" style="margin-top:12px"></div>
      </form></div>`;
    document.getElementById("report").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target), out = document.getElementById("r-out");
      if (fd.get("website")) return;
      const msg = String(fd.get("message") || "").trim();
      if (msg.length < 5) { out.innerHTML = `<div class="err-msg">Please add a few words of detail.</div>`; return; }
      try {
        await api("issue_reports", { body: { issue_type: fd.get("issue_type"), policy_id: String(fd.get("policy_id") || "").slice(0, 200) || null, message: msg.slice(0, 2000), page_url: location.href.slice(0, 500), status: "open" } });
        ev.target.reset();
        out.innerHTML = `<div class="ok-msg">Thank you. Your report has been received and will be reviewed.</div>`;
      } catch (e) { out.innerHTML = `<div class="err-msg">Could not send the report right now. Please try again later.</div>`; }
    });
  }

  const COVER = {
    covered: { label: "Covered", cls: "ok", text: "Documents are collected automatically every week." },
    partial: { label: "Partly covered", cls: "info", text: "Only some documents could be collected so far." },
    planned: { label: "Planned", cls: "info", text: "Not yet imported. Work planned." },
    needs_work: { label: "Not yet readable", cls: "warn", text: "The site works, but our crawler can't read its document lists yet." },
    unreachable: { label: "Not responding", cls: "warn", text: "The site did not respond to our servers." },
    blocked: { label: "Blocks automated access", cls: "bad", text: "The site refuses automated requests. We respect that and don't disguise our crawler." },
    certificate: { label: "Security certificate problem", cls: "bad", text: "We can't confirm that this site's files are genuine." },
    robots: { label: "Asks not to be indexed", cls: "bad", text: "The site's robots.txt asks automated tools to stay out. We respect that." }
  };
  const COVER_ORDER = ["covered", "partial", "needs_work", "unreachable", "blocked", "certificate", "robots", "planned"];

  function privacyPage() {
    setTitle("Privacy and terms");
    view.innerHTML = `<div class="prose">
      <p class="crumbs"><a href="#/">Home</a> › Privacy and terms</p>
      <h1 class="page-title">Privacy and terms</h1>
      <p><strong>AskGov India is an independent public-interest project. It is not affiliated with, endorsed by or run by the Government of India or any state government.</strong> It is in beta and shared for review, so some documents may be missing or mislabelled.</p>
      <h2>What we collect about you</h2>
      <ul>
        <li><strong>No accounts, no sign-up, no tracking.</strong> The site sets no tracking cookies and runs no advertising or analytics scripts.</li>
        <li><strong>Reports you send.</strong> If you use "Report an issue", we store only what you type in the form and the page it is about. The form does not ask for your name, email or phone number; please do not include personal details in it. Reports are used only to correct the index, and each report is copied to a <strong>public</strong> issue on the project's GitHub page so that corrections are open to everyone.</li>
        <li>Like any website, the hosting provider (Netlify) and database provider (Supabase) keep standard short-term server logs, such as IP addresses, for security and reliability.</li>
      </ul>
      <h2>What the index contains</h2>
      <ul>
        <li>Only official, publicly published government documents: Acts, rules, regulations, notifications, policies, guidelines and circulars, with links to the government's own copy.</li>
        <li><strong>No personal information.</strong> We leave out notices about named individuals, such as appointments, transfers, awards and obituaries, even when a government has published them.</li>
        <li>Government Acts, rules and reports may be reproduced and published under Section 52(1)(q) of the Copyright Act, 1957. We list titles and link to the official copy; the documents remain the property of the government that issued them.</li>
      </ul>
      <h2>How documents are collected</h2>
      <p>Automated checks read only public government websites. They identify themselves as "AskGovIndiaBot", follow each site's robots.txt rules, pause between requests and never log in or get around a block. See <a href="#/about">How we verify</a>.</p>
      <h2>Corrections and removal</h2>
      <p>If a listing is wrong, or you believe something should not be listed, use <a href="#/report">Report an issue</a>. We review every report.</p>
      <h2>Not legal advice</h2>
      <p>This site is an index to help you find official documents. Always rely on the official text, and consult a qualified professional before acting on it.</p>
    </div>`;
  }

  async function coveragePage() {
    const my = navSeq;
    setTitle("Coverage");
    view.innerHTML = `<p class="crumbs"><a href="#/">Home</a> › Coverage</p>
      <h1 class="page-title">Coverage: what's in AskGov, and what isn't yet</h1>
      <p class="muted" style="max-width:760px">We want you to know how far you can rely on a search here. This page lists every official source we collect from, how many documents each one gives, and, where a source can't be read, the reason. It is updated automatically after every weekly check.</p>
      <div class="stats cov3" id="cov-stats"><p class="muted">Loading…</p></div>
      <div class="panel" style="margin-top:20px;max-width:860px">
        <h2 class="section" style="margin-top:0">Known gaps, in short</h2>
        <ul>
          <li><b>Some government websites refuse visits from outside India.</b> Our checks run on servers abroad, so about a dozen central ministry websites and about 11 state and UT government websites can't be read yet. Their <b>Acts and Rules are still here</b> (from India Code); what may be missing are their policies, guidelines and circulars. They are listed below as blocked.</li>
          <li><b>A few major national policies are waiting for confirmation.</b> We publish a hand-picked national policy only after confirming that its official link opens the right document. Where the ministry's website blocks our check, the policy stays unpublished until we can confirm it from another official copy or a saved copy in the Internet Archive.</li>
          <li><b>The Gazette of India is only partly included.</b> Some rules, regulations, resolutions and notifications that set rules were read directly from the Gazette of India (egazette.gov.in), each linked to the Gazette's own PDF, mainly from 2020 to 2022 and 2025. Other years are not being added for now. Routine notices are left out (land acquisition, staff matters, single-company or single-product cases), and so is any notice about a named person.</li>
          <li><b>Scanned documents</b> (photocopies with no text layer) are listed and linked, but you can't yet search the words inside them.</li>
        </ul>
        <p><b>Left out on purpose:</b> drafts and documents released for public comment, discussion and consultation papers, court and tribunal orders about individual cases (we keep orders that set general rules), lists of names and results, notices about named individuals (appointments, awards, obituaries, orders against a named person).</p>
        <p><b>Coming later:</b> government schemes (eligibility, benefits and scheme guidelines), older documents that the official sources have not put online in a readable form, and more state policies as state websites become readable. This Beta version covers Acts and Rules (central and state), major national policies, and guidelines and circulars from the ministry and state websites we can read.</p>
      </div>
      <div id="cov-body"></div>`;
    let sum, rows, statesCov = [];
    try {
      [sum, rows, statesCov] = await Promise.all([api("v_coverage_summary?select=*"), api("v_coverage?select=*&order=name.asc"),
        api("v_state_coverage?select=*&order=jurisdiction.asc").catch(() => [])]);
    } catch (e) { if (!stale(my)) showError(e); return; }
    if (stale(my)) return;
    const s = sum[0] || {};
    document.getElementById("cov-stats").innerHTML = `
      <div class="stat"><b>${fmtNum(s.total_documents)}</b><span>official documents in total</span></div>
      <div class="stat"><b>${fmtNum(s.central_laws)}</b><span>central Acts, Rules and notifications</span></div>
      <div class="stat"><b>${fmtNum(s.state_laws)}</b><span>state laws from ${fmtNum(s.states)} states and UTs</span></div>
      <div class="stat"><b>${fmtNum(s.sections)}</b><span>law sections searchable word by word</span></div>
      <div class="stat"><b>${fmtNum(s.website_documents)}</b><span>guidelines and circulars from ministry sites</span></div>
      <div class="stat"><b>${fmtNum(s.sites_covered)} of ${fmtNum(s.sites_total)}</b><span>ministry and regulator websites readable</span></div>`;
    const dbs = rows.filter((r) => r.kind === "database");
    const sites = rows.filter((r) => r.kind !== "database");
    const counts = {};
    sites.forEach((r) => { counts[r.status] = (counts[r.status] || 0) + 1; });
    const total = sites.length || 1;
    const pill = (st) => `<span class="cov-pill ${COVER[st] ? COVER[st].cls : ""}">${esc(COVER[st] ? COVER[st].label : st)}</span>`;
    const docsLink = (r) => r.documents ? `<a href="#/search?ministry=${enc(r.name)}">${fmtNum(r.documents)} documents</a>` : `<span class="muted">0 documents</span>`;
    const groups = COVER_ORDER.filter((st) => counts[st]).map((st) => {
      const list = sites.filter((r) => r.status === st).sort((a, b) => (b.documents - a.documents) || a.name.localeCompare(b.name));
      const alt = list.find((r) => r.alternative);
      return `<details class="cov-group" ${st === "covered" || st === "blocked" ? "open" : ""}>
        <summary>${pill(st)} <b>${list.length}</b> ${list.length === 1 ? "site" : "sites"} <span class="muted">· ${esc(COVER[st] ? COVER[st].text : "")}</span></summary>
        ${alt ? `<p class="cov-alt"><b>Where to find these documents meanwhile:</b> ${esc(alt.alternative)}</p>` : ""}
        <ul class="cov-list">${list.map((r) => `<li>
          <div class="cov-name"><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.name)}</a> <span class="muted">${esc(hostOf(r.url))}</span></div>
          <div class="cov-meta">${docsLink(r)}${!["covered", "partial"].includes(st) && r.reason ? ` · <span class="muted">${esc(r.reason)}</span>` : ""}</div>
        </li>`).join("")}</ul></details>`;
    }).join("");
    document.getElementById("cov-body").innerHTML = `
      <h2 class="section">Official databases</h2>
      <ul class="cov-list panel">${dbs.sort((a, b) => COVER_ORDER.indexOf(a.status) - COVER_ORDER.indexOf(b.status)).map((r) => `<li>
        <div class="cov-name">${pill(r.status)} <a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.name)}</a></div>
        <div class="cov-meta">${r.status === "covered" ? `<b>${fmtNum(s.central_laws + s.state_laws)} documents</b> · ` : ""}<span class="muted">${esc(r.reason || "")}</span></div></li>`).join("")}</ul>
      ${statesCov.length ? `<h2 class="section">State governments</h2>
      <p class="muted" style="max-width:760px"><b>Every state's Acts and Rules that India Code publishes are here.</b> State <b>policies, government orders and circulars</b> are only partly covered: many state websites cannot be read from our servers yet, so for most states only a handful of policy documents are listed. Check the state's own website for the latest orders.</p>
      <div class="panel" style="overflow-x:auto"><table class="cov-table">
        <thead><tr><th scope="col">State or UT</th><th scope="col">Acts and Rules</th><th scope="col">Policies, orders and circulars</th></tr></thead>
        <tbody>${statesCov.map((r) => `<tr><th scope="row"><a href="#/search?state=${enc(r.jurisdiction)}">${esc(r.jurisdiction)}</a></th>
          <td>${fmtNum(r.laws)}</td>
          <td>${r.website_documents >= 20 ? `${fmtNum(r.website_documents)}` : r.website_documents > 0 ? `${fmtNum(r.website_documents)} <span class="muted">· partial</span>` : `<span class="muted">not yet covered</span>`}</td></tr>`).join("")}</tbody>
      </table></div>` : ""}
      <h2 class="section">Ministry, regulator and state government websites</h2>
      <p class="muted">For guidelines, SOPs, circulars and orders that are not on India Code. We check ${fmtNum(sites.length)} official websites.</p>
      <div class="cov-bar" role="img" aria-label="${COVER_ORDER.filter((st) => counts[st]).map((st) => `${counts[st]} ${COVER[st].label}`).join(", ")}">
        ${COVER_ORDER.filter((st) => counts[st]).map((st) => `<span class="${COVER[st].cls}" style="flex:${counts[st]}" title="${esc(COVER[st].label)}: ${counts[st]}"></span>`).join("")}
      </div>
      <p class="cov-legend">${COVER_ORDER.filter((st) => counts[st]).map((st) => `${pill(st)} ${counts[st]}`).join(" ")}</p>
      ${groups}
      <div class="panel" style="margin-top:20px">
        <p><b>Important:</b> when a ministry's website can't be read, its <b>laws are still here</b>. Acts, Rules and statutory notifications come from India Code, which covers every ministry. What may be missing are its non-statutory guidelines, circulars and office memoranda.</p>
        <p>Know an official source or document we're missing? <a href="#/report?type=missing_policy">Tell us</a>.</p>
        <p class="muted">Last checked: ${esc(fmtDate((s.last_checked || "").slice(0, 10)))}</p>
      </div>`;
  }

  /* ---------- router ---------- */
  async function route() {
    const { parts, params } = parseHash();
    lastQuery = "";
    navSeq++;
    window.scrollTo(0, 0);
    try {
      if (!parts.length) await home();
      else if (parts[0] === "sectors") await sectorsPage();
      else if (parts[0] === "sector" && parts[1]) await listing("sector", parts[1], params);
      else if (parts[0] === "search") await listing("search", null, params);
      else if (parts[0] === "p" && parts[1]) await policyPage(parts[1], params);
      else if (parts[0] === "about") aboutPage();
      else if (parts[0] === "coverage") await coveragePage();
      else if (parts[0] === "report") reportPage(params);
      else if (parts[0] === "privacy") privacyPage();
      else view.innerHTML = `<div class="empty pad">Page not found. <a href="#/">Go home</a></div>`;
    } catch (e) { showError(e); }
    document.getElementById("main").focus({ preventScroll: true });
  }

  document.addEventListener("submit", (ev) => {
    if (!ev.target.matches("[data-search]")) return;
    ev.preventDefault();
    const q = new FormData(ev.target).get("q").toString().trim();
    if (q) location.hash = "#/search?q=" + enc(q);
  });
  document.addEventListener("click", (ev) => { if (ev.target.closest("[data-reload]")) location.reload(); });
  window.addEventListener("hashchange", route);
  route();
  api("v_last_run?select=finished_at&order=finished_at.desc&limit=1").then((r) => {
    if (r[0]) document.getElementById("footer-updated").textContent = "Sources last checked " + fmtDate(r[0].finished_at.slice(0, 10));
  }).catch(() => {});
})();
