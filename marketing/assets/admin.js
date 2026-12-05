/**
 * Region-agnostic superadmin console on the apex marketing site.
 * Signs in to both regional APIs with the same credentials, then aggregates
 * ops reports, tenant lists, and password-reset actions.
 */
(function () {
  const REGIONS = {
    us: {
      label: "United States",
      origin: "https://us.nextiquity.com",
      api: "https://us.nextiquity.com/api",
    },
    in: {
      label: "India",
      origin: "https://in.nextiquity.com",
      api: "https://in.nextiquity.com/api",
    },
  };

  const STORAGE_KEY = "nq_superadmin_sessions";

  const loginPanel = document.getElementById("login-panel");
  const consoleEl = document.getElementById("console");
  const form = document.getElementById("admin-form");
  const errorEl = document.getElementById("admin-error");
  const submitBtn = document.getElementById("admin-submit");
  const signedInAs = document.getElementById("signed-in-as");
  const signOutBtn = document.getElementById("sign-out");
  const overviewEl = document.getElementById("overview");
  const tenantsEl = document.getElementById("tenants");
  const tenantSearch = document.getElementById("tenant-search");
  const refreshTenants = document.getElementById("refresh-tenants");
  const resetForm = document.getElementById("reset-form");
  const resetResult = document.getElementById("reset-result");
  const resetError = document.getElementById("reset-error");

  let sessions = loadSessions();

  function loadSessions() {
    try {
      return JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "{}");
    } catch {
      return {};
    }
  }

  function saveSessions() {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
  }

  function showError(msg) {
    errorEl.hidden = false;
    errorEl.textContent = msg;
  }

  function clearError() {
    errorEl.hidden = true;
    errorEl.textContent = "";
  }

  async function loginRegion(region, email, password) {
    const response = await fetch(`${region.api}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ email, password }),
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    if (!response.ok) {
      const detail = (payload && (payload.detail || payload.message)) || `Sign-in failed (${response.status})`;
      throw new Error(typeof detail === "string" ? detail : "Sign-in failed");
    }
    if (!payload.access_token) throw new Error("Login response missing token");
    return {
      access: payload.access_token,
      refresh: payload.refresh_token,
      email,
    };
  }

  async function api(regionKey, path, options = {}) {
    const session = sessions[regionKey];
    if (!session) throw new Error("Not signed in");
    const region = REGIONS[regionKey];
    const response = await fetch(`${region.api}${path}`, {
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
      try {
        const body = await response.json();
        detail = body.detail || body.message || detail;
      } catch {}
      throw new Error(typeof detail === "string" ? detail : "Request failed");
    }
    if (response.status === 204) return null;
    return response.json();
  }

  function signedInRegions() {
    return Object.keys(sessions).filter((k) => sessions[k] && sessions[k].access);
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
    const email = sessions[regions[0]].email;
    signedInAs.textContent = `${email} · ${regions.map((r) => REGIONS[r].label).join(" + ")}`;
    loadOverview();
    loadTenants();
  }

  async function loadOverview() {
    overviewEl.innerHTML = "<p class='muted'>Loading…</p>";
    const cards = [];
    for (const key of signedInRegions()) {
      try {
        const report = await api(key, "/platform/reports/overview");
        cards.push({ key, report });
      } catch (err) {
        cards.push({ key, error: err.message });
      }
    }
    overviewEl.innerHTML = cards
      .map((c) => {
        if (c.error) {
          return `<article class="stat-card"><h3>${REGIONS[c.key].label}</h3><p class="muted">${c.error}</p></article>`;
        }
        const r = c.report;
        return `
          <article class="stat-card">
            <h3>${REGIONS[c.key].label}</h3>
            <dl>
              <div><dt>Orgs</dt><dd>${r.total_orgs}</dd></div>
              <div><dt>Users</dt><dd>${r.total_users}</dd></div>
              <div><dt>New (7d)</dt><dd>${r.new_orgs_last_7_days}</dd></div>
              <div><dt>Est. MRR</dt><dd>$${(r.estimated_mrr_cents / 100).toFixed(0)}</dd></div>
            </dl>
          </article>`;
      })
      .join("");
  }

  async function loadTenants() {
    tenantsEl.innerHTML = "<p class='muted'>Loading…</p>";
    const q = tenantSearch.value.trim();
    const rows = [];
    for (const key of signedInRegions()) {
      try {
        const orgs = await api(key, `/platform/orgs${q ? `?q=${encodeURIComponent(q)}` : ""}`);
        for (const org of orgs || []) {
          rows.push({ region: key, org });
        }
      } catch (err) {
        rows.push({ region: key, error: err.message });
      }
    }
    if (!rows.length) {
      tenantsEl.innerHTML = "<p class='muted'>No tenants found.</p>";
      return;
    }
    tenantsEl.innerHTML = `
      <table class="data-table">
        <thead><tr><th>Region</th><th>Name</th><th>Plan</th><th>Status</th><th>Created</th></tr></thead>
        <tbody>
          ${rows
            .map((r) => {
              if (r.error) {
                return `<tr><td>${REGIONS[r.region].label}</td><td colspan="4" class="muted">${r.error}</td></tr>`;
              }
              const o = r.org;
              const created = o.created_at ? new Date(o.created_at).toLocaleDateString() : "—";
              return `<tr>
                <td>${REGIONS[r.region].label}</td>
                <td>${o.name} <span class="muted">${o.slug || ""}</span></td>
                <td>${o.plan_code || "—"}</td>
                <td>${o.subscription_status || o.status || "—"}</td>
                <td>${created}</td>
              </tr>`;
            })
            .join("")}
        </tbody>
      </table>`;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    if (!email || !password) {
      showError("Email and password are required.");
      return;
    }
    submitBtn.disabled = true;
    submitBtn.textContent = "Signing in…";
    sessions = {};
    const errors = [];
    for (const key of Object.keys(REGIONS)) {
      try {
        sessions[key] = await loginRegion(REGIONS[key], email, password);
      } catch (err) {
        errors.push(`${REGIONS[key].label}: ${err.message}`);
      }
    }
    saveSessions();
    if (!signedInRegions().length) {
      showError(errors.join(" · ") || "Sign-in failed on both regions.");
      submitBtn.disabled = false;
      submitBtn.textContent = "Sign in";
      return;
    }
    if (errors.length) {
      // Partial success is still useful; note it in the console later if needed.
      console.warn("Partial login:", errors);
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
  tenantSearch.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      loadTenants();
    }
  });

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
      if (!user) throw new Error("No user with that email on this region.");
      const link = await api(regionKey, `/platform/users/${user.id}/password-link`, { method: "POST" });
      const origin = REGIONS[regionKey].origin;
      const url = `${origin}/set-password#token=${encodeURIComponent(link.token)}`;
      resetResult.hidden = false;
      resetResult.innerHTML = `One-time link (expires ${new Date(link.expires_at).toLocaleString()}):<br><a href="${url}" target="_blank" rel="noopener">${url}</a>`;
    } catch (err) {
      resetError.hidden = false;
      resetError.textContent = err.message || "Could not issue link";
    }
  });

  // Restore session if present
  if (signedInRegions().length) {
    showConsole();
  }
})();
