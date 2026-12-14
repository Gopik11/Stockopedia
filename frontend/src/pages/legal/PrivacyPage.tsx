export function PrivacyPage() {
  return (
    <div className="mx-auto max-w-3xl px-6 py-16">
      <h1 className="text-3xl font-bold text-slate-900">Privacy Policy</h1>
      <p className="mt-2 text-sm text-slate-500">Last updated: draft — not yet reviewed by counsel.</p>

      <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
        This is placeholder/template text, not legal advice, and has not been reviewed by a lawyer. Have it reviewed
        by qualified counsel — and checked against applicable law (e.g. GDPR/CCPA) for your actual user base —
        before relying on it for a real launch.
      </div>

      <div className="mt-8 space-y-6 text-sm leading-relaxed text-slate-700">
        <section>
          <h2 className="text-lg font-semibold text-slate-900">1. What We Collect</h2>
          <p className="mt-2">
            Your email address, hashed password (never stored in plain text), the trades and holdings you record,
            and broker credentials you connect (stored encrypted at rest, never in plain text). We do not sell your
            data.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">2. How We Use It</h2>
          <p className="mt-2">
            To run the product: compute your portfolio's performance/risk/allocation, send the alerts and reports
            you've configured, and operate your workspace's subscription and billing.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">3. Third Parties</h2>
          <p className="mt-2">
            We use third-party services for market data ingestion and, where a workspace enables it, AI-generated
            summaries — only the minimum data needed for that feature is sent, and never your password or broker
            credentials.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">4. Data Retention & Deletion</h2>
          <p className="mt-2">
            Your data is retained while your account is active. [Placeholder — specify your actual retention and
            account-deletion process before launch.]
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">5. Your Rights</h2>
          <p className="mt-2">
            [Placeholder — specify access/export/deletion rights applicable to your users' jurisdictions, e.g.
            GDPR/CCPA, before launch.]
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">6. Contact</h2>
          <p className="mt-2">Questions about this policy: the address published on nextiquity.com</p>
        </section>
      </div>
    </div>
  );
}
