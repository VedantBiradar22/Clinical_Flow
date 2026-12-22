import { useEffect, useState } from 'react';
import { LIVE_CHANNEL, LIVE_EVENT } from './liveUpdates.js';

// Broadcasts update tabs on this browser immediately. Polling covers other devices.
export function useLiveRevision(enabled = true) {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!enabled) return undefined;
    let timer;
    const refresh = () => {
      clearTimeout(timer);
      timer = setTimeout(() => setRevision((value) => value + 1), 150);
    };
    let channel = null;
    try { if (typeof BroadcastChannel !== 'undefined') channel = new BroadcastChannel(LIVE_CHANNEL); } catch { /* Polling remains available. */ }
    if (channel) channel.onmessage = refresh;
    window.addEventListener(LIVE_EVENT, refresh);
    window.addEventListener('focus', refresh);
    window.addEventListener('online', refresh);
    const interval = setInterval(refresh, 15000);
    return () => {
      clearTimeout(timer);
      clearInterval(interval);
      channel?.close();
      window.removeEventListener(LIVE_EVENT, refresh);
      window.removeEventListener('focus', refresh);
      window.removeEventListener('online', refresh);
    };
  }, [enabled]);
  return revision;
}
