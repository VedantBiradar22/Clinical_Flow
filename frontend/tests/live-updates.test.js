import test from 'node:test';
import assert from 'node:assert/strict';
import { notifyDataChanged, LIVE_EVENT, LIVE_CHANNEL } from '../src/lib/liveUpdates.js';

test('invalidation shares no account, patient or credential data', () => {
  const messages = [];
  let closed = false;
  let eventName;
  const previousWindow = globalThis.window;
  const previousChannel = globalThis.BroadcastChannel;
  globalThis.window = { dispatchEvent(event) { eventName = event.type; } };
  globalThis.BroadcastChannel = class {
    constructor(name) { assert.equal(name, LIVE_CHANNEL); }
    postMessage(value) { messages.push(value); }
    close() { closed = true; }
  };
  try {
    notifyDataChanged();
    assert.equal(eventName, LIVE_EVENT);
    assert.deepEqual(messages, ['changed']);
    assert.equal(closed, true);
    globalThis.BroadcastChannel = undefined;
    notifyDataChanged();
  } finally {
    globalThis.window = previousWindow;
    globalThis.BroadcastChannel = previousChannel;
  }
});
