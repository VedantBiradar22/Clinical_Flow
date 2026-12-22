import test from 'node:test';
import assert from 'node:assert/strict';
import { formatConsultationFee } from './consultationFee.js';

test('formats consultation fees consistently in INR without rounding paise away', () => {
  assert.equal(formatConsultationFee(50), '₹50');
  assert.equal(formatConsultationFee('1250.50'), '₹1,250.50');
  assert.equal(formatConsultationFee(0), '₹0');
});

test('handles missing or invalid fees', () => {
  for (const value of [null, undefined, '', 'invalid']) {
    assert.equal(formatConsultationFee(value), 'Fee set by clinic');
  }
});
