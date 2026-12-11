// Creates or updates the two review test scenarios from blueprints.
import { Make } from '@makehq/sdk';
import { readFileSync, writeFileSync } from 'node:fs';
import { loadEnv } from './env.mjs';
const STATE = new URL('../make-app.json', import.meta.url);
const app = JSON.parse(readFileSync(STATE, 'utf8'));
const { token, zone } = loadEnv();
const make = new Make(token, zone, { retry: { maxRetries: 0, onRateLimit: false, onServerError: false } });

const TEAM = app.team, CONN = app.sandboxConnection, APP = `app#${app.app.name}`;
const state = app.scenarios ?? (app.scenarios = {});
const node = (id, mod, mapper, x, extra = {}) => ({ id, module: mod.includes(':') ? mod : `${APP}:${mod}`, version: 1,
  parameters: mod.startsWith('builtin') || mod.startsWith('util') ? {} : { __IMTCONN__: CONN }, mapper, metadata: { designer: { x, y: 0 } }, ...extra });
const meta = { version: 1, scenario: { roundtrips: 1, maxErrors: 3, autoCommit: true, autoCommitTriggerLast: true, sequential: false, confidential: false, dataloss: false, dlq: false, freshVariables: false }, designer: { orphans: [] } };
const blueprints = {
  'HostSherlock: all modules': [
    node(1, 'getCredits', {}, 0),
    node(2, 'verifyEmail', { email: 'valid@example.com', mode: 'standard' }, 300),
    node(3, 'makeApiCall', { url: '/v1/credits', method: 'GET', headers: [{ key: 'Content-Type', value: 'application/json' }] }, 600),
    node(4, 'verifyBatch', { emails: ['valid@example.com', 'pending@example.com', 'disposable@example.com', 'nope@'], mode: 'standard' }, 900),
    node(5, 'builtin:BasicFeeder', { array: '{{4.results}}' }, 1200),
    node(6, 'util:FunctionSleep', { duration: '5' }, 1500, { filter: { name: 'Pending only', conditions: [[{ a: '{{5.reason}}', o: 'text:equal', b: 'verification_pending' }]] } }),
    node(7, 'verifyEmail', { email: '{{5.email}}', mode: 'standard' }, 1800),
  ],
  'HostSherlock: API error': [
    node(1, 'verifyEmail', { email: 'servererror@example.com', mode: 'standard' }, 0),
  ],
};
for (const [name, flow] of Object.entries(blueprints)) {
  const blueprint = JSON.stringify({ name, flow, metadata: meta });
  try {
    if (!state[name]) {
      const s = await make.scenarios.create({ teamId: TEAM, scheduling: JSON.stringify({ type: 'on-demand' }), blueprint }, { confirmed: true });
      state[name] = s.id; writeFileSync(STATE, JSON.stringify(app, null, 2) + '\n');
      console.log('created', name, s.id);
    } else {
      await make.scenarios.update(state[name], { blueprint }, { confirmed: true });
      console.log('updated', name, state[name]);
    }
    const bp = await make.blueprints.get(state[name]);
    console.log('  modules', bp.flow.map((n) => n.module).join(' > '));
  } catch (e) { console.log('ERR', name, e.statusCode, String(e.message).slice(0, 500)); }
}
