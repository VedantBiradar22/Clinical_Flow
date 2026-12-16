import '../../styles/patient.css';
import { useEffect, useMemo, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { apiRequest } from '../../lib/apiClient.js';

function localDateValue(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function formatFee(value) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return 'Fee set by clinic';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(amount);
}

function initials(name = '') {
  return name.split(/\s+/).filter(Boolean).map((part) => part[0]).slice(0, 2).join('').toUpperCase();
}

export default function LiveBookingPage({ authUser }) {
  const [doctors, setDoctors] = useState([]);
  const [specializationFilter, setSpecializationFilter] = useState('');
  const [doctorId, setDoctorId] = useState('');
  const [appointmentDate, setAppointmentDate] = useState('');
  const [slots, setSlots] = useState([]);
  const [selectedSlot, setSelectedSlot] = useState(null);
  const [reason, setReason] = useState('');
  const [loadingDoctors, setLoadingDoctors] = useState(true);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [slotRefreshKey, setSlotRefreshKey] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [slotNotice, setSlotNotice] = useState('');
  const [doctorLoadError, setDoctorLoadError] = useState('');

  const selectedDoctor = doctors.find((doctor) => doctor.doctor_profile_id === doctorId) || null;
  const visibleDoctors = specializationFilter
    ? doctors.filter((doctor) => doctor.specialization === specializationFilter)
    : doctors;
  const specializations = useMemo(
    () => [...new Set(doctors.map((doctor) => doctor.specialization).filter(Boolean))].sort(),
    [doctors],
  );

  useEffect(() => {
    const controller = new AbortController();
    setLoadingDoctors(true);
    setDoctorLoadError('');
    apiRequest('/doctors', { signal: controller.signal })
      .then((items) => setDoctors(Array.isArray(items) ? items : []))
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setDoctorLoadError(loadError.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingDoctors(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    setSlots([]);
    setSelectedSlot(null);
    setError('');
    if (!doctorId || !appointmentDate) return undefined;

    const controller = new AbortController();
    const params = new URLSearchParams({ date: appointmentDate });
    setLoadingSlots(true);
    apiRequest(`/doctors/${encodeURIComponent(doctorId)}/slots?${params.toString()}`, {
      signal: controller.signal,
    })
      .then((items) => setSlots(Array.isArray(items) ? items : []))
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setError(loadError.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingSlots(false);
      });
    return () => controller.abort();
  }, [doctorId, appointmentDate, slotRefreshKey]);

  async function confirmAppointment() {
    if (!selectedDoctor || !selectedSlot) {
      setError('Choose a clinician, date, and available time to continue.');
      return;
    }

    setSubmitting(true);
    setError('');
    try {
      const appointment = await apiRequest('/appointments', {
        method: 'POST',
        body: {
          doctor_profile_id: selectedDoctor.doctor_profile_id,
          appointment_at_utc: selectedSlot.starts_at_utc,
          reason: reason.trim() || null,
        },
      });
      const query = new URLSearchParams({ screen: 'confirmation', appointmentId: appointment.id });
      window.location.assign(`?${query.toString()}`);
    } catch (saveError) {
      setError(saveError.message || 'We could not book this time. Please refresh availability and try again.');
      if (saveError.message?.toLowerCase().includes('no longer available')) {
        setError('');
        setSlotNotice('That time was just booked by another patient. Choose another available time.');
        setSelectedSlot(null);
        setSlotRefreshKey((current) => current + 1);
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <DashboardLayout
      role="patient"
      active="booking"
      userName={authUser?.full_name || 'Patient'}
      subtitle="Patient Account"
    >
      <PageHeader
        eyebrow="Appointments"
        title="Book an Appointment"
        description="Choose a clinician and an available time at your clinic. Your appointment is confirmed by the clinic system."
        action={<Button href="?screen=patient-dashboard" variant="secondary">Back to my account</Button>}
      />

      {doctorLoadError ? (
        <Card className="panel booking-state-card" role="alert">
          <span className="booking-state-card__icon"><Icon name="pulse" size={20} /></span>
          <div>
            <h2>We couldn’t load your clinic’s clinicians</h2>
            <p>{doctorLoadError}</p>
            <Button onClick={() => window.location.reload()}>Try again</Button>
          </div>
        </Card>
      ) : loadingDoctors ? (
        <Card className="panel booking-state-card" role="status">
          <span className="booking-state-card__icon"><Icon name="clock" size={20} /></span>
          <div><h2>Loading your clinic</h2><p>Getting active clinicians and appointment options…</p></div>
        </Card>
      ) : doctors.length === 0 ? (
        <Card className="panel booking-state-card">
          <span className="booking-state-card__icon"><Icon name="calendar" size={20} /></span>
          <div>
            <h2>No clinicians are available yet</h2>
            <p>Your clinic hasn’t added active doctors with appointment schedules. Please contact the clinic team or try again later.</p>
            <Button href="?screen=patient-dashboard" variant="secondary">Return to my account</Button>
          </div>
        </Card>
      ) : (
        <div className="booking-layout">
          <Card className="panel booking-card live-booking-card">
            <section className="live-booking-section" aria-labelledby="booking-doctor-title">
              <span className="live-booking-step">Step 1</span>
              <h2 id="booking-doctor-title">Choose a clinician</h2>
              <p className="booking-card__intro">Only active clinicians in your registered clinic are shown.</p>
              {specializations.length > 1 && (
                <label className="field live-booking-filter">
                  <span className="field__label">Specialization</span>
                  <select className="field__input" value={specializationFilter} onChange={(event) => {
                    const nextFilter = event.target.value;
                    setSpecializationFilter(nextFilter);
                    setSlotNotice('');
                    const firstMatch = doctors.find((doctor) => !nextFilter || doctor.specialization === nextFilter);
                    setDoctorId(firstMatch?.doctor_profile_id || '');
                  }}>
                    <option value="">All specializations</option>
                    {specializations.map((specialization) => <option value={specialization} key={specialization}>{specialization}</option>)}
                  </select>
                </label>
              )}
              <div className="doctor-selection">
                {visibleDoctors.map((doctor) => (
                  <button
                    type="button"
                    key={doctor.doctor_profile_id}
                    className={`doctor-option${doctorId === doctor.doctor_profile_id ? ' doctor-option--selected' : ''}`}
                    onClick={() => { setDoctorId(doctor.doctor_profile_id); setSlotNotice(''); }}
                    aria-pressed={doctorId === doctor.doctor_profile_id}
                  >
                    <span className="avatar avatar--large">{initials(doctor.full_name)}</span>
                    <span className="doctor-option__copy">
                      <strong>{doctor.full_name}</strong>
                      <small>{doctor.specialization} · {doctor.experience_years} years’ experience</small>
                    </span>
                    <strong className="doctor-option__fee">{formatFee(doctor.consultation_fee)}</strong>
                  </button>
                ))}
              </div>
            </section>

            <section className="live-booking-section" aria-labelledby="booking-date-title">
              <span className="live-booking-step">Step 2</span>
              <h2 id="booking-date-title">Select a date and time</h2>
              <p className="booking-card__intro">Available times are fetched from your clinician’s current schedule.</p>
              <Field
                id="appointment-date"
                label="Appointment date"
                type="date"
                min={localDateValue()}
                value={appointmentDate}
                disabled={!doctorId}
                onChange={(event) => { setAppointmentDate(event.target.value); setSlotNotice(''); }}
                hint={!doctorId ? 'Choose a clinician first.' : 'Times are shown in your clinic’s local time.'}
              />
              {loadingSlots && <p className="inline-notice" role="status">Checking available times…</p>}
              {slotNotice && <p className="inline-notice" role="status">{slotNotice}</p>}
              {appointmentDate && !loadingSlots && doctorId && slots.length === 0 && !error && (
                <p className="inline-notice" role="status">No times are available on this date. Choose another date.</p>
              )}
              {slots.length > 0 && (
                <div className="time-selection" role="group" aria-label="Available appointment times">
                  {slots.map((slot) => (
                    <button
                      type="button"
                      key={slot.starts_at_utc}
                      className={`time-option${selectedSlot?.starts_at_utc === slot.starts_at_utc ? ' time-option--selected' : ''}`}
                      onClick={() => setSelectedSlot(slot)}
                      aria-pressed={selectedSlot?.starts_at_utc === slot.starts_at_utc}
                    >
                      {slot.local_time}
                      <small>{slot.duration_minutes} min</small>
                    </button>
                  ))}
                </div>
              )}
            </section>

            <section className="live-booking-section" aria-labelledby="booking-reason-title">
              <span className="live-booking-step">Step 3</span>
              <h2 id="booking-reason-title">Add a visit note</h2>
              <p className="booking-card__intro">Optional. Please don’t include emergency details here.</p>
              <label className="field" htmlFor="appointment-reason">
                <span className="field__label">Reason for visit</span>
                <textarea
                  id="appointment-reason"
                  className="field__input field__textarea"
                  rows="3"
                  maxLength={1000}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  placeholder="For example, annual check-up"
                />
              </label>
            </section>

            {error && <p className="form-alert form-alert--error" role="alert">{error}</p>}

            <div className="booking-actions">
              <Button
                onClick={confirmAppointment}
                disabled={!selectedDoctor || !selectedSlot || loadingSlots || submitting}
              >
                {submitting ? 'Confirming…' : 'Confirm Appointment'}
                {!submitting && <Icon name="arrow" size={16} />}
              </Button>
            </div>
          </Card>

          <Card className="panel booking-summary live-booking-summary">
            <div className="panel__heading"><h2>Appointment summary</h2><span className="badge badge--neutral">Review</span></div>
            <div className="review-row"><span>Patient</span><strong>{authUser?.full_name || 'Your account'}</strong></div>
            <div className="review-row"><span>Clinician</span><strong>{selectedDoctor?.full_name || 'Choose a clinician'}</strong></div>
            <div className="review-row"><span>Specialization</span><strong>{selectedDoctor?.specialization || '—'}</strong></div>
            <div className="review-row"><span>Date</span><strong>{appointmentDate ? new Date(`${appointmentDate}T00:00:00`).toLocaleDateString('en-IN', { dateStyle: 'medium' }) : 'Choose a date'}</strong></div>
            <div className="review-row"><span>Time</span><strong>{selectedSlot?.local_time || 'Choose an available time'}</strong></div>
            <div className="summary-total"><strong>Consultation fee</strong><strong>{selectedDoctor ? formatFee(selectedDoctor.consultation_fee) : '—'}</strong></div>
            <p className="booking-privacy-note"><Icon name="shield" size={15} /> Booking details are linked to your signed-in patient account and clinic.</p>
          </Card>
        </div>
      )}
    </DashboardLayout>
  );
}
