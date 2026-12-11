import { readFileSync } from 'node:fs';
export function loadEnv() {
  const txt = readFileSync(new URL('../.env.local', import.meta.url), 'utf8');
  const env = {};
  for (const line of txt.split('\n')) {
    const m = line.match(/^\s*([A-Z_]+)\s*=\s*(.*?)\s*$/);
    if (m) env[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
  let zone = (env.MAKE_ZONE || '').replace(/^https?:\/\//, '').replace(/\/.*$/, '');
  if (!/^[a-z0-9]+\.make\.(com|celonis\.com)$/.test(zone)) throw new Error('MAKE_ZONE invalid: ' + zone);
  if (!env.MAKE_API_TOKEN) throw new Error('MAKE_API_TOKEN empty');
  return { token: env.MAKE_API_TOKEN, zone };
}
