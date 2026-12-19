import { Make } from '@makehq/sdk';
import { readFileSync } from 'node:fs';
import { loadEnv } from './env.mjs';
const STATE = new URL('../make-app.json', import.meta.url);
const app = JSON.parse(readFileSync(STATE, 'utf8'));
const { token, zone } = loadEnv();
const make = new Make(token, zone, { retry: { maxRetries: 0, onRateLimit: false, onServerError: false } });

// Runs every test scenario once (Make keeps execution logs for a limited time,
// so run this right before submitting the review) and prints each result.
for (const [name, id] of Object.entries(app.scenarios)) {
  try {
    // A run is refused with "already running" while a scenario stays active
    // after an earlier run, so cycle it: activate, run, deactivate.
    await make.scenarios.deactivate(id).catch(() => {});
    await make.scenarios.activate(id);
    let r;
    // Make answers 422 "already running" for a short while after an update.
    for (let attempt = 0; ; attempt++) {
      try { r = await make.scenarios.run(id, {}, { responsive: true }); break; }
      catch (e) {
        if (e.statusCode !== 422 || !/already running/i.test(e.message) || attempt >= 12) throw e;
        await new Promise((resolve) => setTimeout(resolve, 10000));
      }
    }
    let d = await make.executions.getDetail(id, r.executionId);
    for (let i = 0; d.status === 'RUNNING' && i < 24; i++) {
      await new Promise((resolve) => setTimeout(resolve, 5000));
      d = await make.executions.getDetail(id, r.executionId);
    }
    console.log(`${name}: ${d.status}${d.error ? ` (${d.error.name}: ${d.error.message})` : ''}`);
    // The log URL is what the review reply links to.
    console.log(`  https://${zone}/${app.team}/scenarios/${id}/logs/${r.executionId}`);
    await make.scenarios.deactivate(id);
  } catch (e) { console.log(`${name}: ERR ${e.statusCode} ${String(e.message).slice(0, 300)}`); }
}
