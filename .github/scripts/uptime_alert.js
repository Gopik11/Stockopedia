// Alert issue management for .github/workflows/uptime.yml (run via
// actions/github-script). One open issue per vantage point, labelled
// `uptime-alert:<vantage>`: opened on the first failure (@mentioning the repo
// owner so it is emailed), commented on while failing, closed on recovery.
// Env: HEALTHY ("true"/"false"), DETAILS, VANTAGE ("vps" or "external").
module.exports = async ({ github, context, core }) => {
  const vantage = process.env.VANTAGE;
  const label = `uptime-alert:${vantage}`;
  const where = vantage === "vps" ? "checked on the VPS itself" : "checked from outside the VPS";
  const runUrl = `${context.serverUrl}/${context.repo.owner}/${context.repo.repo}/actions/runs/${context.runId}`;
  const now = new Date().toISOString().replace("T", " ").slice(0, 16) + " UTC";

  const { data: open } = await github.rest.issues.listForRepo({
    ...context.repo,
    state: "open",
    labels: label,
    per_page: 1,
  });
  const existing = open[0];

  if (process.env.HEALTHY === "true") {
    if (existing) {
      await github.rest.issues.createComment({
        ...context.repo,
        issue_number: existing.number,
        body: `Recovered at ${now} (${where}). [Run](${runUrl})`,
      });
      await github.rest.issues.update({ ...context.repo, issue_number: existing.number, state: "closed" });
      core.info(`Recovered: closed #${existing.number}`);
    } else {
      core.info("Healthy; no open alert.");
    }
    return;
  }

  const details = process.env.DETAILS || "(no details)";
  if (existing) {
    await github.rest.issues.createComment({
      ...context.repo,
      issue_number: existing.number,
      body: `Still failing at ${now}:\n${details}\n\n[Run](${runUrl})`,
    });
    core.info(`Still down: commented on #${existing.number}`);
    return;
  }

  const { data: issue } = await github.rest.issues.create({
    ...context.repo,
    title: `StockNova production is down (${where})`,
    labels: [label],
    body: [
      `@${context.repo.owner} the uptime check failed at ${now} (${where}):`,
      "",
      details,
      "",
      "First look: run **Deploy to VPS** with `logs_only=true` and `log_since=2h` to see the backend's state",
      "without restarting anything. This issue closes itself when the check passes again.",
      "",
      `[Run](${runUrl})`,
    ].join("\n"),
  });
  core.info(`Down: opened #${issue.number}`);
};
