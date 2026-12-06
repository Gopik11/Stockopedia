/**
 * Region-agnostic superadmin console.
 * One login reaches both regional platform APIs. Aggregates overview,
 * revenue, tenants, password resets, and a settings summary.
 */
(function () {
  const REGIONS = {
    us: { label: "United States", origin: "https://us.nextiquity.com", api: "https://us.nextiquity.com/api" },
    in: { label: "India", origin: "https://in.nextiquity.com", api: "https://in.nextiquity.com/api" },
  };
  const STORAGE_KEY = "nq_superadmin_sessions";

  const loginPanel = document.getElementById("login-panel");
  const consoleEl = document.getElementById("console");
  const form = document.getElementById("admin-form");
  const errorEl = document.getElementById("admin-error");
  const submitBtn = document.getElementById("admin-submit");
  const signedInAs = document.getElementById("signed-in-as");
  const signOutBtn = document.getElementById("sign-out");
  const globalStats = document.getElementById("global-stats");
  const overviewEl = document.getElementById("overview");
  const revenueEl = document.getElementById("revenue");
  const tenantsEl = document.getElementById("tenants");
  const tenantSearch = document.getElementById("tenant-search");
  const refreshTenants = document.getElementById("refresh-tenants");
  const resetForm = document.getElementById("reset-form");
  const resetResult = document.getElementById("reset-result");
  const resetError = document.getElementById("reset-error");
  const settingsEl = document.getElementById("settings");

  let sessions = loadSessions();
  let lastReports = {};

  function loadSessions() {
    try { return JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "{}"); }
    catch { return {}; }
  }
  function saveSessions() { sessionStorage.setItem(STORAGE_KEY, JSON.stringify(sessions)); }
  function showError(msg) { errorEl.hidden = false; errorEl.textContent = msg; }
  function clearError() { errorEl.hidden = true; errorEl.textContent = ""; }
  function signedInRegions() { return Object.keys(sessions).filter((k) => sessions[k] && sessions[k].access); }
  function money(cents) { return `$${(Number(cents || 0) / 100).toLocaleString(undefined, { maximumFractionDigits: 0 })}`; }

  async function loginRegion(region, email, password) {
    const response = await fetch(`${region.api}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ email, password }),
    });
    let payload = null;
    try { payload = await response.json(); } catch { payload = null; }
    if (!response.ok) {
      const detail = (payload && (payload.detail || payload.message)) || `Sign-in failed (${response.status})`;
      throw new Error(typeof detail === "string" ? detail : "Sign-in failed");
    }
    if (!payload.access_token) throw new Error("Login response missing token");
    return { access: payload.access_token, refresh: payload.refresh_token, email };
  }

  async function api(regionKey, path, options = {}) {
    const session = sessions[regionKey];
    if (!session) throw new Error("Not signed in");
    const response = await fetch(`${REGIONS[regionKey].api}${path}`, {
      ...options,
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${session.access}`,
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(options.headers || {}),
      },
    });
    if (response.status === 401) {
      delete sessions[regionKey];
      saveSessions();
      throw new Error("Session expired");
    }
    if (!response.ok) {
      let detail = `Request failed (${response.status})`;
      try { const body = await response.json(); detail = body.detail || body.message || detail; } catch {}
      throw new Error(typeof detail === "string" ? detail : "Request failed");
    }
    if (response.status === 204) return null;
    return response.json();
  }

  function showConsole() {
    const regions = signedInRegions();
    if (!regions.length) {
      loginPanel.hidden = false;
      consoleEl.hidden = true;
      signedInAs.hidden = true;
      signOutBtn.hidden = true;
      return;
    }
    loginPanel.hidden = true;
    consoleEl.hidden = false;
    signedInAs.hidden = false;
    signOutBtn.hidden = false;
    signedInAs.textContent = `${sessions[regions[0]].email} · ${regions.map((r) => REGIONS[r].label).join(" + ")}`;
    loadOverview();
    loadTenants();
    loadSettings();
  }

  async function loadOverview() {
    globalStats.innerHTML = "<p class='muted'>Loading…</p>";
    overviewEl.innerHTML = "";
    revenueEl.innerHTML = "";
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

    globalStats.innerHTML = `
      <article class="stat-card"><h3>All markets</h3><dl>
        <div><dt>Orgs</dt><dd>${totals.orgs}</dd></div>
        <div><dt>Users</dt><dd>${totals.users}</dd></div>
        <div><dt>New 7d</dt><dd>${totals.new7}</dd></div>
        <div><dt>Est. MRR</dt><dd>${money(totals.mrr)}</dd></div>
      </dl></article>`;

    overviewEl.innerHTML = cards.map((c) => {
      if (c.error) return `<article class="stat-card"><h3>${REGIONS[c.key].label}</h3><p class="muted">${c.error}</p></article>`;
      const r = c.report;
      return `<article class="stat-card"><h3>${REGIONS[c.key].label}</h3><dl>
        <div><dt>Orgs</dt><dd>${r.total_orgs}</dd></div>
        <div><dt>Users</dt><dd>${r.total_users}</dd></div>
        <div><dt>New 7d / 30d</dt><dd>${r.new_orgs_last_7_days} / ${r.new_orgs_last_30_days}</dd></div>
        <div><dt>Est. MRR</dt><dd>${money(r.estimated_mrr_cents)}</dd></div>
      </dl></article>`;
    }).join("");

    revenueEl.innerHTML = `
      <div class="revenue-grid">
        <div><span>Combined estimated MRR</span><strong>${money(totals.mrr)}</strong></div>
        <div><span>Seats in use</span><strong>${totals.seats}</strong></div>
        <div><span>New orgs (30d)</span><strong>${totals.new30}</strong></div>
      </div>
      <table class="data-table">
        <thead><tr><th>Market</th><th>Est. MRR</th><th>Orgs by plan</th><th>Subscription status</th></tr></thead>
        <tbody>
          ${cards.map((c) => {
            if (c.error) return `<tr><td>${REGIONS[c.key].label}</td><td colspan="3" class="muted">${c.error}</td></tr>`;
            const r = c.report;
            const plans = Object.entries(r.orgs_by_plan || {}).map(([k, v]) => `${k}: ${v}`).join(", ") || "—";
            const subs = Object.entries(r.orgs_by_subscription_status || {}).map(([k, v]) => `${k}: ${v}`).join(", ") || "—";
            return `<tr><td>${REGIONS[c.key].label}</td><td>${money(r.estimated_mrr_cents)}</td><td>${plans}</td><td>${subs}</td></tr>`;
          }).join("")}
        </tbody>
      </table>
      <p class="muted" style="margin-top:0.75rem">Estimated from plan prices on each stack. Not a billing-system invoice.</p>`;
  }

  async function loadTenants() {
    tenantsEl.innerHTML = "<p class='muted'>Loading…</p>";
    const q = tenantSearch.value.trim();
    const rows = [];
    for (const key of signedInRegions()) {
      try {
        const orgs = await api(key, `/platform/orgs${q ? `?q=${encodeURIComponent(q)}` : ""}`);
        for (const org of orgs || []) rows.push({ region: key, org });
      } catch (err) {
        rows.push({ region: key, error: err.message });
      }
    }
    if (!rows.length) { tenantsEl.innerHTML = "<p class='muted'>No tenants found.</p>"; return; }
    tenantsEl.innerHTML = `
      <table class="data-table">
        <thead><tr><th>Market</th><th>Name</th><th>Plan</th><th>Status</th><th>Created</th></tr></thead>
        <tbody>
          ${rows.map((r) => {
            if (r.error) return `<tr><td>${REGIONS[r.region].label}</td><td colspan="4" class="muted">${r.error}</td></tr>`;
            const o = r.org;
            const created = o.created_at ? new Date(o.created_at).toLocaleDateString() : "—";
            return `<tr>
              <td>${REGIONS[r.region].label}</td>
              <td>${o.name} <span class="muted">${o.slug || ""}</span></td>
              <td>${o.plan_code || "—"}</td>
              <td>${o.subscription_status || o.status || "—"}</td>
              <td>${created}</td>
            </tr>`;
          }).join("")}
        </tbody>
      </table>`;
  }

  async function loadSettings() {
    settingsEl.innerHTML = "<p class='muted'>Loading…</p>";
    const blocks = [];
    for (const key of signedInRegions()) {
      try {
        const plans = await api(key, "/platform/plans");
        blocks.push({ key, plans: plans || [] });
      } catch (err) {
        blocks.push({ key, error: err.message });
      }
    }
    settingsEl.innerHTML = blocks.map((b) => {
      if (b.error) return `<article class="stat-card"><h3>${REGIONS[b.key].label}</h3><p class="muted">${b.error}</p></article>`;
      const list = b.plans.map((p) => `<li>${p.code || p.name} — ${money(p.price_cents || 0)} / ${p.interval || "month"}</li>`).join("") || "<li class='muted'>No plans</li>";
      return `<article class="stat-card"><h3>${REGIONS[b.key].label} plans</h3><ul class="plan-list">${list}</ul></article>`;
    }).join("");
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    if (!email || !password) { showError("Email and password are required."); return; }
    submitBtn.disabled = true;
    submitBtn.textContent = "Signing in…";
    sessions = {};
    const errors = [];
    for (const key of Object.keys(REGIONS)) {
      try { sessions[key] = await loginRegion(REGIONS[key], email, password); }
      catch (err) { errors.push(`${REGIONS[key].label}: ${err.message}`); }
    }
    saveSessions();
    if (!signedInRegions().length) {
      showError(errors.join(" · ") || "Sign-in failed on both markets.");
      submitBtn.disabled = false;
      submitBtn.textContent = "Sign in";
      return;
    }
    showConsole();
  });

  signOutBtn.addEventListener("click", () => {
    sessions = {};
    sessionStorage.removeItem(STORAGE_KEY);
    showConsole();
    submitBtn.disabled = false;
    submitBtn.textContent = "Sign in";
  });
  refreshTenants.addEventListener("click", loadTenants);
  tenantSearch.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); loadTenants(); } });

  resetForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    resetResult.hidden = true;
    resetError.hidden = true;
    const regionKey = document.getElementById("reset-region").value;
    const email = document.getElementById("reset-email").value.trim();
    if (!sessions[regionKey]) {
      resetError.hidden = false;
      resetError.textContent = `Not signed in to ${REGIONS[regionKey].label}.`;
      return;
    }
    try {
      const users = await api(regionKey, `/platform/users?q=${encodeURIComponent(email)}`);
      const user = (users || []).find((u) => u.email.toLowerCase() === email.toLowerCase());
      if (!user) throw new Error("No user with that email on this market.");
      const link = await api(regionKey, `/platform/users/${user.id}/password-link`, { method: "POST" });
      const url = `${REGIONS[regionKey].origin}/set-password#token=${encodeURIComponent(link.token)}`;
      resetResult.hidden = false;
      resetResult.innerHTML = `One-time link (expires ${new Date(link.expires_at).toLocaleString()}):<br><a href="${url}" target="_blank" rel="noopener">${url}</a>`;
    } catch (err) {
      resetError.hidden = false;
      resetError.textContent = err.message || "Could not issue link";
    }
  });

  if (signedInRegions().length) showConsole();
})();
