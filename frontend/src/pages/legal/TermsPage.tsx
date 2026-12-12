export function TermsPage() {
  return (
    <div className="mx-auto max-w-3xl px-6 py-16">
      <h1 className="text-3xl font-bold text-slate-900">Terms of Service</h1>
      <p className="mt-2 text-sm text-slate-500">Last updated: draft — not yet reviewed by counsel.</p>

      <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
        This is placeholder/template text, not legal advice, and has not been reviewed by a lawyer. Have it reviewed
        by qualified counsel before relying on it for a real launch.
      </div>

      <div className="mt-8 space-y-6 text-sm leading-relaxed text-slate-700">
        <section>
          <h2 className="text-lg font-semibold text-slate-900">1. Not Investment Advice</h2>
          <p className="mt-2">
            StockNova is a portfolio tracking and analytics tool. Nothing in the service — including any figure,
            chart, alert, "AI"-generated note, or optimization result — constitutes investment, financial, tax, or
            legal advice, or a recommendation to buy, sell, or hold any security. You are solely responsible for
            your own investment decisions. Consult a qualified, licensed financial advisor before acting on
            anything you see here.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">2. Your Account</h2>
          <p className="mt-2">
            You're responsible for keeping your login credentials secure and for all activity under your account.
            One account, one workspace at signup — an individual's personal workspace is billed and used by that
            individual unless they invite others.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">3. Data Accuracy</h2>
          <p className="mt-2">
            We compute figures from data you provide (your recorded trades) and third-party market data we ingest.
            We do not fabricate data when a real source is unavailable — a missing figure is shown as unavailable,
            not guessed. We don't guarantee the accuracy, completeness, or timeliness of any third-party market
            data.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">4. Subscriptions & Billing</h2>
          <p className="mt-2">
            Mini plans include a free trial period; billing (where applicable) is per workspace, not per user.
            Enterprise workspaces are provisioned directly by us, not through self-serve signup. You can cancel at
            any time.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">5. Limitation of Liability</h2>
          <p className="mt-2">
            The service is provided "as is." To the maximum extent permitted by law, we are not liable for any
            trading or investment losses, or for indirect, incidental, or consequential damages arising from use of
            the service.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">6. Governing Law</h2>
          <p className="mt-2">[Placeholder — specify your governing jurisdiction here before launch.]</p>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-slate-900">7. Contact</h2>
          <p className="mt-2">Questions about these terms: the address published on nextiquity.com</p>
        </section>
      </div>
    </div>
  );
}
