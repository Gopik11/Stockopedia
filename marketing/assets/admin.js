/**
 * Global superadmin console for an AI-driven market platform.
 * One login reaches both regional APIs. Combined totals include only live markets.
 */
(function () {
  const REGIONS = {
    us: { label: "United States", short: "US", origin: "https://us.nextiquity.com", api: "https://us.nextiquity.com/api" },
    in: { label: "India", short: "IN", origin: "https://in.nextiquity.com", api: "https://in.nextiquity.com/api" },
  };
  const STORAGE_KEY = "nq_superadmin_sessions";
  const NOTES_KEY = "nq_superadmin_notes";
  const MODULES = [
    { name: "Anthropic company synopsis", env: "ANTHROPIC_API_KEY", note: "Company Overview on stock detail. Blank disables it honestly." },
    { name: "LangGraph analysis", env: "ENABLE_LANGGRAPH_GRAPHS", note: "Holdings, hidden gems, and weekly report graphs. Off until opted in." },
    { name: "Recommendations", env: "ENABLE_RECOMMENDATIONS", note: "Buy / Hold / Sell labels. Off by default; India needs SEBI RA registration." },
    { name: "Market data", env: "MARKET_DATA_API_KEY", note: "Licensed feed. India staging can use free Yahoo EOD." },
    { name: "Alert email", env: "SMTP_HOST", note: "Daily alert delivery. Alerts still compute if SMTP is blank." },
    { name: "JWT / broker keys", env: "JWT_SECRET_KEY", note: "Required in production. Rotate only with a planned session reset." },
  ];

  const $ = (id) => document.getElementById(id);
  const loginPanel = $("login-panel");
  const consoleEl = $("console");
  const form = $("admin-form");
  const errorEl = $("admin-error");
  const submitBtn = $("admin-submit");
  const signedInAs = $("signed-in-as");
  const signOutBtn = $("sign-out");
  const refreshAll = $("refresh-all");
  const marketChips = $("market-chips");
  const marketBanner = $("market-banner");
  const kpiStrip = $("kpi-strip");
  const overviewEl = $("overview");
  const revenueEl = $("revenue");
  const tenantsEl = $("tenants");
  const tenantSearch = $("tenant-search");
  const tenantMarket = $("tenant-market");
  const refreshTenants = $("refresh-tenants");
  const tenantDetail = $("tenant-detail");
  const resetForm = $("reset-form");
  const resetResult = $("reset-result");
  const resetError = $("reset-error");
  const staffForm = $("staff-form");
  const staffResult = $("staff-result");
  const staffError = $("staff-error");
  const auditEl = $("audit");
  const auditMarket = $("audit-market");
  const refreshAudit = $("refresh-audit");
  const healthEl = $("health");
  const configCatalog = $("config-catalog");
  const notesForm = $("notes-form");
  const notesField = $("operator-notes");
  const notesSaved = $("notes-saved");

  let sessions = loadSessions();
  let lastReports = {};
  let tenantRows = [];

  function loadSessions() {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || sessionStorage.getItem(STORAGE_KEY) || "{}"); }
    catch { return {}; }
  }
  function saveSessions() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
    } catch {}
  }
  function showError(msg) {
    if (!errorEl) return;
    errorEl.hidden = false;
    errorEl.textContent = msg;
  }
  function clearError() {
    if (!errorEl) return;
    errorEl.hidden = true;
    errorEl.textContent = "";
  }
  function signedInRegions() {
    return Object.keys(sessions).filter((k) => sessions[k] && sessions[k].access);
  }
  function money(cents, region) {
    const n = Number(cents || 0) / 100;
    if (region === "in") return "INR " + n.toLocaleString(undefined, { maximumFractionDigits: 0 });
    return "USD " + n.toLocaleString(undefined, { maximumFractionDigits: 0 });
  }
  function val(id) {
    const el = $(id);
    return el && typeof el.value === "string" ? el.value.trim() : "";
  }
  function setHidden(el, hidden) {
    if (!el) return;
    el.hidden = hidden;
  }
  function esc(s) {
    const map = {
      "&": ["&", "amp", ";"].join(""),
      "<": ["&", "lt", ";"].join(""),
      ">": ["&", "gt", ";"].join(""),
      '"': ["&", "quot", ";"].join(""),
      "'": ["&", "#39", ";"].join(""),
    };
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => map[c] || c);
  }
  function badge(text, kind) {
    return '<span class="badge badge-' + (kind || "neutral") + '">' + esc(text || "-") + "</span>";
  }
  function statusKind(status) {
    const s = String(status || "").toLowerCase();
    if (s === "active") return "good";
    if (s === "trialing" || s === "trial") return "warn";
    if (s === "past_due" || s === "canceled" || s === "disabled") return "bad";
    return "neutral";
  }

  async function loginRegion(region, email, password) {
    const response = await fetch(region.api + "/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ email, password }),
    });
    let payload = null;
    try { payload = await response.json(); } catch { payload = null; }
    if (!response.ok) {
      const detail = (payload && (payload.detail || payload.message)) || ("Sign-in failed (" + response.status + ")");
      throw new Error(typeof detail === "string" ? detail : "Sign-in failed");
    }
    if (!payload || !payload.access_token) throw new Error("Login response missing token");
    return { access: payload.access_token, refresh: payload.refresh_token, email };
  }

  async function api(regionKey, path, options) {
    options = options || {};
    const session = sessions[regionKey];
    if (!session) throw new Error("Not signed in");
    const response = await fetch(REGIONS[regionKey].api + path, Object.assign({}, options, {
      headers: Object.assign({
        Accept: "application/json",
        Authorization: "Bearer " + session.access,
      }, options.body ? { "Content-Type": "application/json" } : {}, options.headers || {}),
    }));
    if (response.status === 401) {
      delete sessions[regionKey];
      saveSessions();
      throw new Error("Session expired");
    }
    if (!response.ok) {
      let detail = "Request failed (" + response.status + ")";
      try { const body = await response.json(); detail = body.detail || body.message || detail; } catch (e) {}
      throw new Error(typeof detail === "string" ? detail : "Request failed");
    }
    if (response.status === 204) return null;
    return response.json();
  }

  async function health(regionKey) {
    const response = await fetch(REGIONS[regionKey].api + "/health", { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error("Health " + response.status);
    return response.json();
  }

  function renderChips() {
    if (!marketChips) return;
    const live = signedInRegions();
    marketChips.hidden = !live.length;
    marketChips.innerHTML = Object.keys(REGIONS).map((key) => {
      const on = live.indexOf(key) !== -1;
      return '<span class="chip ' + (on ? "chip-live" : "chip-off") + '">' + REGIONS[key].short + " · " + (on ? "live" : "offline") + "</span>";
    }).join("");
    if (marketBanner) {
      const missing = Object.keys(REGIONS).filter((k) => live.indexOf(k) === -1);
      if (live.length && missing.length) {
        marketBanner.hidden = false;
        marketBanner.textContent = missing.map((k) => REGIONS[k].label).join(" and ") + " did not sign in. Totals below are not global — set the same superadmin on that stack.";
      } else {
        marketBanner.hidden = true;
      }
    }
  }

  function showConsole() {
    const regions = signedInRegions();
    if (!regions.length) {
      setHidden(loginPanel, false);
      setHidden(consoleEl, true);
      setHidden(signedInAs, true);
      setHidden(signOutBtn, true);
      setHidden(refreshAll, true);
      setHidden(marketChips, true);
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = "Sign in";
      }
      return;
    }
    setHidden(loginPanel, true);
    setHidden(consoleEl, false);
    setHidden(signedInAs, false);
    setHidden(signOutBtn, false);
    setHidden(refreshAll, false);
    renderChips();
    if (signedInAs) signedInAs.textContent = sessions[regions[0]].email;
    refreshData();
  }

  async function refreshData() {
    await loadOverview();
    await loadTenants();
    await loadHealth();
  }

  async function loadOverview() {
    if (kpiStrip) kpiStrip.innerHTML = "<p class='muted'>Loading…</p>";
    if (overviewEl) overviewEl.innerHTML = "";
    if (revenueEl) revenueEl.innerHTML = "";
    lastReports = {};
    const cards = [];
    for (const key of signedInRegions()) {
      try {
        const report = await api(key, "/platform/reports/overview");
        lastReports[key] = report;
        cards.push({ key, report });
      } catch (err) {
        cards.push({ key, error: err.message });
      }
    }
    const totals = cards.reduce((acc, c) => {
      if (!c.report) return acc;
      acc.orgs += c.report.total_orgs || 0;
      acc.users += c.report.total_users || 0;
      acc.new7 += c.report.new_orgs_last_7_days || 0;
      acc.new30 += c.report.new_orgs_last_30_days || 0;
      acc.mrr += c.report.estimated_mrr_cents || 0;
      acc.seats += c.report.total_seats_used || 0;
      return acc;
    }, { orgs: 0, users: 0, new7: 0, new30: 0, mrr: 0, seats: 0 });
    const liveLabel = signedInRegions().length === Object.keys(REGIONS).length ? "All markets" : "Signed-in markets";
    const split = cards.map((c) => c.report ? (REGIONS[c.key].short + " " + money(c.report.estimated_mrr_cents, c.key)) : (REGIONS[c.key].short + " —")).join(" · ");

    if (kpiStrip) {
      kpiStrip.innerHTML =
        '<article class="kpi"><span>Estimated MRR</span><strong>' + money(totals.mrr) + "</strong><small>" + liveLabel + " · " + split + "</small></article>" +
        '<article class="kpi"><span>Seats</span><strong>' + totals.seats + "</strong><small>" + totals.users + " users</small></article>" +
        '<article class="kpi"><span>Organizations</span><strong>' + totals.orgs + "</strong><small>" + totals.new30 + " new in 30d</small></article>" +
        '<article class="kpi"><span>New 7 days</span><strong>' + totals.new7 + "</strong><small>" + signedInRegions().map((k) => REGIONS[k].short).join(" + ") + "</small></article>";
    }
    if (overviewEl) {
      overviewEl.innerHTML = cards.map((c) => {
        if (c.error) return '<article class="stat-card"><h3>' + REGIONS[c.key].label + "</h3><p class='muted'>" + esc(c.error) + "</p></article>";
        const r = c.report;
        return '<article class="stat-card"><h3>' + REGIONS[c.key].label + "</h3><dl>" +
          "<div><dt>Orgs</dt><dd>" + r.total_orgs + "</dd></div>" +
          "<div><dt>Users</dt><dd>" + r.total_users + "</dd></div>" +
          "<div><dt>New 7d / 30d</dt><dd>" + r.new_orgs_last_7_days + " / " + r.new_orgs_last_30_days + "</dd></div>" +
          "<div><dt>Est. MRR</dt><dd>" + money(r.estimated_mrr_cents, c.key) + "</dd></div>" +
          "<div><dt>Admins</dt><dd>" + r.platform_admin_count + "</dd></div>" +
          "<div><dt>Disabled</dt><dd>" + r.disabled_user_count + "</dd></div>" +
          "</dl></article>";
      }).join("");
    }
    if (revenueEl) {
      revenueEl.innerHTML =
        '<table class="data-table"><thead><tr><th>Market</th><th>Est. MRR</th><th>Orgs by plan</th><th>Subscription status</th></tr></thead><tbody>' +
        cards.map((c) => {
          if (c.error) return "<tr><td>" + REGIONS[c.key].label + "</td><td colspan=\"3\" class=\"muted\">" + esc(c.error) + "</td></tr>";
          const r = c.report;
          const plans = Object.keys(r.orgs_by_plan || {}).map((k) => esc(k) + ": " + r.orgs_by_plan[k]).join(", ") || "—";
          const subs = Object.keys(r.orgs_by_subscription_status || {}).map((k) => esc(k) + ": " + r.orgs_by_subscription_status[k]).join(", ") || "—";
          return "<tr><td>" + REGIONS[c.key].label + "</td><td>" + money(r.estimated_mrr_cents, c.key) + "</td><td>" + plans + "</td><td>" + subs + "</td></tr>";
        }).join("") +
        "</tbody></table>" +
        "<p class=\"muted\" style=\"margin-top:0.75rem\">Estimated from active plan prices on each stack. Trialing orgs are not billed yet. Not an invoice.</p>";
    }
  }

  async function loadTenants() {
    if (!tenantsEl) return;
    tenantsEl.innerHTML = "<p class='muted'>Loading…</p>";
    setHidden(tenantDetail, true);
    const q = tenantSearch ? tenantSearch.value.trim() : "";
    const filter = tenantMarket ? tenantMarket.value : "";
    tenantRows = [];
    for (const key of signedInRegions()) {
      if (filter && filter !== key) continue;
      try {
        const orgs = await api(key, "/platform/orgs" + (q ? "?q=" + encodeURIComponent(q) : ""));
        for (const org of orgs || []) tenantRows.push({ region: key, org });
      } catch (err) {
        tenantRows.push({ region: key, error: err.message });
      }
    }
    if (!tenantRows.length) { tenantsEl.innerHTML = "<p class='muted'>No tenants found.</p>"; return; }
    tenantsEl.innerHTML =
      '<table class="data-table"><thead><tr><th>Market</th><th>Name</th><th>Plan</th><th>Status</th><th>Created</th><th></th></tr></thead><tbody>' +
      tenantRows.map((r, i) => {
        if (r.error) return "<tr><td>" + REGIONS[r.region].label + "</td><td colspan=\"5\" class=\"muted\">" + esc(r.error) + "</td></tr>";
        const o = r.org;
        const created = o.created_at ? new Date(o.created_at).toLocaleDateString() : "—";
        const name = (o.name || "").replace(/ workspace$/i, "");
        return "<tr>" +
          "<td>" + badge(REGIONS[r.region].short, r.region === "us" ? "us" : "in") + "</td>" +
          "<td>" + esc(name) + " <span class=\"muted\">" + esc(o.slug || "") + "</span></td>" +
          "<td>" + badge(o.plan_code || "—", "neutral") + "</td>" +
          "<td>" + badge(o.subscription_status || o.status || "—", statusKind(o.subscription_status || o.status)) + "</td>" +
          "<td>" + created + "</td>" +
          "<td><a class=\"btn btn-ghost btn-tiny\" href=\"admin-tenant.html?region=" + r.region + "&org=" + encodeURIComponent(o.id) + "\" target=\"_blank\" rel=\"noopener\">Manage</a></td>" +
          "</tr>";
      }).join("") +
      "</tbody></table>";
  }

  async function showTenant(index) {
    const row = tenantRows[index];
    if (!row || !row.org || !tenantDetail) return;
    tenantDetail.hidden = false;
    tenantDetail.innerHTML = "<p class='muted'>Loading…</p>";
    try {
      const detail = await api(row.region, "/platform/orgs/" + row.org.id);
      const ent = detail.entitlements || {};
      tenantDetail.innerHTML =
        '<div class="detail-head"><div><h3>' + esc(detail.name) + "</h3><p class=\"muted\">" + REGIONS[row.region].label + " · " + esc(detail.slug) + "</p></div>" +
        '<button type="button" class="btn btn-ghost btn-tiny" id="close-detail">Close</button></div>' +
        '<dl class="detail-grid">' +
        "<div><dt>Plan</dt><dd>" + badge(detail.plan_code, "neutral") + "</dd></div>" +
        "<div><dt>Status</dt><dd>" + badge(detail.subscription_status, statusKind(detail.subscription_status)) + "</dd></div>" +
        "<div><dt>Seats</dt><dd>" + (ent.seats_used != null ? ent.seats_used : "—") + " / " + (ent.seat_limit != null ? ent.seat_limit : "—") + "</dd></div>" +
        "<div><dt>Accounts</dt><dd>" + (ent.accounts_used != null ? ent.accounts_used : "—") + " / " + (ent.account_limit != null ? ent.account_limit : "—") + "</dd></div>" +
        "<div><dt>Edition</dt><dd>" + esc(ent.edition || "—") + "</dd></div>" +
        "<div><dt>Access</dt><dd>" + (ent.access ? badge("open", "good") : badge("blocked", "bad")) + "</dd></div>" +
        "</dl>" +
        '<form class="admin-form inline-form" id="patch-form">' +
        '<label class="field"><span>Plan</span><input id="patch-plan" value="' + esc(detail.plan_code || "") + '" /></label>' +
        '<label class="field"><span>Status</span><input id="patch-status" value="' + esc(detail.subscription_status || "") + '" /></label>' +
        '<button type="submit" class="btn btn-primary">Update subscription</button></form>' +
        '<p id="patch-msg" class="muted"></p>';
      $("close-detail").addEventListener("click", () => { tenantDetail.hidden = true; });
      $("patch-form").addEventListener("submit", async (event) => {
        event.preventDefault();
        const msg = $("patch-msg");
        try {
          await api(row.region, "/platform/orgs/" + row.org.id + "/subscription", {
            method: "PATCH",
            body: JSON.stringify({
              plan_code: val("patch-plan") || null,
              status: val("patch-status") || null,
            }),
          });
          if (msg) msg.textContent = "Updated.";
          loadTenants();
          loadOverview();
        } catch (err) {
          if (msg) msg.textContent = err.message;
        }
      });
    } catch (err) {
      tenantDetail.innerHTML = "<p class=\"muted\">" + esc(err.message) + "</p>";
    }
  }

  async function loadAudit() {
    if (!auditEl) return;
    const key = (auditMarket && auditMarket.value) || "us";
    if (!sessions[key]) {
      auditEl.innerHTML = "<p class='muted'>Not signed in to " + REGIONS[key].label + ".</p>";
      return;
    }
    auditEl.innerHTML = "<p class='muted'>Loading…</p>";
    try {
      const rows = await api(key, "/platform/audit");
      if (!rows || !rows.length) { auditEl.innerHTML = "<p class='muted'>No audit entries.</p>"; return; }
      auditEl.innerHTML =
        '<table class="data-table"><thead><tr><th>When</th><th>Action</th><th>Target</th></tr></thead><tbody>' +
        rows.slice(0, 100).map((e) => "<tr>" +
          "<td>" + (e.created_at ? new Date(e.created_at).toLocaleString() : "—") + "</td>" +
          "<td>" + esc(e.action) + "</td>" +
          "<td>" + esc(e.target || "—") + "</td>" +
          "</tr>").join("") +
        "</tbody></table>";
    } catch (err) {
      auditEl.innerHTML = "<p class='muted'>" + esc(err.message) + "</p>";
    }
  }

  async function loadHealth() {
    if (!healthEl || !configCatalog) return;
    healthEl.innerHTML = "<p class='muted'>Checking…</p>";
    const blocks = [];
    for (const key of Object.keys(REGIONS)) {
      try {
        const h = await health(key);
        blocks.push({ key, health: h, signedIn: !!sessions[key] });
      } catch (err) {
        blocks.push({ key, error: err.message, signedIn: !!sessions[key] });
      }
    }
    healthEl.innerHTML = blocks.map((b) => {
      if (b.error) return '<article class="stat-card"><h3>' + REGIONS[b.key].label + "</h3><p class='muted'>" + esc(b.error) + "</p></article>";
      const h = b.health;
      return '<article class="stat-card"><h3>' + REGIONS[b.key].label + "</h3><dl>" +
        "<div><dt>API</dt><dd>" + badge(h.status || "ok", h.status === "ok" ? "good" : "warn") + "</dd></div>" +
        "<div><dt>Database</dt><dd>" + badge(h.database, h.database === "ok" ? "good" : "bad") + "</dd></div>" +
        "<div><dt>Redis</dt><dd>" + badge(h.redis, h.redis === "ok" ? "good" : "bad") + "</dd></div>" +
        "<div><dt>Console</dt><dd>" + badge(b.signedIn ? "signed in" : "offline", b.signedIn ? "good" : "warn") + "</dd></div>" +
        "</dl></article>";
    }).join("");

    configCatalog.innerHTML = MODULES.map((m) =>
      '<article class="config-card"><h3>' + esc(m.name) + "</h3><code>" + esc(m.env) + "</code><p>" + esc(m.note) + "</p>" +
      "<p class=\"muted\">Set on each VPS .env, then restart that backend. Not editable from the browser.</p></article>"
    ).join("");
  }

  function switchTab(name) {
    document.querySelectorAll(".tab").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.tab === name);
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.hidden = panel.id !== "panel-" + name;
    });
    if (name === "audit") loadAudit();
    if (name === "intelligence") loadHealth();
  }

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearError();
      const email = val("email");
      const password = val("password");
      if (!email || !password) {
        showError("Email and password are required.");
        return;
      }
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Signing in…";
      }
      sessions = {};
      const errors = [];
      for (const key of Object.keys(REGIONS)) {
        try { sessions[key] = await loginRegion(REGIONS[key], email, password); }
        catch (err) { errors.push(REGIONS[key].label + ": " + err.message); }
      }
      saveSessions();
      if (!signedInRegions().length) {
        showError(errors.join(" · ") || "Sign-in failed on both markets.");
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Sign in";
        }
        return;
      }
      if (errors.length) showError("Partial sign-in. " + errors.join(" · "));
      showConsole();
    });
  }

  if (signOutBtn) {
    signOutBtn.addEventListener("click", () => {
      sessions = {};
      try { localStorage.removeItem(STORAGE_KEY); sessionStorage.removeItem(STORAGE_KEY); } catch (e) {}
      showConsole();
    });
  }
  if (refreshAll) refreshAll.addEventListener("click", refreshData);
  if (refreshTenants) refreshTenants.addEventListener("click", loadTenants);
  if (tenantSearch) tenantSearch.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); loadTenants(); }
  });
  if (tenantMarket) tenantMarket.addEventListener("change", loadTenants);
  // Manage opens admin-tenant.html in a new tab.
  if (refreshAudit) refreshAudit.addEventListener("click", loadAudit);
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  if (resetForm) {
    resetForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      setHidden(resetResult, true);
      setHidden(resetError, true);
      const regionKey = val("reset-region") || "us";
      const email = val("reset-email");
      if (!sessions[regionKey]) {
        if (resetError) { resetError.hidden = false; resetError.textContent = "Not signed in to " + REGIONS[regionKey].label + "."; }
        return;
      }
      try {
        const users = await api(regionKey, "/platform/users?q=" + encodeURIComponent(email));
        const user = (users || []).find((u) => u.email.toLowerCase() === email.toLowerCase());
        if (!user) throw new Error("No user with that email on this market.");
        const link = await api(regionKey, "/platform/users/" + user.id + "/password-link", { method: "POST" });
        const url = REGIONS[regionKey].origin + "/set-password#token=" + encodeURIComponent(link.token);
        if (resetResult) {
          resetResult.hidden = false;
          resetResult.innerHTML = "One-time link (expires " + new Date(link.expires_at).toLocaleString() + "):<br><a href=\"" + url + "\" target=\"_blank\" rel=\"noopener\">" + url + "</a>";
        }
      } catch (err) {
        if (resetError) { resetError.hidden = false; resetError.textContent = err.message || "Could not issue link"; }
      }
    });
  }

  if (staffForm) {
    staffForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      setHidden(staffResult, true);
      setHidden(staffError, true);
      const regionKey = val("staff-region") || "us";
      const email = val("staff-email");
      const role = val("staff-role") || "billing_ops";
      if (!sessions[regionKey]) {
        if (staffError) { staffError.hidden = false; staffError.textContent = "Not signed in to " + REGIONS[regionKey].label + "."; }
        return;
      }
      try {
        const res = await api(regionKey, "/platform/staff", {
          method: "POST",
          body: JSON.stringify({ email, platform_role: role }),
        });
        let html = esc(res.user.email) + " is now " + esc(res.user.platform_role) + ".";
        if (res.setup_link && res.setup_link.token) {
          const url = REGIONS[regionKey].origin + "/set-password#token=" + encodeURIComponent(res.setup_link.token);
          html += "<br>Setup link: <a href=\"" + url + "\" target=\"_blank\" rel=\"noopener\">" + url + "</a>";
        }
        if (staffResult) { staffResult.hidden = false; staffResult.innerHTML = html; }
      } catch (err) {
        if (staffError) { staffError.hidden = false; staffError.textContent = err.message; }
      }
    });
  }

  if (notesField) {
    try { notesField.value = localStorage.getItem(NOTES_KEY) || ""; } catch (e) {}
  }
  if (notesForm) {
    notesForm.addEventListener("submit", (event) => {
      event.preventDefault();
      try { localStorage.setItem(NOTES_KEY, notesField ? notesField.value : ""); } catch (e) {}
      if (notesSaved) notesSaved.hidden = false;
    });
  }

  showConsole();
})();
