import http from 'node:http';
import { createReadStream } from 'node:fs';
import { mkdtemp, readFile, rm, stat } from 'node:fs/promises';
import { createGzip } from 'node:zlib';
import { pipeline } from 'node:stream';
import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// Run after npm run build. No production API or patient data is used.
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../dist');
const chrome = process.env.CHROME_PATH || (process.platform === 'win32'
  ? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe' : '/usr/bin/google-chrome');
const runs = Number(process.env.BENCHMARK_RUNS || 3);
if (!Number.isInteger(runs) || runs < 1) throw Error('BENCHMARK_RUNS must be a positive integer');
const slow = process.env.BENCHMARK_PROFILE === 'slow';
const network = slow
  ? { latency: 400, download: 400, upload: 200 }
  : { latency: 150, download: 1600, upload: 750 };
const pages = [
  ['landing', null], ['login', null], ['register', null],
  ['patient-dashboard', 'patient'], ['booking', 'patient'],
  ['doctor-dashboard', 'doctor'], ['clinical-notes', 'doctor'],
  ['receptionist-dashboard', 'receptionist'], ['clinic-dashboard', 'admin'],
  ['platform-clinics', 'platform'], ['platform-activity', 'platform'],
];
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css',
  '.svg': 'image/svg+xml', '.json': 'application/json', '.png': 'image/png' };
