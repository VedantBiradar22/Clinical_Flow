export function normalizePhoneNumber(value) {
  const compact = String(value || '').trim().replace(/[\s().-]/g, '');

  if (/^[6-9]\d{9}$/.test(compact)) return `+91${compact}`;
  if (/^91[6-9]\d{9}$/.test(compact)) return `+${compact}`;
  if (!/^\+[1-9]\d{7,14}$/.test(compact)) return null;
  if (compact.startsWith('+91') && !/^\+91[6-9]\d{9}$/.test(compact)) return null;
  return compact;
}
