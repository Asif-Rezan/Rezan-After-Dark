// Scheduled runs share one Dhaka calendar-day slot. Manual/recovery runs remain explicit.
function slotStart(createdAt) {
  const date = new Date(createdAt);
  if (!Number.isFinite(date.getTime())) throw new Error('Invalid run creation timestamp');
  const local = new Date(date.getTime() + 6 * 3600000);
  return new Date(Date.UTC(local.getUTCFullYear(), local.getUTCMonth(), local.getUTCDate()) - 6 * 3600000);
}
function priorRun(current, runs) {
  const start = slotStart(current.created_at).getTime();
  return runs.find(run => run.id !== current.id &&
    Date.parse(run.created_at) >= start &&
    (Date.parse(run.created_at) < Date.parse(current.created_at) ||
     (run.created_at === current.created_at && run.id < current.id)));
}
async function main({github, context, core}) {
  if (context.eventName !== 'schedule') {
    core.setOutput('run', 'true');
    core.info('Explicit manual, recovery or push run: no schedule suppression.');
    return;
  }
  // Never guess on API errors: github-script retries transient errors, then fails closed.
  const {data: current} = await github.rest.actions.getWorkflowRun({
    ...context.repo, run_id: context.runId
  });
  const since = slotStart(current.created_at).toISOString();
  const runs = await github.paginate(github.rest.actions.listWorkflowRuns, {
    ...context.repo, workflow_id: current.workflow_id,
    created: `>=${since}`, per_page: 100
  });
  // Inspect terminal runs: a green guard-only skip is not a generated video.
  // Failed/cancelled work may retry, but never duplicate a completed publish.
  let prior;
  const remaining = [...runs];
  while (true) {
    const candidate = priorRun(current, remaining);
    if (!candidate) break;
    if (candidate.status !== 'completed') { prior = candidate; break; }
    const jobs = await github.paginate(github.rest.actions.listJobsForWorkflowRun, {
      ...context.repo, run_id: candidate.id, filter: 'latest', per_page: 100
    });
    const published = jobs.some(job => job.conclusion === 'success' &&
      /publish/i.test(job.name) && !/readiness|before|account|paused|cache/i.test(job.name));
    const produced = candidate.conclusion === 'success' && jobs.some(job =>
      job.conclusion === 'success' && !/claim daily|guard|validate|check|readiness|cache/i.test(job.name));
    if (published || produced) { prior = candidate; break; }
    remaining.splice(remaining.indexOf(candidate), 1);
    core.info(`Run ${candidate.id} did not complete generation/publication; backup remains eligible.`);
  }
  core.setOutput('run', prior ? 'false' : 'true');
  const message = prior
    ? `Daily generation already claimed by run ${prior.id} (${prior.status}/${prior.conclusion || 'pending'}). No duplicate generation.`
    : `No prior generation run since ${since}; this trigger owns the daily slot.`;
  core.info(message);
  await core.summary.addHeading('Daily schedule guard').addRaw(message).write();
}
module.exports = {main, slotStart, priorRun};
