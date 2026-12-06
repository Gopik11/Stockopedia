(function () {
  const REGIONS = {
    us: { label: "United States", short: "US", origin: "https://us.nextiquity.com", api: "https://us.nextiquity.com/api" },
    in: { label: "India", short: "IN", origin: "https://in.nextiquity.com", api: "https://in.nextiquity.com/api" },
  };
  const STORAGE_KEY = "nq_superadmin_sessions";

  const params = new URLSearchParams(location.search);
  const regionKey = params.get("region") || "us";
  const orgId = params.get("org") || "";
  const region = REGIONS[regionKey];

  const $ = (id) => document.getElementById(id);
  const nameEl = $("tenant-name");
  const metaEl = $("tenant-meta");
  const marketEl = $("tenant-market");
  const errorEl = $("tenant-error");
  const kpis = $("tenant-kpis");
  const overview = $("overview-body");
  const usage = $("usage-body");
  const audit = $("audit-body");
  const subForm = $("sub-form");
  const subMsg = $("sub-msg");
  const accessForm = $("access-form");
  const accessResult = $("access-result");
  const accessError = $("access-error");

  let sessions = loadSessions();
  let current = null;

  function loadSessions() {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || sessionStorage.getItem(STORAGE_KEY) || "{}"); }
    catch { return {}; }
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
  function showError(msg) {
    if (!errorEl) return;
    errorEl.hidden = false;
    errorEl.textContent = msg;
  }
  function val(id) {
    const el = $(id);
    return el && typeof el.value === "string" ? el.value.trim() : "";
  }

  async function api(path, options) {
    options = options || {};
    const session = sessions[regionKey];
    if (!session || !session.access) throw new Error("Not signed in to this market. Open the console and sign in first.");
    const response = await fetch(region.api + path, Object.assign({}, options, {
      headers: Object.assign({
        Accept: "application/json",
        Authorization: "Bearer " + session.access,
      }, options.body ? { "Content-Type": "application/json" } : {}, options.headers || {}),
    }));
    if (!response.ok) {
      let detail = "Request failed (" + response.status + ")";
      try { const body = await response.json(); detail = body.detail || body.message || detail; } catch (e) {}
      throw new Error(typeof detail === "string" ? detail : "Request failed");
    }
    if (response.status === 204) return null;
    return response.json();
  }

  function render(detail) {
    current = detail;
    const ent = detail.entitlements || {};
    const display = (detail.name || "").replace(/ workspace$/i, "") || detail.slug;
    document.title = display + " — Nextiquity";
    if (nameEl) nameEl.textContent = display;
    if (metaEl) metaEl.textContent = region.label + " · " + (detail.slug || "") + " · created " + (detail.created_at ? new Date(detail.created_at).toLocaleDateString() : "-");
    if (marketEl) {
      marketEl.textContent = region.short + " · live";
      marketEl.className = "chip chip-live";
    }
    if (kpis) {
      kpis.innerHTML =
        '<article class="kpi"><span>Plan</span><strong>' + esc(detail.plan_code || "-") + "</strong><small>" + esc(detail.subscription_status || "-") + "</small></article>" +
        '<article class="kpi"><span>Seats</span><strong>' + (ent.seats_used != null ? ent.seats_used : "-") + " / " + (ent.seat_limit != null ? ent.seat_limit : "-") + "</strong><small>members</small></article>" +
        '<article class="kpi"><span>Accounts</span><strong>' + (ent.accounts_used != null ? ent.accounts_used : "-") + " / " + (ent.account_limit != null ? ent.account_limit : "-") + "</strong><small>portfolio accounts</small></article>" +
        '<article class="kpi"><span>Access</span><strong>' + (ent.access ? "Open" : "Blocked") + "</strong><small>" + esc(ent.edition || "-") + "</small></article>";
    }
    if (overview) {
      overview.innerHTML =
        '<article class="stat-card"><h3>Subscription</h3><dl>' +
        "<div><dt>Plan</dt><dd>" + badge(detail.plan_code, "neutral") + "</dd></div>" +
        "<div><dt>Status</dt><dd>" + badge(detail.subscription_status, statusKind(detail.subscription_status)) + "</dd></div>" +
        "<div><dt>Edition</dt><dd>" + esc(ent.edition || "-") + "</dd></div>" +
        "<div><dt>Access</dt><dd>" + (ent.access ? badge("open", "good") : badge("blocked", "bad")) + "</dd></div>" +
        "</dl></article>" +
        '<article class="stat-card"><h3>Identity</h3><dl>' +
        "<div><dt>Slug</dt><dd>" + esc(detail.slug || "-") + "</dd></div>" +
        "<div><dt>Org status</dt><dd>" + badge(detail.status, statusKind(detail.status)) + "</dd></div>" +
        "<div><dt>Entitlements</dt><dd>v" + (detail.entitlements_ver || 0) + "</dd></div>" +
        "<div><dt>Market</dt><dd>" + region.label + "</dd></div>" +
        "</dl></article>";
    }
    if (usage) {
      const seats = ent.seat_limit ? Math.round((ent.seats_used || 0) / ent.seat_limit * 100) : 0;
      const accounts = ent.account_limit ? Math.round((ent.accounts_used || 0) / ent.account_limit * 100) : 0;
      const seatBar = '<div class="meter"><span style="width:' + Math.min(seats, 100) + '%"></span></div>';
      const accountBar = '<div class="meter"><span style="width:' + Math.min(accounts, 100) + '%"></span></div>';
      usage.innerHTML =
        '<article class="stat-card"><h3>Seats</h3><p>' + (ent.seats_used != null ? ent.seats_used : "-") + " of " + (ent.seat_limit != null ? ent.seat_limit : "-") + "</p>" + seatBar + "</article>" +
        '<article class="stat-card"><h3>Portfolio accounts</h3><p>' + (ent.accounts_used != null ? ent.accounts_used : "-") + " of " + (ent.account_limit != null ? ent.account_limit : "-") + "</p>" + accountBar + "</article>";
    }
    if ($("login-hint")) $("login-hint").textContent = "Tenant login: " + region.origin + "/login";
    if ($("sub-plan")) $("sub-plan").value = detail.plan_code || "";
    if ($("sub-status")) $("sub-status").value = detail.subscription_status || "active";
    if ($("sub-seats")) $("sub-seats").value = ent.seat_limit || "";
    if ($("sub-accounts")) $("sub-accounts").value = ent.account_limit || "";
  }


  function showAccess(html) {
    if (accessResult) { accessResult.hidden = false; accessResult.innerHTML = html; }
    if (accessError) accessError.hidden = true;
  }
  function showAccessError(msg) {
    if (accessError) { accessError.hidden = false; accessError.textContent = msg; }
    if (accessResult) accessResult.hidden = true;
  }
  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; }
    catch { return false; }
  }

  async function load() {
    if (!region) { showError("Unknown market."); return; }
    if (!orgId) { showError("Missing tenant. Open it from the console."); return; }
    if (!sessions[regionKey]) { showError("Not signed in to " + region.label + ". Open the console, sign in, then open this page again."); return; }
    try {
      const detail = await api("/platform/orgs/" + orgId);
      render(detail);
      loadAudit();
    } catch (err) {
      showError(err.message);
    }
  }

  async function loadAudit() {
    if (!audit) return;
    audit.innerHTML = "<p class='muted'>Loading…</p>";
    try {
      const rows = await api("/platform/audit?org_id=" + encodeURIComponent(orgId));
      if (!rows || !rows.length) { audit.innerHTML = "<p class='muted'>No audit entries for this tenant.</p>"; return; }
      audit.innerHTML =
        '<table class="data-table"><thead><tr><th>When</th><th>Action</th><th>Target</th></tr></thead><tbody>' +
        rows.slice(0, 100).map((e) => "<tr><td>" +
          (e.created_at ? new Date(e.created_at).toLocaleString() : "-") + "</td><td>" +
          esc(e.action) + "</td><td>" + esc(e.target || "-") + "</td></tr>").join("") +
        "</tbody></table>";
    } catch (err) {
      audit.innerHTML = "<p class='muted'>" + esc(err.message) + "</p>";
    }
  }

  function switchTab(name) {
    document.querySelectorAll(".tab").forEach((btn) => btn.classList.toggle("is-active", btn.dataset.tab === name));
    document.querySelectorAll(".tab-panel").forEach((panel) => { panel.hidden = panel.id !== "panel-" + name; });
  }

  async function findUser(email) {
    const users = await api("/platform/users?q=" + encodeURIComponent(email));
    return (users || []).find((u) => u.email.toLowerCase() === email.toLowerCase()) || null;
  }

  if (subForm) {
    subForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (subMsg) subMsg.textContent = "";
      const seats = val("sub-seats");
      const accounts = val("sub-accounts");
      try {
        const detail = await api("/platform/orgs/" + orgId + "/subscription", {
          method: "PATCH",
          body: JSON.stringify({
            plan_code: val("sub-plan") || null,
            status: val("sub-status") || null,
            seats: seats ? Number(seats) : null,
            account_limit_override: accounts ? Number(accounts) : null,
          }),
        });
        render(detail);
        if (subMsg) subMsg.textContent = "Saved.";
      } catch (err) {
        if (subMsg) subMsg.textContent = err.message;
      }
    });
  }

  if (accessForm) {
    accessForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (accessResult) accessResult.hidden = true;
      if (accessError) accessError.hidden = true;
      const email = val("access-email");
      try {
        const user = await findUser(email);
        if (!user) throw new Error("No user with that email on this market.");
        const link = await api("/platform/users/" + user.id + "/password-link", { method: "POST" });
        const url = region.origin + "/set-password#token=" + encodeURIComponent(link.token);
        showAccess("One-time link (expires " + new Date(link.expires_at).toLocaleString() + "). The tenant sets their own password. Superadmin does not see it.<br><a href=\"" + url + "\" target=\"_blank\" rel=\"noopener\">" + url + "</a><br><button type=\"button\" class=\"btn btn-ghost btn-tiny\" id=\"copy-link\">Copy link</button>");
        const btn = $("copy-link");
        if (btn) btn.addEventListener("click", async () => { btn.textContent = (await copyText(url)) ? "Copied" : "Copy failed"; });
      } catch (err) {
        showAccessError(err.message);
      }
    });
  }

  async function setDisabled(disabled) {
    if (accessError) accessError.hidden = true;
    const email = val("access-email");
    if (!email) { if (accessError) { accessError.hidden = false; accessError.textContent = "Enter an email."; } return; }
    try {
      const user = await findUser(email);
      if (!user) throw new Error("No user with that email on this market.");
      await api("/platform/users/" + user.id + (disabled ? "/disable" : "/enable"), { method: "POST" });
      if (accessResult) {
        accessResult.hidden = false;
        accessResult.textContent = email + (disabled ? " disabled." : " enabled.");
      }
    } catch (err) {
      if (accessError) { accessError.hidden = false; accessError.textContent = err.message; }
    }
  }


  if ($("temp-password")) {
    $("temp-password").addEventListener("click", async () => {
      const email = val("access-email");
      if (!email) { showAccessError("Enter an email."); return; }
      try {
        const user = await findUser(email);
        if (!user) throw new Error("No user with that email on this market.");
        const res = await api("/platform/users/" + user.id + "/temporary-password", { method: "POST" });
        const password = res.temporary_password;
        showAccess("Temporary password for " + esc(res.email) + " (shown once, not stored). Ask the tenant to change it after signing in.<br><code id=\"temp-pw\">" + esc(password) + "</code><br><button type=\"button\" class=\"btn btn-ghost btn-tiny\" id=\"copy-pw\">Copy password</button>");
        const btn = $("copy-pw");
        if (btn) btn.addEventListener("click", async () => { btn.textContent = (await copyText(password)) ? "Copied" : "Copy failed"; });
      } catch (err) {
        showAccessError(err.message);
      }
    });
  }

  if ($("disable-user")) $("disable-user").addEventListener("click", () => setDisabled(true));
  if ($("enable-user")) $("enable-user").addEventListener("click", () => setDisabled(false));
  if ($("reload-tenant")) $("reload-tenant").addEventListener("click", load);
  document.querySelectorAll(".tab").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));

  load();
})();
