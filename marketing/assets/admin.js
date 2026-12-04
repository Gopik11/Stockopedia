/**
 * Platform admin login on the apex marketing site.
 * Authenticates against the selected regional API, then opens that origin
 * with tokens in the URL hash so the regional app can pick them up once
 * (avoids third-party cookie issues). If CORS blocks the call, falls back
 * to a plain regional login redirect.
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

  const form = document.getElementById("admin-form");
  const errorEl = document.getElementById("admin-error");
  const submitBtn = document.getElementById("admin-submit");

  function showError(msg) {
    errorEl.hidden = false;
    errorEl.textContent = msg;
  }

  function clearError() {
    errorEl.hidden = true;
    errorEl.textContent = "";
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const regionKey = document.getElementById("region").value;
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const region = REGIONS[regionKey];
    if (!region || !email || !password) {
      showError("Region, email, and password are required.");
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Signing in…";

    try {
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
        const detail =
          (payload && (payload.detail || payload.message)) ||
          `Sign-in failed (${response.status})`;
        throw new Error(typeof detail === "string" ? detail : "Sign-in failed");
      }

      const access = payload.access_token;
      const refresh = payload.refresh_token;
      if (!access || !refresh) {
        throw new Error("Login response missing tokens");
      }

      // Hand off to the regional origin. The regional app can read
      // #nq_auth=... once and clear the hash (optional enhancement).
      // Always land on dashboard; platform admins use in-app controls.
      const handoff = {
        access_token: access,
        refresh_token: refresh,
        user: payload.user || null,
        org: payload.org || null,
        entitlements: payload.entitlements || null,
      };
      const encoded = btoa(unescape(encodeURIComponent(JSON.stringify(handoff))));
      window.location.href = `${region.origin}/login?nq_handoff=1#${encoded}`;
    } catch (err) {
      // CORS or network: offer regional login instead of a dead end.
      const msg = err && err.message ? err.message : "Sign-in failed";
      if (/Failed to fetch|NetworkError|CORS/i.test(msg)) {
        showError(
          `Browser blocked cross-origin login to ${region.label}. Opening regional login instead…`
        );
        setTimeout(() => {
          window.location.href = `${region.origin}/login`;
        }, 1200);
      } else {
        showError(msg);
        submitBtn.disabled = false;
        submitBtn.textContent = "Sign in to region";
      }
    }
  });
})();
