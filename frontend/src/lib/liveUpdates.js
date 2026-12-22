// Send invalidation signals only. Each tab reloads through its own authenticated API.
export const LIVE_EVENT = 'clinicflow:data-changed';
export const LIVE_CHANNEL = 'clinicflow:data-invalidation';
export function notifyDataChanged() {
  window.dispatchEvent(new Event(LIVE_EVENT));
  if (typeof BroadcastChannel !== 'undefined') {
    try {
      const channel = new BroadcastChannel(LIVE_CHANNEL);
      channel.postMessage('changed');
      channel.close();
    } catch { /* Polling still refreshes when browser messaging is unavailable. */ }
  }
}
