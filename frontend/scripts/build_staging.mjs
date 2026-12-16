import { spawnSync } from 'node:child_process';
import { readFile, readdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { stagingApiBase } from './staging_config.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const api = stagingApiBase(process.env.VITE_API_BASE_URL);
const origin = new URL(api).origin;
const vite = path.join(root, 'node_modules', 'vite', 'bin', 'vite.js');
const result = spawnSync(process.execPath, [vite, 'build', '--outDir', 'dist-staging'], {
  cwd: root, stdio: 'inherit', env: { ...process.env, VITE_API_BASE_URL: api },
});
if (result.error) throw result.error;
if (result.status !== 0) process.exit(result.status || 1);

const headersPath = path.join(root, 'dist-staging', '_headers');
const headers = await readFile(headersPath, 'utf8');
const productionOrigin = 'https://clinicflow-api-j3wl.onrender.com';
if (!headers.includes(productionOrigin)) throw new Error('Expected API origin missing from Pages headers.');
await writeFile(headersPath, headers.replaceAll(productionOrigin, origin), 'utf8');
const assets = path.join(root, 'dist-staging', 'assets');
const scripts = (await readdir(assets)).filter(name => name.endsWith('.js'));
const bundles = await Promise.all(scripts.map(name => readFile(path.join(assets, name), 'utf8')));
if (!bundles.some(bundle => bundle.includes(origin)) || bundles.some(bundle => bundle.includes(productionOrigin))) {
  throw new Error('Staging bundle must reference the staging API and exclude the production API.');
}
console.log('Staging build written to dist-staging with staging API security policy.');
