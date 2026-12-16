import { useEffect, useRef, useState } from 'react';
import { apiRequest } from '../../lib/apiClient.js';

let scriptPromise;

function loadTurnstile() {
  if (window.turnstile) return Promise.resolve(window.turnstile);
  if (!scriptPromise) {
    scriptPromise = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
      script.async = true;
      script.onload = () => window.turnstile ? resolve(window.turnstile) : reject(new Error('Verification unavailable.'));
      script.onerror = () => reject(new Error('Verification unavailable.'));
      document.head.appendChild(script);
    }).catch((error) => { scriptPromise = undefined; throw error; });
  }
  return scriptPromise;
}

export function verificationHeaders(token) {
  return token ? { 'X-Turnstile-Token': token } : {};
}

// null means verification is pending, an empty string means it is disabled.
export default function HumanVerification({ onToken }) {
  const container = useRef(null);
  const [error, setError] = useState('');
  const [siteKey, setSiteKey] = useState('');
  useEffect(() => {
    let active = true;
    onToken(null);
    apiRequest('/auth/antibot')
      .then((config) => {
        if (!active) return;
        if (config.enabled) setSiteKey(config.site_key);
        else onToken('');
      })
      .catch(() => { if (active) setError('Verification could not be loaded. Refresh the page to retry.'); });
    return () => { active = false; };
  }, [onToken]);

  useEffect(() => {
    if (!siteKey) return undefined;
    let active = true;
    let widget;
    loadTurnstile().then((turnstile) => {
      if (!active || !container.current) return;
      widget = turnstile.render(container.current, {
        sitekey: siteKey,
        action: 'auth',
        size: 'flexible',
        callback: (token) => onToken(token),
        'expired-callback': () => onToken(null),
        'error-callback': () => { onToken(null); setError('Verification failed. Refresh the page to retry.'); },
      });
    }).catch(() => { if (active) setError('Verification could not be loaded. Refresh the page to retry.'); });
    return () => {
      active = false;
      if (widget !== undefined) window.turnstile?.remove(widget);
    };
  }, [siteKey, onToken]);

  return <><div ref={container} />{error && <p className="form-alert" role="alert">{error}</p>}</>;
}
