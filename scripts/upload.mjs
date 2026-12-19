import { Make } from '@makehq/sdk';
import { readFileSync, writeFileSync, existsSync, readdirSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { loadEnv } from './env.mjs';

const SRC = new URL('..', import.meta.url).pathname.replace(/\/$/, '');
const STATE = new URL('../make-app.json', import.meta.url).pathname;
const state = existsSync(STATE) ? JSON.parse(readFileSync(STATE, 'utf8')) : {};
const save = () => writeFileSync(STATE, JSON.stringify(state, null, 2));
const read = (p) => readFileSync(`${SRC}/${p}`, 'utf8');
const json = (p) => JSON.parse(read(p));

const { token, zone } = loadEnv();
const make = new Make(token, zone, { retry: { maxRetries: 0, onRateLimit: false, onServerError: false } });
const log = (...a) => console.log(...a);
const problems = [];

function same(remote, source) {
  const r = typeof remote === 'string' ? JSON.parse(remote) : remote;
  return isDeepStrictEqual(r, JSON.parse(source));
}

async function step(label, fn) {
  try { const r = await fn(); log('OK  ', label); return r; }
  catch (e) {
    const msg = `${label}: ${e?.constructor?.name} ${e?.statusCode ?? ''} ${String(e?.message).slice(0, 400)}`;
    log('FAIL', msg); problems.push(msg); throw e;
  }
}

// 1. App
if (!state.app) {
  const created = await step('create app', () => make.sdk.apps.create({
    name: 'hostsherlock-email-verify',
    label: 'HostSherlock Email Verify',
    description: 'Checks whether an email address can receive mail before you send to it.',
    theme: '#0077C2', language: 'en', audience: 'global', private: true,
  }));
  state.app = { name: created.name, version: created.version };
  save();
  log('     app', JSON.stringify(created));
}
const { name: APP, version: V } = state.app;
const full = await step('get app', () => make.sdk.apps.get(APP, V, { cols: ['*'] }));
log('     public', full.public, 'approved', full.approved, 'language', full.language, 'theme', full.theme);
// Published (invite link) but not yet approved is the review state: edits are
// what the reviewer asks for. Once Make approves the app, changes go through a
// new version, so stop before writing into an approved one.
if (full.approved !== false) throw new Error('app is approved, stopping before writes');

// 2. Base
const base = read('base.json');
await step('base set', () => make.sdk.apps.setSection(APP, V, 'base', base));
if (!same(await make.sdk.apps.getSection(APP, V, 'base'), base)) problems.push('base readback differs');

// 3. Connection
if (!state.connection) {
  const existing = await make.sdk.connections.list(APP);
  if (existing.length) { state.connection = existing[0].name; }
  else {
    const c = await step('create connection', () => make.sdk.connections.create(APP, { type: 'apikey', label: 'HostSherlock' }));
    state.connection = c.name; log('     connection', JSON.stringify(c));
  }
  save();
}
const CONN = state.connection;
for (const sec of ['api', 'parameters']) {
  const src = read(`connections/hostsherlock/${sec}.json`);
  await step(`connection ${sec} set`, () => make.sdk.connections.setSection(CONN, sec, src));
  if (!same(await make.sdk.connections.getSection(CONN, sec), src)) problems.push(`connection ${sec} readback differs`);
}

// 4. Custom IML functions (functions/<name>.js), before the modules that call them
const fnDir = `${SRC}/functions`;
const localFns = existsSync(fnDir) ? readdirSync(fnDir).filter((f) => f.endsWith('.js')).map((f) => f.slice(0, -3)) : [];
const remoteFns = new Set((await make.sdk.functions.list(APP, V)).map((f) => f.name));
for (const fn of localFns) {
  if (!remoteFns.has(fn)) await step(`create function ${fn}`, () => make.sdk.functions.create(APP, V, { name: fn }));
  const code = read(`functions/${fn}.js`);
  await step(`function ${fn} code set`, () => make.sdk.functions.setCode(APP, V, fn, code));
  if ((await make.sdk.functions.getCode(APP, V, fn)).trim() !== code.trim()) problems.push(`function ${fn} readback differs`);
}

// 5. Modules
const TYPE = { action: 4, search: 9, universal: 12 };
const existingModules = new Set((await make.sdk.modules.list(APP, V)).map((m) => m.name));
for (const mod of ['verifyEmail', 'verifyBatch', 'getCredits', 'makeApiCall']) {
  const meta = json(`modules/${mod}/metadata.json`);
  if (!existingModules.has(mod)) {
    const body = { name: mod, typeId: TYPE[meta.type], label: meta.label, description: meta.description, connection: CONN };
    if (meta.crud) body.crud = meta.crud;
    await step(`create module ${mod}`, () => make.sdk.modules.create(APP, V, body));
  } else {
    // Label and description are form fields, not sections: update them in place.
    const cur = await make.sdk.modules.get(APP, V, mod);
    if (cur.label !== meta.label || cur.description !== meta.description) {
      await step(`${mod} label set`, () => make.sdk.modules.update(APP, V, mod, { label: meta.label, description: meta.description }));
    }
  }
  for (const sec of ['api', 'parameters', 'expect', 'interface', 'samples']) {
    const src = read(`modules/${mod}/${sec}.json`);
    await step(`${mod} ${sec} set`, () => make.sdk.modules.setSection(APP, V, mod, sec, src));
    if (!same(await make.sdk.modules.getSection(APP, V, mod, sec), src)) problems.push(`${mod} ${sec} readback differs`);
  }
  const m = await make.sdk.modules.get(APP, V, mod);
  log('     ', JSON.stringify({ name: m.name, typeId: m.typeId, crud: m.crud, connection: m.connection, public: m.public }));
  if (m.connection !== CONN) problems.push(`${mod} not bound to ${CONN}`);
  if (m.label !== meta.label || m.description !== meta.description) problems.push(`${mod} label readback differs`);
}

// 6. Groups and icon
const groups = read('groups.json');
await step('groups set', () => make.sdk.apps.setSection(APP, V, 'groups', groups));
if (!same(await make.sdk.apps.getSection(APP, V, 'groups'), groups)) problems.push('groups readback differs');
await step('icon set', () => make.sdk.apps.setIcon(APP, V, new Uint8Array(readFileSync(`${SRC}/listing/logo-512.png`))));

log('\nmodules on remote:', (await make.sdk.modules.list(APP, V)).map((m) => m.name).join(', '));
log('connections on remote:', (await make.sdk.connections.list(APP)).map((c) => `${c.name} (${c.type})`).join(', '));
log(problems.length ? `\nPROBLEMS:\n- ${problems.join('\n- ')}` : '\nall readbacks match');