const server = http.createServer(async (req, res) => {
  try {
    const pathname = new URL(req.url, 'http://localhost').pathname;
    const file = path.resolve(root, '.' + (pathname === '/' ? '/index.html' : pathname));
    if (!file.startsWith(root + path.sep) || !(await stat(file)).isFile()) throw Error('not found');
    res.setHeader('Content-Type', types[path.extname(file)] || 'application/octet-stream');
    if ((req.headers['accept-encoding'] || '').includes('gzip')) {
      res.setHeader('Content-Encoding', 'gzip');
      res.setHeader('Vary', 'Accept-Encoding');
      pipeline(createReadStream(file), createGzip(), res, () => {});
    } else pipeline(createReadStream(file), res, () => {});
  } catch { res.writeHead(404).end(); }
});
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function connect(url) {
  const ws = new WebSocket(url);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0;
  const pending = new Map();
  const documents = [];
  ws.onmessage = event => {
    const msg = JSON.parse(event.data);
    if (msg.method === 'Network.responseReceived' && msg.params.type === 'Document') {
      documents.push(msg.params.response);
    }
    if (msg.id && pending.has(msg.id)) {
      const [resolve, reject] = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(Error(msg.error.message)); else resolve(msg.result);
    }
  };
  return { documents, close: () => ws.close(), send: (method, params = {}) => new Promise((resolve, reject) => {
    const key = ++id; pending.set(key, [resolve, reject]);
    ws.send(JSON.stringify({ id: key, method, params }));
  }) };
}
const instrumentation = `
  window.__perf = { lcp: 0, heading: 0, pending: 0, lastResponse: 0 };
  const originalFetch = window.fetch.bind(window);
  window.fetch = async (input, options) => {
    const url = new URL(typeof input === 'string' ? input : input.url, location.href);
    if (url.hostname !== 'clinicflow-api-j3wl.onrender.com') return originalFetch(input, options);
    window.__perf.pending++;
    try {
      await new Promise(resolve => setTimeout(resolve, NETWORK_LATENCY));
      const p = url.pathname;
      let body = [];
      if (p.endsWith('/doctor/dashboard')) body = {
        doctor_name: 'Test User', specialization: 'General Medicine',
        queue: [{ appointment_id: 'benchmark-appointment', patient_name: 'Fictional Patient',
          reference_code: 'TEST-001', status: 'confirmed' }]
      };
      else if (p.endsWith('/patient/dashboard')) body = {
        profile: { full_name: 'Test User' }, stats: {}, next_appointment: null
      };
      else if (p.endsWith('/clinic/dashboard')) body = {
        clinic: { name: 'Test Clinic', status: 'active' }, counts: {},
        appointments: [], waiting_queue: [], activities: []
      };
      else if (p.endsWith('/clinical-note')) body = { id: 'test-note', status: 'draft' };
      else if (p.endsWith('/platform/clinics')) body = {
        items: [], total: 0, stats: { total: 0, active: 0, pending: 0, inactive: 0 }
      };
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
    } finally {
      window.__perf.pending--;
      window.__perf.lastResponse = performance.now();
    }
  };
  new PerformanceObserver(list => {
    for (const entry of list.getEntries()) window.__perf.lcp = entry.startTime;
  }).observe({ type: 'largest-contentful-paint', buffered: true });
  function checkHeading() {
    const el = document.querySelector('#root h1, #root main h2, #root .page-header h2');
    if (el && el.getBoundingClientRect().width && el.textContent.trim()) {
      window.__perf.heading = performance.now();
    } else requestAnimationFrame(checkHeading);
  }
  requestAnimationFrame(checkHeading);
`;
let browser, profile, base;
try {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  base = 'http://127.0.0.1:' + server.address().port;
  profile = await mkdtemp(path.join(tmpdir(), 'clinicflow-3g-'));
  browser = spawn(chrome, ['--headless=new', '--disable-gpu', '--no-first-run',
    '--no-default-browser-check', '--disable-background-networking', '--remote-debugging-port=0',
    '--user-data-dir=' + profile, 'about:blank'], { windowsHide: true, stdio: 'ignore' });
  let spawnError;
  browser.on('error', e => { spawnError = e; });
  let port;
  for (let i = 0; i < 100; i++) {
    if (spawnError) throw spawnError;
    try { port = (await readFile(path.join(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0]; break; }
    catch { await sleep(100); }
  }
  if (!port) throw Error('Chrome did not start');
  const results = [];
  for (const [screen, role] of pages) {
    const samples = [];
    for (let run = 0; run < runs; run++) {
      const target = await (await fetch('http://127.0.0.1:' + port + '/json/new?about:blank', { method: 'PUT' })).json();
      const cdp = await connect(target.webSocketDebuggerUrl);
      try {
        await cdp.send('Page.enable');
        await cdp.send('Network.enable');
        await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
        await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: network.latency,
          downloadThroughput: network.download * 1024 / 8, uploadThroughput: network.upload * 1024 / 8,
          connectionType: 'cellular3g' });
        // Block external traffic. The test fixture simulates API latency in the page.
        await cdp.send('Network.setBlockedURLs', { urls: ['https://*'] });
        const session = role === 'platform' ? `if (location.origin === ${JSON.stringify(base)}) {
          sessionStorage.setItem('clinicflow.platform.access_token', 'fictional-benchmark-token');
          sessionStorage.setItem('clinicflow.platform.user', JSON.stringify({full_name: 'Test Owner'}));
        }` : role ? `if (location.origin === ${JSON.stringify(base)}) {
          sessionStorage.setItem('clinicflow.access_token', 'fictional-benchmark-token');
          sessionStorage.setItem('clinicflow.user', JSON.stringify({role: ${JSON.stringify(role)}, full_name: 'Test User'}));
        }` : '';
        await cdp.send('Page.addScriptToEvaluateOnNewDocument', {
          source: instrumentation.replace('NETWORK_LATENCY', String(network.latency)) + session
        });
        const extra = screen === 'clinical-notes' ? '&appointmentId=benchmark-appointment' : '';
        const navigation = await cdp.send('Page.navigate', { url: base + '/?screen=' + screen + extra });
        if (navigation.errorText) throw Error('Navigation failed for ' + screen + ': ' + navigation.errorText);
        let sample;
        for (let i = 0; i < 150; i++) {
          await sleep(100);
          const value = await cdp.send('Runtime.evaluate', { expression:
            'JSON.stringify({ ...window.__perf, now: performance.now(), fcp: performance.getEntriesByName("first-contentful-paint")[0]?.startTime || 0 })',
            returnByValue: true });
          try { sample = JSON.parse(value.result.value); } catch { continue; }
          if (sample.heading && sample.lcp && !sample.pending &&
              sample.now > Math.max(sample.heading, sample.lastResponse) + 600) break;
        }
        if (!sample?.heading || !sample?.lcp) throw Error('No heading or LCP for ' + screen);
        if (!cdp.documents.some(doc => doc.url.startsWith(base + '/') && doc.status === 200)) {
          throw Error('No successful application document for ' + screen);
        }
        if (role && !sample.lastResponse) throw Error('No simulated API response for ' + screen);
        if (process.env.BENCHMARK_TRACE === '1') {
          const trace = await cdp.send('Runtime.evaluate', { returnByValue: true, expression:
            'JSON.stringify(performance.getEntriesByType("resource").map(r => ({path: new URL(r.name).pathname, bytes: r.encodedBodySize, end_ms: Math.round(r.responseEnd)})))' });
          console.error('Resource timings for ' + screen + ': ' + trace.result.value);
        }
        samples.push(Math.round(Math.max(sample.lcp, sample.heading, sample.lastResponse)));
        console.error(screen + ' run ' + (run + 1) + ': ' + samples.at(-1) + ' ms');
      } finally {
        cdp.close();
        await fetch('http://127.0.0.1:' + port + '/json/close/' + target.id);
      }
    }
    const sorted = [...samples].sort((a, b) => a - b);
    const median = sorted[Math.floor(sorted.length / 2)];
    results.push({ screen, samples_ms: samples, median_ms: median, max_ms: sorted.at(-1),
      pass: sorted.at(-1) < 2000 });
  }
  console.log(JSON.stringify({ profile: (slow ? 'Slow' : 'Fast') + ' 3G', network,
    scope: 'Cold cache, max of LCP, heading and simulated API response time; real backend excluded',
    results }, null, 2));
  if (results.some(result => !result.pass)) process.exitCode = 1;
} finally {
  server.close();
  if (browser && browser.exitCode === null) {
    browser.kill();
    await new Promise(resolve => { browser.once('exit', resolve); setTimeout(resolve, 3000).unref(); });
  }
  if (profile) await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
