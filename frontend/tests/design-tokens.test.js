import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const tokens = await readFile(resolve(here, '../src/styles/tokens.css'), 'utf8');

test('ClinicalAPP design system keeps the requested brand tokens', () => {
  assert.match(tokens, /--color-primary:\s*#0f766e/i);
  assert.match(tokens, /--color-secondary:\s*#ccfbf1/i);
  assert.match(tokens, /--color-background:\s*#f8fafc/i);
  assert.match(tokens, /--color-surface:\s*#ffffff/i);
  assert.match(tokens, /--color-text:\s*#0f172a/i);
  assert.match(tokens, /--color-text-muted:\s*#64748b/i);
  assert.match(tokens, /--radius-card:\s*12px/i);
});
