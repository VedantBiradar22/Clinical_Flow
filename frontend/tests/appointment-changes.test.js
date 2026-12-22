import test from 'node:test';
import assert from 'node:assert/strict';
import { canChangeAppointment, clinicDate } from '../src/lib/appointmentChanges.js';

test('only future booked or confirmed appointments can be changed', () => {
  const now = Date.parse('2026-12-18T10:00:00Z');
  const future = '2026-12-18T11:00:00Z';
  for (const status of ['booked', 'confirmed']) {
    assert.equal(canChangeAppointment({ status, appointment_at_utc: future }, now), true);
  }
  for (const status of ['checked_in', 'waiting', 'in_consultation', 'completed', 'cancelled', 'no_show']) {
    assert.equal(canChangeAppointment({ status, appointment_at_utc: future }, now), false);
  }
  assert.equal(canChangeAppointment({ status: 'confirmed', appointment_at_utc: 'invalid' }, now), false);
  assert.equal(canChangeAppointment({ status: 'confirmed', appointment_at_utc: '2026-12-18T09:00:00Z' }, now), false);
});

test('rescheduling dates use the clinic timezone across midnight', () => {
  const instant = '2026-12-18T21:30:00Z';
  assert.equal(clinicDate(instant, 'Asia/Kolkata'), '2026-12-19');
  assert.equal(clinicDate(instant, 'America/New_York'), '2026-12-18');
  assert.equal(clinicDate('invalid', 'UTC'), '');
});
