import { useEffect, useState } from 'react';
import Modal from '../../components/ui/Modal.jsx';
import Button from '../../components/ui/Button.jsx';
import Field from '../../components/ui/Field.jsx';
import { apiRequest } from '../../lib/apiClient.js';
import { clinicDate } from '../../lib/appointmentChanges.js';

export default function AppointmentChangeDialog({ appointment, mode, onClose, onUpdated }) {
  const [date, setDate] = useState(() => clinicDate(appointment.appointment_at_utc, appointment.clinic_timezone));
  const [slots, setSlots] = useState([]);
  const [selected, setSelected] = useState('');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    if (mode !== 'reschedule' || !date) return undefined;
    const controller = new AbortController();
    setLoading(true);
    setSlots([]);
    setSelected('');
    apiRequest(`/doctors/${encodeURIComponent(appointment.doctor_profile_id)}/slots?${new URLSearchParams({ date })}`, { signal: controller.signal })
      .then((items) => setSlots(Array.isArray(items) ? items : []))
      .catch((failure) => { if (failure.name !== 'AbortError') setError(failure.message || 'Could not load available times.'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [appointment.doctor_profile_id, date, mode, refresh]);

  async function submit() {
    if (saving || (mode === 'reschedule' && !selected)) return;
    setSaving(true);
    setError('');
    try {
      const path = `/appointments/${encodeURIComponent(appointment.id)}`;
      const updated = mode === 'cancel'
        ? await apiRequest(`${path}/cancel`, { method: 'POST' })
        : await apiRequest(`${path}/reschedule`, { method: 'PATCH', body: { appointment_at_utc: selected } });
      onUpdated(updated, mode);
    } catch (failure) {
      setError(failure.message || 'The appointment could not be changed.');
      if (mode === 'reschedule') setRefresh((value) => value + 1);
    } finally {
      setSaving(false);
    }
  }

  return <Modal open title={mode === 'cancel' ? 'Cancel appointment' : 'Reschedule appointment'} onClose={saving ? undefined : onClose}>
    <p>{appointment.doctor_name} · {appointment.reference_code}</p>
    {mode === 'cancel' ? <p>Cancel this appointment? The time will become available for booking again.</p> : <>
      <p>Choose a new available time with the same clinician. Times are shown in the clinic’s local time{appointment.clinic_timezone ? ` (${appointment.clinic_timezone})` : ''}.</p>
      <Field id="reschedule-date" label="Appointment date" type="date" min={clinicDate(new Date(), appointment.clinic_timezone)} value={date}
        onChange={(event) => { setDate(event.target.value); setError(''); }} />
      {loading && <p role="status">Checking available times…</p>}
      {!loading && date && !slots.length && !error && <p role="status">No times available on this date.</p>}
      <div className="time-selection" role="group" aria-label="Available appointment times">
        {slots.map((slot) => <button type="button" key={slot.starts_at_utc}
          className={`time-option${selected === slot.starts_at_utc ? ' time-option--selected' : ''}`}
          aria-pressed={selected === slot.starts_at_utc} onClick={() => setSelected(slot.starts_at_utc)}>{slot.local_time}</button>)}
      </div>
    </>}
    {error && <p className="form-alert form-alert--error" role="alert">{error}</p>}
    <div className="modal__actions">
      <Button variant="secondary" onClick={onClose} disabled={saving}>Keep appointment</Button>
      <Button className={mode === 'cancel' ? 'button--danger' : ''} onClick={submit}
        disabled={saving || (mode === 'reschedule' && !selected)}>
        {saving ? 'Saving…' : mode === 'cancel' ? 'Confirm cancellation' : 'Confirm new time'}
      </Button>
    </div>
  </Modal>;
}
