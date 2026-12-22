import test from 'node:test';
import assert from 'node:assert/strict';
import { stagingApiBase } from './staging_config.mjs';

test('accepts a named HTTPS staging API', () => {
  assert.equal(stagingApiBase('https://clinicflow-api-staging.onrender.com/api/v1/'),
    'https://clinicflow-api-staging.onrender.com/api/v1');
});

test('rejects production and ambiguous API URLs', () => {
  for (const value of [undefined, 'https://clinicflow-api-j3wl.onrender.com/api/v1',
    'http://api-staging.example/api/v1', 'https://api.example/api/v1',
    'https://user@api-staging.example/api/v1', 'https://api-staging.example/api/v1?x=1']) {
    assert.throws(() => stagingApiBase(value));
  }
});
