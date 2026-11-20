import { useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import {
  platformApi,
  type AuditLogEntry,
  type OpsReport,
  type OrgDetail,
  type OrgSummary,
  type PlanRead,
  type StaffRole,
  type UserSummary,
  setPasswordLink,
} from "../api/platform";
import { useAuth } from "../auth/useAuth";
import { HiddenGemsRunCard } from "../components/platform/HiddenGemsRunCard";
import { StockSignalsRunCard } from "../components/platform/StockSignalsRunCard";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { Spinner } from "../components/ui/Spinner";
import { StatTile } from "../components/ui/StatTile";
import { formatDateTime, formatMoney } from "../market/format";
import { copyText } from "../utils/copyText";
import { useMarket } from "../market/MarketProvider";

function useErrorMessage() {
  const [error, setError] = useState<string | null>(null);
  const run = async (fn: () => Promise<void>) => {
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong");
    }
  };
  return { error, run };
}

export function PlatformPage() {
  const { currentUser } = useAuth();
  const market = useMarket();
  const [orgs, setOrgs] = useState<OrgSummary[]>([]);
  const [plans, setPlans] = useState<PlanRead[]>([]);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<OrgDetail | null>(null);
  const [audit, setAudit] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const { error, run } = useErrorMessage();

  const [users, setUsers] = useState<UserSummary[]>([]);
  const [userQuery, setUserQuery] = useState("");
  const [opsReport, setOpsReport] = useState<OpsReport | null>(null);

  const [form, setForm] = useState<{ plan_code: string; status: string; seats: string; account_limit: string }>({
    plan_code: "",
    status: "",
    seats: "",
    account_limit: "",
  });
  const manageCardRef = useRef<HTMLDivElement | null>(null);
  const [createForm, setCreateForm] = useState({
    name: "", plan_code: "enterprise", status: "active", owner_email: "", seats: "", account_limit: "",
  });
  const [createdName, setCreatedName] = useState<string | null>(null);

  async function createOrganization() {
    setCreatedName(null);
    await run(async () => {
      const created = await platformApi.provisionOrg({
        name: createForm.name.trim(),
        plan_code: createForm.plan_code,
        status: createForm.status,
        owner_email: createForm.owner_email.trim() || undefined,
        seats: createForm.seats ? Number(createForm.seats) : undefined,
        account_limit: createForm.account_limit ? Number(createForm.account_limit) : undefined,
      });
      setOrgs((prev) => [created, ...prev]);
      setCreatedName(created.name);
      setCreateForm((f) => ({ ...f, name: "", owner_email: "", seats: "", account_limit: "" }));
    });
  }

  useEffect(() => {
    run(async () => {
      const [orgList, planList, userList, report] = await Promise.all([
        platformApi.listOrgs(),
        platformApi.listPlans(),
        platformApi.listUsers(),
        platformApi.getOpsReport(),
      ]);
      setOrgs(orgList);
      setPlans(planList);
      setUsers(userList);
      setOpsReport(report);
    }).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function search() {
    await run(async () => {
      setOrgs(await platformApi.listOrgs(query.trim() || undefined));
    });
  }

  async function searchUsers() {
    await run(async () => {
      setUsers(await platformApi.listUsers(userQuery.trim() || undefined));
    });
  }

  async function disableUser(userId: string) {
    await run(async () => {
      const updated = await platformApi.disableUser(userId);
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    });
  }

  // --- Staff management (superadmin only). Links are shown once, here.
  const isSuperadmin = currentUser?.platform_role === "superadmin";
  const [staffForm, setStaffForm] = useState<{ email: string; role: StaffRole }>({ email: "", role: "billing_ops" });
  const [issuedLink, setIssuedLink] = useState<{ email: string; purpose: string; url: string; expires: string } | null>(null);
  const [copied, setCopied] = useState<"idle" | "copied" | "failed">("idle");

  function replaceUser(updated: UserSummary) {
    setUsers((prev) => (prev.some((u) => u.id === updated.id) ? prev.map((u) => (u.id === updated.id ? updated : u)) : [updated, ...prev]));
  }

  function showLink(email: string, purpose: string, token: string, expiresAt: string) {
    setCopied("idle");
    setIssuedLink({ email, purpose, url: setPasswordLink(token), expires: formatDateTime(expiresAt) });
  }

  async function addStaff() {
    await run(async () => {
      const result = await platformApi.addStaff(staffForm.email.trim(), staffForm.role);
      replaceUser(result.user);
      setStaffForm((f) => ({ ...f, email: "" }));
      if (result.setup_link) showLink(result.user.email, "setup", result.setup_link.token, result.setup_link.expires_at);
      else setIssuedLink(null);
    });
  }

  async function changeRole(user: UserSummary, role: string) {
    await run(async () => replaceUser(await platformApi.setPlatformRole(user.id, role ? (role as StaffRole) : null)));
  }

  async function issueLink(user: UserSummary) {
    await run(async () => {
      const link = await platformApi.issuePasswordLink(user.id);
      showLink(user.email, link.purpose, link.token, link.expires_at);
    });
  }

  async function enableUser(userId: string) {
    await run(async () => replaceUser(await platformApi.enableUser(userId)));
  }

  async function selectOrg(orgId: string) {
    await run(async () => {
      const detail = await platformApi.getOrg(orgId);
      setSelected(detail);
      setForm({ plan_code: detail.plan_code ?? "", status: detail.subscription_status ?? "", seats: "", account_limit: "" });
      setAudit(await platformApi.listAudit(orgId));
    });
  }

  // The Manage panel renders below the (potentially long) Organizations and
  // Users tables — without this, clicking "Manage" looks like it did nothing
  // once there are more than a handful of orgs/users to scroll past.
  useEffect(() => {
    if (selected) {
      manageCardRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [selected]);

  async function saveSubscription() {
    if (!selected) return;
    await run(async () => {
      const payload: Record<string, unknown> = {};
      if (form.plan_code) payload.plan_code = form.plan_code;
      if (form.status) payload.status = form.status;
      if (form.seats) payload.seats = Number(form.seats);
      if (form.account_limit) payload.account_limit_override = Number(form.account_limit);
      const updated = await platformApi.patchSubscription(selected.id, payload);
      setSelected(updated);
      setOrgs((prev) => prev.map((o) => (o.id === updated.id ? updated : o)));
      setAudit(await platformApi.listAudit(updated.id));
    });
  }

  if (loading) return <Spinner />;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Platform Admin</h1>
      {error && <ErrorBanner message={error} />}

      {opsReport && (
        <Card title="Ops Overview">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            <StatTile label="Workspaces" value={String(opsReport.total_orgs)} />
            <StatTile label="Users" value={String(opsReport.total_users)} />
            <StatTile label="New (7d)" value={String(opsReport.new_orgs_last_7_days)} />
            <StatTile label="New (30d)" value={String(opsReport.new_orgs_last_30_days)} />
            <StatTile label="Seats Used" value={String(opsReport.total_seats_used)} />
            <StatTile label="Est. MRR" value={formatMoney(opsReport.estimated_mrr_cents / 100, { minimumFractionDigits: 0, maximumFractionDigits: 2 })} />
          </div>
          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">By Plan</p>
              <div className="flex flex-wrap gap-2 text-xs text-slate-600">
                {Object.entries(opsReport.orgs_by_plan).map(([plan, count]) => (
                  <span key={plan} className="rounded-full bg-slate-100 px-2.5 py-1">
                    {plan}: {count}
                  </span>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">By Subscription Status</p>
              <div className="flex flex-wrap gap-2 text-xs text-slate-600">
                {Object.entries(opsReport.orgs_by_subscription_status).map(([status, count]) => (
                  <span key={status} className="rounded-full bg-slate-100 px-2.5 py-1">
                    {status}: {count}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* Research run triggers only where the market offers research (not India). */}
      {currentUser?.platform_role === "superadmin" && market.features.research && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <StockSignalsRunCard />
          <HiddenGemsRunCard />
        </div>
      )}

      <Card title="Create organisation">
        <form
          className="grid grid-cols-1 gap-3 sm:grid-cols-3"
          onSubmit={(e) => {
            e.preventDefault();
            createOrganization();
          }}
        >
          <input
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            placeholder="Organisation name"
            value={createForm.name}
            onChange={(e) => setCreateForm((f) => ({ ...f, name: e.target.value }))}
            required
          />
          <select
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            aria-label="Plan"
            value={createForm.plan_code}
            onChange={(e) => setCreateForm((f) => ({ ...f, plan_code: e.target.value }))}
          >
            {plans.map((plan) => (
              <option key={plan.code} value={plan.code}>
                {plan.name}
              </option>
            ))}
          </select>
          <select
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            aria-label="Status"
            value={createForm.status}
            onChange={(e) => setCreateForm((f) => ({ ...f, status: e.target.value }))}
          >
            <option value="active">Active</option>
            <option value="trialing">Trialing</option>
          </select>
          <input
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            type="email"
            placeholder="Owner email (must have registered)"
            value={createForm.owner_email}
            onChange={(e) => setCreateForm((f) => ({ ...f, owner_email: e.target.value }))}
          />
          <input
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            type="number"
            min={1}
            placeholder="Seats (plan default if blank)"
            value={createForm.seats}
            onChange={(e) => setCreateForm((f) => ({ ...f, seats: e.target.value }))}
          />
          <input
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            type="number"
            min={1}
            placeholder="Account limit (plan default if blank)"
            value={createForm.account_limit}
            onChange={(e) => setCreateForm((f) => ({ ...f, account_limit: e.target.value }))}
          />
          <div className="col-span-full flex items-center gap-3">
            <Button type="submit">Create organisation</Button>
            {createdName && <span className="text-sm text-green-700">Created “{createdName}”.</span>}
          </div>
        </form>
        <p className="mt-2 text-xs text-slate-500">
          The owner signs in to find the new workspace. To upgrade someone's existing workspace instead, pick it under
          Organizations below and change its plan.
        </p>
      </Card>

      <Card title="Organizations">
        <div className="mb-3 flex gap-2">
          <input
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            placeholder="Search by name or slug"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && search()}
          />
          <Button variant="secondary" onClick={search}>
            Search
          </Button>
        </div>
        <div className="max-h-80 overflow-y-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-400">
              <tr>
                <th className="py-1">Name</th>
                <th className="py-1">Plan</th>
                <th className="py-1">Status</th>
                <th className="py-1" />
              </tr>
            </thead>
            <tbody>
              {orgs.map((org) => (
                <tr key={org.id} className="border-t border-slate-100">
                  <td className="py-2">
                    {org.name}
                    <div className="text-xs text-slate-400">{org.slug}</div>
                  </td>
                  <td className="py-2">{org.plan_code ?? "—"}</td>
                  <td className="py-2">{org.subscription_status ?? "—"}</td>
                  <td className="py-2 text-right">
                    <Button variant="secondary" onClick={() => selectOrg(org.id)}>
                      Manage
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {isSuperadmin && (
        <Card title="Staff">
          <form
            className="flex flex-wrap items-center gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              addStaff();
            }}
          >
            <input
              type="email"
              className="min-w-64 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="Staff email"
              value={staffForm.email}
              onChange={(e) => setStaffForm((f) => ({ ...f, email: e.target.value }))}
              required
            />
            <select
              aria-label="Staff role"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={staffForm.role}
              onChange={(e) => setStaffForm((f) => ({ ...f, role: e.target.value as StaffRole }))}
            >
              <option value="billing_ops">Billing ops</option>
              <option value="superadmin">Superadmin</option>
            </select>
            <Button type="submit">Add staff member</Button>
          </form>
          <p className="mt-2 text-xs text-slate-500">
            Staff can only be created here, never by signing up. A new email gets an account with no password and a
            one-time setup link; an existing user keeps their password and gains the role. Change or revoke roles,
            and issue password links, in the Users list below.
          </p>
          {issuedLink && (
            <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm" role="status">
              <p className="font-medium text-amber-900">
                One-time {issuedLink.purpose} link for {issuedLink.email} (expires {issuedLink.expires}). It is shown
                only now — copy it and send it to them privately.
              </p>
              <div className="mt-2 flex items-center gap-2">
                <input
                  readOnly
                  aria-label="One-time link"
                  className="flex-1 rounded border border-amber-300 bg-white px-2 py-1 font-mono text-xs"
                  value={issuedLink.url}
                  onFocus={(e) => e.target.select()}
                  onClick={(e) => e.currentTarget.select()}
                />
                <Button
                  variant="secondary"
                  onClick={async () => setCopied((await copyText(issuedLink.url)) ? "copied" : "failed")}
                >
                  {copied === "copied" ? "Copied" : "Copy"}
                </Button>
              </div>
              {copied === "failed" && (
                <p className="mt-1 text-xs text-red-700">
                  This browser blocked copying — click the link box and press Ctrl+C (⌘C on a Mac).
                </p>
              )}
            </div>
          )}
        </Card>
      )}

      <Card title="Users">
        <div className="mb-3 flex gap-2">
          <input
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            placeholder="Search by email"
            value={userQuery}
            onChange={(e) => setUserQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && searchUsers()}
          />
          <Button variant="secondary" onClick={searchUsers}>
            Search
          </Button>
        </div>
        <div className="max-h-80 overflow-y-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-400">
              <tr>
                <th className="py-1">Email</th>
                <th className="py-1">Platform Role</th>
                <th className="py-1">Status</th>
                <th className="py-1" />
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id} className="border-t border-slate-100">
                  <td className="py-2">{user.email}</td>
                  <td className="py-2">
                    {isSuperadmin && user.id !== currentUser?.id ? (
                      <select
                        aria-label={`Platform role for ${user.email}`}
                        className="rounded border border-slate-300 px-2 py-1 text-xs"
                        value={user.platform_role ?? ""}
                        onChange={(e) => changeRole(user, e.target.value)}
                      >
                        <option value="">— (no console access)</option>
                        <option value="billing_ops">Billing ops</option>
                        <option value="superadmin">Superadmin</option>
                      </select>
                    ) : (
                      user.platform_role ?? "—"
                    )}
                  </td>
                  <td className="py-2">
                    {user.disabled_at ? (
                      <span className="text-red-600">Disabled</span>
                    ) : (
                      <span className="text-green-600">Active</span>
                    )}
                  </td>
                  <td className="space-x-2 py-2 text-right">
                    {isSuperadmin && !user.disabled_at && (
                      <Button variant="secondary" onClick={() => issueLink(user)}>
                        Password link
                      </Button>
                    )}
                    {user.disabled_at ? (
                      isSuperadmin && (
                        <Button variant="secondary" onClick={() => enableUser(user.id)}>
                          Enable
                        </Button>
                      )
                    ) : (
                      <Button variant="danger" disabled={user.id === currentUser?.id} onClick={() => disableUser(user.id)}>
                        Disable
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {selected && (
        <div ref={manageCardRef}>
        <Card title={`Manage: ${selected.name}`}>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <label className="text-sm text-slate-600">
              Plan
              <select
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                value={form.plan_code}
                onChange={(e) => setForm((f) => ({ ...f, plan_code: e.target.value }))}
              >
                <option value="">(unchanged)</option>
                {plans.map((plan) => (
                  <option key={plan.code} value={plan.code}>
                    {plan.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm text-slate-600">
              Status
              <select
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                value={form.status}
                onChange={(e) => setForm((f) => ({ ...f, status: e.target.value }))}
              >
                <option value="">(unchanged)</option>
                {["trialing", "active", "past_due", "canceled", "paused"].map((status) => (
                  <option key={status} value={status}>
                    {status}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm text-slate-600">
              Seats
              <input
                type="number"
                min={1}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder="(unchanged)"
                value={form.seats}
                onChange={(e) => setForm((f) => ({ ...f, seats: e.target.value }))}
              />
            </label>
            <label className="text-sm text-slate-600">
              Account limit
              <input
                type="number"
                min={1}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder={`(unchanged — currently ${selected.entitlements.account_limit ?? "unlimited"})`}
                value={form.account_limit}
                onChange={(e) => setForm((f) => ({ ...f, account_limit: e.target.value }))}
              />
            </label>
          </div>
          <p className="mt-2 text-xs text-slate-400">
            {selected.entitlements.accounts_used} of {selected.entitlements.account_limit ?? "unlimited"} accounts used.
          </p>
          <div className="mt-4 flex items-center justify-between">
            <p className="text-xs text-slate-400">Entitlements version {selected.entitlements_ver}</p>
            <Button onClick={saveSubscription}>Save subscription</Button>
          </div>

          <div className="mt-6">
            <h3 className="mb-2 text-sm font-semibold text-slate-900">Audit log</h3>
            <div className="max-h-56 space-y-2 overflow-y-auto">
              {audit.length === 0 && <p className="text-sm text-slate-400">No entries yet.</p>}
              {audit.map((entry) => (
                <div key={entry.id} className="rounded-lg border border-slate-100 px-3 py-2 text-xs text-slate-600">
                  <span className="font-semibold text-slate-900">{entry.action}</span> · {entry.target ?? "—"} ·{" "}
                  {formatDateTime(entry.created_at)}
                </div>
              ))}
            </div>
          </div>
        </Card>
        </div>
      )}
    </div>
  );
}
