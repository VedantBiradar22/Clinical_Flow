import { notifyDataChanged } from './liveUpdates.js';
﻿const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV
    ? 'http://127.0.0.1:8000/api/v1'
    : 'https://clinicflow-api-j3wl.onrender.com/api/v1')
).replace(/\/+$/, '');

const ACCESS_TOKEN_KEY = 'clinicflow.access_token';
const USER_KEY = 'clinicflow.user';
const PLATFORM_TOKEN_KEY = 'clinicflow.platform.access_token';
const PLATFORM_USER_KEY = 'clinicflow.platform.user';

async function fetchClinicFlow(url, options) {
  try {
    return await fetch(url, options);
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new Error('ClinicFlow could not reach the service. Check your connection, then try again in a few seconds.');
  }
}

export function saveAuthSession(loginResponse) {
  if (!loginResponse?.access_token || !loginResponse?.user) {
    throw new Error('The login response was incomplete.');
  }

  window.sessionStorage.setItem(ACCESS_TOKEN_KEY, loginResponse.access_token);
  window.sessionStorage.setItem(USER_KEY, JSON.stringify(loginResponse.user));
}

export function getAccessToken() {
  return window.sessionStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getAuthUser() {
  const savedUser = window.sessionStorage.getItem(USER_KEY);
  if (!savedUser) return null;

  try {
    return JSON.parse(savedUser);
  } catch {
    window.sessionStorage.removeItem(USER_KEY);
    return null;
  }
}

export function updateAuthUser(user) {
  const currentUser = getAuthUser();
  if (!currentUser || !user) return;
  window.sessionStorage.setItem(USER_KEY, JSON.stringify({ ...currentUser, ...user }));
}

export function clearAuthSession() {
  window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
  window.sessionStorage.removeItem(USER_KEY);
}

export function savePlatformSession(loginResponse) {
  if (!loginResponse?.access_token || !loginResponse?.user) {
    throw new Error('The platform login response was incomplete.');
  }
  window.sessionStorage.setItem(PLATFORM_TOKEN_KEY, loginResponse.access_token);
  window.sessionStorage.setItem(PLATFORM_USER_KEY, JSON.stringify(loginResponse.user));
}

export function getPlatformToken() {
  return window.sessionStorage.getItem(PLATFORM_TOKEN_KEY);
}

export function getPlatformUser() {
  try {
    return JSON.parse(window.sessionStorage.getItem(PLATFORM_USER_KEY) || 'null');
  } catch {
    window.sessionStorage.removeItem(PLATFORM_USER_KEY);
    return null;
  }
}

export function clearPlatformSession() {
  window.sessionStorage.removeItem(PLATFORM_TOKEN_KEY);
  window.sessionStorage.removeItem(PLATFORM_USER_KEY);
}

export async function apiRequest(path, options = {}) {
  // Tenant identity must come from the authenticated server-side membership.
  // Do not add a clinic ID from browser state, query parameters, or request forms.
  const { body, headers: suppliedHeaders, ...fetchOptions } = options;
  const headers = new Headers(suppliedHeaders || {});
  const token = getAccessToken();

  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const isFormData =
    typeof FormData !== 'undefined' && body instanceof FormData;

  if (body !== undefined && !isFormData && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetchClinicFlow(`${API_BASE_URL}${path}`, {
    ...fetchOptions,
    headers,
    ...(body === undefined
      ? {}
      : {
          body: isFormData || typeof body === 'string'
            ? body
            : JSON.stringify(body),
        }),
  });

  let data = null;
  if (response.status !== 204) {
    const responseText = await response.text();
    if (responseText) {
      try {
        data = JSON.parse(responseText);
      } catch {
        data = { detail: responseText };
      }
    }
  }

  if (response.status === 401) {
    clearAuthSession();
  }

  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg || 'Invalid request').join(' ')
      : typeof detail === 'string'
        ? detail
        : `Request failed (${response.status}).`;

    throw new Error(message);
  }

  if (fetchOptions.method && !['GET', 'HEAD', 'OPTIONS'].includes(fetchOptions.method.toUpperCase())) notifyDataChanged();
  return data;
}

export async function platformApiRequest(path, options = {}) {
  const { body, headers: suppliedHeaders, ...fetchOptions } = options;
  const headers = new Headers(suppliedHeaders || {});
  const token = getPlatformToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (body !== undefined && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  const response = await fetchClinicFlow(`${API_BASE_URL}${path}`, {
    ...fetchOptions,
    headers,
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  const text = response.status === 204 ? '' : await response.text();
  let data = null;
  if (text) {
    try { data = JSON.parse(text); } catch { data = { detail: text }; }
  }
  if (response.status === 401) clearPlatformSession();
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status}).`);
  }
  if (fetchOptions.method && !['GET', 'HEAD', 'OPTIONS'].includes(fetchOptions.method.toUpperCase())) notifyDataChanged();
  return data;
}
