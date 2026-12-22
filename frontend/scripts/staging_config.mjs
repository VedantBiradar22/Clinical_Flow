const productionApi = 'clinicflow-api-j3wl.onrender.com';
const stagingLabel = /(?:^|[.-])(?:staging|stage|test|preview)(?:[.-]|$)/i;

export function stagingApiBase(value) {
  let url;
  try { url = new URL(value); } catch { throw new Error('Set VITE_API_BASE_URL to a staging HTTPS API URL.'); }
  if (url.protocol !== 'https:' || url.username || url.password || url.port || url.search || url.hash ||
      url.pathname.replace(/\/$/, '') !== '/api/v1' || url.hostname === productionApi ||
      !stagingLabel.test(url.hostname)) {
    throw new Error('Use an HTTPS staging API origin ending in /api/v1.');
  }
  return url.origin + '/api/v1';
}
