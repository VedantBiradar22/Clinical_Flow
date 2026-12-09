import assert from 'node:assert/strict';
import test from 'node:test';

import { normalizePhoneNumber } from './phone.js';

test('normalizes an Indian mobile entered as ten digits', () => {
  assert.equal(normalizePhoneNumber('9515336075'), '+919515336075');
});

test('normalizes formatted E.164 phone numbers', () => {
  assert.equal(normalizePhoneNumber('+91 95153 36075'), '+919515336075');
});

test('rejects invalid Indian mobile lengths and prefixes', () => {
  assert.equal(normalizePhoneNumber('951533607'), null);
  assert.equal(normalizePhoneNumber('+91951533607'), null);
  assert.equal(normalizePhoneNumber('0515336075'), null);
});
