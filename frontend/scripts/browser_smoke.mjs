import http from 'node:http';
import net from 'node:net';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { mkdtemp, readFile, rm, stat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { spawn } from 'node:child_process';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../..');
const backend = path.join(root, 'backend');
const frontend = path.join(root, 'frontend');
const serverScript = path.join(backend, 'scripts/browser_smoke_server.py');
const chrome = process.env.CHROME_PATH || (process.platform === 'win32'
  ? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe' : '/usr/bin/google-chrome');
const python = process.env.PYTHON || 'python';
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const children = [];
let temporary, server, connection, inspectPage;
async function until(fn, label, timeout = 30000) {
  const end = Date.now() + timeout;
  let last;
  while (Date.now() < end) {
    try { const value = await fn(); if (value) return value; } catch (error) { last = error; }
    await sleep(150);
  }
  throw Error('Timed out: ' + label + (last ? ' (' + last.message + ')' : ''));
}
async function port() {
  const socket = net.createServer();
  await new Promise(resolve => socket.listen(0, '127.0.0.1', resolve));
  const n = socket.address().port;
  await new Promise(resolve => socket.close(resolve));
  return n;
}
function launch(command, args, options = {}) {
  const child = spawn(command, args, { ...options, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
  child.output = '';
  for (const stream of [child.stdout, child.stderr]) stream.on('data', data => {
    child.output = (child.output + data.toString()).slice(-5000);
  });
  child.on('error', error => { child.output += error.message; });
  children.push(child);
  return child;
}
async function completed(child, label) {
  await until(() => child.exitCode !== null || child.signalCode !== null, label, 90000);
  if (child.exitCode !== 0) throw Error(label + ': ' + child.output);
}
async function connect(url) {
  const ws = new WebSocket(url);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0;
  const pending = new Map(), responses = [];
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.method === 'Network.responseReceived') responses.push(message.params.response);
    if (!pending.has(message.id)) return;
    const [resolve, reject] = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(Error(message.error.message)); else resolve(message.result);
  };
  return { responses, close: () => ws.close(), send: (method, params = {}) => new Promise((resolve, reject) => {
    const key = ++id;
    pending.set(key, [resolve, reject]);
    ws.send(JSON.stringify({ id: key, method, params }));
  }) };
}
try {
  temporary = await mkdtemp(path.join(tmpdir(), 'clinicflow-smoke-'));
  const apiPort = await port(), webPort = await port();
  const origin = 'http://127.0.0.1:' + webPort;
  const api = 'http://127.0.0.1:' + apiPort + '/api/v1';
  const dist = path.join(temporary, 'dist');
  const build = launch(process.execPath, [path.join(frontend, 'node_modules/vite/bin/vite.js'),
    'build', '--outDir', dist], { cwd: frontend, env: { ...process.env, VITE_API_BASE_URL: api } });
  await completed(build, 'frontend build');
  const service = launch(python, [serverScript, backend, temporary, String(apiPort), origin], {
    cwd: backend, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' },
  });
  await until(async () => {
    if (service.exitCode !== null) throw Error(service.output);
    return (await fetch(api.replace('/api/v1', '/api/v1/health'))).ok;
  }, 'local API startup', 90000);
  const fixture = JSON.parse(await readFile(path.join(temporary, 'fixture.json'), 'utf8'));
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' };
  server = http.createServer(async (req, res) => {
    try {
      const pathname = new URL(req.url, origin).pathname;
      const file = path.resolve(dist, '.' + (pathname === '/' ? '/index.html' : pathname));
      if (!file.startsWith(dist + path.sep) || !(await stat(file)).isFile()) throw Error();
      res.setHeader('Content-Type', types[path.extname(file)] || 'application/octet-stream');
      res.end(await readFile(file));
    } catch { res.writeHead(404).end(); }
  });
  await new Promise(resolve => server.listen(webPort, '127.0.0.1', resolve));
  const profile = path.join(temporary, 'chrome');
  const browser = launch(chrome, ['--headless=new', '--disable-gpu', '--no-first-run',
    '--disable-background-networking', '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank']);
  const active = await until(async () => {
    if (browser.exitCode !== null) throw Error(browser.output);
    return (await readFile(path.join(profile, 'DevToolsActivePort'), 'utf8')).split(/\r?\n/)[0];
  }, 'Chrome startup');
  const tabs = await (await fetch('http://127.0.0.1:' + active + '/json/list')).json();
  connection = await connect(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
  await connection.send('Page.enable');
  await connection.send('Runtime.enable');
  await connection.send('Network.enable');
  await connection.send('Network.setBlockedURLs', { urls: ['https://*'] });
  async function evaluate(expression) {
    const result = await connection.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (result.exceptionDetails) throw Error(result.exceptionDetails.text);
    return result.result.value;
  }
  inspectPage = () => evaluate('document.body.innerText.slice(0, 1800)');
  const navigate = url => connection.send('Page.navigate', { url });
  const exists = selector => until(() => evaluate('Boolean(document.querySelector(' + JSON.stringify(selector) + '))'), selector);
  async function fill(selector, value) {
    await exists(selector);
    await evaluate(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)});
      const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, ${JSON.stringify(value)});
      el.dispatchEvent(new Event('input', {bubbles: true}));
      el.dispatchEvent(new Event('change', {bubbles: true}));
    })()`);
  }
  const click = selector => evaluate('document.querySelector(' + JSON.stringify(selector) + ').click()');
  const clickText = text => evaluate(`Array.from(document.querySelectorAll('button')).find(b => b.textContent.trim() === ${JSON.stringify(text)}).click()`);
  const password = 'ClinicFlowDemo!2026';
  async function login(email, platform = false) {
    if (await evaluate('location.origin') === origin) await evaluate('sessionStorage.clear()');
    await navigate(origin + '/?screen=' + (platform ? 'platform-clinics' : 'login'));
    if (!platform) { await exists('form.auth-form'); await clickText('Email'); }
    await fill(platform ? '#platform-email' : '#login-email', email);
    await fill(platform ? '#platform-password' : '#login-password', password);
    await click(platform ? 'form.form-grid button[type=submit]' : 'form.auth-form button[type=submit]');
    const key = platform ? 'clinicflow.platform.access_token' : 'clinicflow.access_token';
    await until(() => evaluate('Boolean(sessionStorage.getItem(' + JSON.stringify(key) + '))'), 'login ' + email, 10000);
    await exists('h1');
  }
  for (const [role, email] of [
    ['patient', 'patient.demo01.01@clinicflow.test'],
    ['receptionist', 'reception.demo01.01@clinicflow.test'],
    ['admin', 'admin.demo01.01@clinicflow.test'],
    ['doctor', fixture.doctor],
    ['platform', 'platform.admin@clinicflow.test'],
  ]) {
    const responseStart = connection.responses.length;
    await login(email, role === 'platform');
    await until(() => evaluate('Boolean(document.querySelector("h1")?.textContent.trim())'), role + ' heading');
    const endpoint = { patient: '/patient/dashboard', receptionist: '/queue',
      admin: '/clinic/dashboard', doctor: '/doctor/dashboard', platform: '/platform/clinics' }[role];
    await until(() => connection.responses.slice(responseStart).some(r =>
      r.url.startsWith(api) && new URL(r.url).pathname.endsWith(endpoint) && r.status === 200), role + ' dashboard', 10000);
    console.log(role + ' login and dashboard rendered');
    if (role === 'doctor') {
      await navigate(origin + '/?screen=clinical-notes&appointmentId=' + fixture.appointment);
      await until(() => evaluate('Boolean(document.querySelector("#note-complaint")) && Array.from(document.querySelectorAll("button")).some(b => b.textContent.trim() === "Generate AI Summary" && !b.disabled)'), 'clinical form loaded');
      await fill('#note-complaint', 'Fictional fatigue for browser verification.');
      await fill('#note-findings', 'Fictional examination findings.');
      await clickText('Generate AI Summary');
      await until(() => evaluate('document.body.innerText.includes("Draft generated. Review it before approval.")'), 'summary generation');
      await until(() => evaluate('document.body.innerText.includes("Fictional fatigue.")'), 'summary content');
      console.log('doctor clinical summary generated with a local provider stub');
      await clickText('Edit Summary');
      await fill('[aria-label="Edit Chief Complaint"]', 'Fictional fatigue reviewed by doctor.');
      await clickText('Done Editing');
      await clickText('Save Notes');
      await until(() => evaluate('document.body.innerText.includes("Your edited draft is saved")'), 'save edited summary');
      await clickText('Approve Summary');
      await until(() => evaluate('document.body.innerText.includes("Summary approved and saved")'), 'approve summary');
      await navigate(origin + '/?screen=clinical-notes&appointmentId=' + fixture.appointment);
      await until(() => evaluate('document.body.innerText.includes("Fictional fatigue reviewed by doctor.")'), 'reload approved summary');
      console.log('doctor edited, saved, approved and reloaded the local clinical note');
    }
    await sleep(500);
  }
  const errors = connection.responses.filter(r => r.url.startsWith(api) && r.status >= 400 &&
    !(r.status === 404 && new URL(r.url).pathname.endsWith('/clinical-note')));
  if (errors.length) throw Error('API errors: ' + errors.map(r => r.status + ' ' + new URL(r.url).pathname).join(', '));
  console.log('All local browser smoke checks passed.');
} catch (error) {
  if (inspectPage) {
    try { console.error('Page:', await inspectPage()); } catch {}
    console.error('API responses:', connection.responses.filter(r => r.url.includes('/api/v1/'))
      .map(r => r.status + ' ' + new URL(r.url).pathname).slice(-12).join(', '));
  }
  throw error;
} finally {
  connection?.close();
  server?.close();
  for (const child of children.reverse()) if (child.exitCode === null) child.kill();
  if (temporary) await rm(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 });
}
