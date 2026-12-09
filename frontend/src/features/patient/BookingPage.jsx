import { useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { patient } from '../../data/demoData.js';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const steps = ['Specialization', 'Doctor', 'Date', 'Time Slot', 'Patient Info', 'Confirm'];

const specialties = [
  { name: 'General Physician', detail: 'Routine check-ups & primary care', icon: 'stethoscope' },
  { name: 'Dermatologist', detail: 'Skin, hair & allergy care', icon: 'sparkle' },
  { name: 'Cardiologist', detail: 'Heart & blood pressure care', icon: 'heart' },
  { name: 'Orthopedic', detail: 'Joint, spine & sports injuries', icon: 'pulse' },
  { name: 'Dentist', detail: 'Dental hygiene & oral care', icon: 'check' },
];

const doctors = [
  { name: 'Dr. Maya Patel', specialty: 'General Physician', experience: '12 years', fee: '$85', days: 'Mon, Wed, Fri', initials: 'MP' },
  { name: 'Dr. David Kim', specialty: 'Dermatologist', experience: '8 years', fee: '$95', days: 'Mon, Tue, Thu', initials: 'DK' },
  { name: 'Dr. Sarah Chen', specialty: 'Cardiologist', experience: '10 years', fee: '$110', days: 'Tue, Thu, Sat', initials: 'SC' },
  { name: 'Dr. Rohan Verma', specialty: 'Orthopedic', experience: '11 years', fee: '$120', days: 'Mon, Wed, Fri', initials: 'RV' },
  { name: 'Dr. Kavita Rao', specialty: 'Dentist', experience: '9 years', fee: '$90', days: 'Tue, Thu, Sat', initials: 'KR' },
];

const dates = [
  { day: 'Tue', date: 'Dec 8', full: 'Tuesday, Dec 8, 2026' },
  { day: 'Wed', date: 'Dec 9', full: 'Wednesday, Dec 9, 2026' },
  { day: 'Thu', date: 'Dec 10', full: 'Thursday, Dec 10, 2026' },
  { day: 'Fri', date: 'Dec 11', full: 'Friday, Dec 11, 2026' },
  { day: 'Mon', date: 'Dec 14', full: 'Monday, Dec 14, 2026' },
];

const timeSlots = [
  { time: '09:00 AM', booked: false },
  { time: '09:30 AM', booked: true },
  { time: '10:00 AM', booked: false },
  { time: '10:30 AM', booked: false },
  { time: '11:00 AM', booked: true },
  { time: '11:30 AM', booked: false },
  { time: '01:00 PM', booked: false },
  { time: '02:30 PM', booked: false },
];

const stepTitles = [
  'Select Specialization',
  'Choose Your Doctor',
  'Select Appointment Date',
  'Select a Time Slot',
  'Patient Information',
  'Confirm Appointment',
];

function ReviewRow({ label, value }) {
  return (
    <div className="review-row">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

export default function BookingPage() {
  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const [step, setStep] = useState(0);
  const [specialty, setSpecialty] = useState(() => demoMode ? specialties[0].name : '');
  const [doctor, setDoctor] = useState(() => demoMode ? doctors[0] : null);
  const [date, setDate] = useState(() => demoMode ? dates[0] : null);
  const [time, setTime] = useState(() => demoMode ? '10:30 AM' : '');
  const [error, setError] = useState('');
  const [patientInfo, setPatientInfo] = useState({
    name: demoMode ? patient.name : '',
    age: demoMode ? String(patient.age) : '',
    phone: demoMode ? patient.phone : '',
    reason: demoMode ? 'Routine health check-up' : '',
  });

  const availableDoctors = doctors.filter((item) => item.specialty === specialty);

  function selectSpecialty(name) {
    setSpecialty(name);
    const firstDoctor = doctors.find((item) => item.specialty === name);
    if (firstDoctor) setDoctor(firstDoctor);
  }

  function continueBooking() {
    if (step === 4) {
      const hasRequiredInfo =
        patientInfo.name.trim() &&
        patientInfo.age.trim() &&
        patientInfo.phone.trim() &&
        patientInfo.reason.trim();

      if (!hasRequiredInfo) {
        setError('Complete all patient information before continuing.');
        return;
      }
    }

    setError('');

    if (step < 5) {
      setStep((current) => current + 1);
      return;
    }

    window.location.href = '?screen=confirmation';
  }

  function goBack() {
    setError('');
    setStep((current) => Math.max(0, current - 1));
  }

  function updatePatientInfo(field, value) {
    setPatientInfo((current) => ({ ...current, [field]: value }));
  }

  if (currentRole !== 'patient') return <main className="access-denied"><h1>Patient access required</h1><p>Appointments must be booked from a patient account.</p><Button href={`?screen=${currentRole === 'doctor' ? 'doctor-dashboard' : currentRole === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;

  if (!demoMode) return <DashboardLayout role="patient" active="booking" userName={authUser?.full_name || 'Patient'} subtitle="Patient Account"><PageHeader title="Book an Appointment" description="Choose a clinician and time at your clinic." /><p className="inline-notice" role="status">The authenticated booking flow will load only clinicians and availability from your clinic. Shared sample doctors and time slots are hidden until the tenant-scoped booking API is connected.</p><Card className="panel empty-state"><strong>Clinic availability is ready to connect</strong>Your selected appointment will be confirmed only after the clinic API creates it.</Card></DashboardLayout>;

  return (
    <DashboardLayout
      role="patient"
      active="booking"
      userName={patient.name}
      subtitle={`Patient · #${patient.id}`}
      searchPlaceholder="Search doctors, specializations, or clinics..."
    >
      <PageHeader
        title="Book an Appointment"
        description="Complete the six steps below to schedule your visit with a ClinicFlow specialist."
      />

      <div className="booking-progress" role="group" aria-label="Appointment booking steps">
        {steps.map((label, index) => (
          <button
            type="button"
            key={label}
            className={[
              'booking-progress__step',
              step === index ? 'is-current' : '',
              step > index ? 'is-complete' : '',
            ].filter(Boolean).join(' ')}
            onClick={() => {
              if (index < step) {
                setError('');
                setStep(index);
              }
            }}
            aria-current={step === index ? 'step' : undefined}
          >
            <span>{step > index ? '✓' : index + 1}</span>
            <small>{label}</small>
          </button>
        ))}
      </div>

      <div className="booking-layout">
        <Card className="booking-card">
          <span className="eyebrow">Step {step + 1} of 6</span>
          <h2>{stepTitles[step]}</h2>
          <p className="booking-card__intro">
            {[
              'Choose the medical department that best matches your visit needs.',
              'Review available clinicians and select who you would like to see.',
              'Choose an available date for your visit.',
              'Select an open appointment time.',
              'Confirm the patient details for this appointment.',
              'Review your appointment details before confirming.',
            ][step]}
          </p>

          {step === 0 && (
            <div className="specialty-grid">
              {specialties.map((item) => (
                <button
                  type="button"
                  key={item.name}
                  className={`specialty-card${specialty === item.name ? ' specialty-card--selected' : ''}`}
                  onClick={() => selectSpecialty(item.name)}
                  aria-pressed={specialty === item.name}
                >
                  <span className="specialty-card__icon">
                    <Icon name={item.icon} size={20} />
                  </span>
                  <strong>{item.name}</strong>
                  <small>{item.detail}</small>
                </button>
              ))}
            </div>
          )}

          {step === 1 && (
            <div className="doctor-selection">
              {availableDoctors.map((item) => (
                <button
                  type="button"
                  key={item.name}
                  className={`doctor-option${doctor.name === item.name ? ' doctor-option--selected' : ''}`}
                  onClick={() => setDoctor(item)}
                  aria-pressed={doctor.name === item.name}
                >
                  <span className="avatar avatar--large">{item.initials}</span>
                  <span className="doctor-option__copy">
                    <strong>{item.name}</strong>
                    <small>{item.specialty} · {item.experience} experience</small>
                    <small>Available: {item.days}</small>
                  </span>
                  <strong className="doctor-option__fee">{item.fee}</strong>
                </button>
              ))}
            </div>
          )}

          {step === 2 && (
            <div className="date-selection">
              <div className="calendar-heading">
                <strong>December 2026</strong>
              </div>
              <div className="date-grid">
                {dates.map((item) => (
                  <button
                    type="button"
                    key={item.date}
                    className={`date-option${date.date === item.date ? ' date-option--selected' : ''}`}
                    onClick={() => setDate(item)}
                    aria-pressed={date.date === item.date}
                  >
                    <small>{item.day}</small>
                    <strong>{item.date.split(' ')[1]}</strong>
                    <span>{item.date.split(' ')[0]}</span>
                  </button>
                ))}
              </div>
              <p className="field__hint">Only dates with available appointments are shown.</p>
            </div>
          )}

          {step === 3 && (
            <div className="time-selection">
              {timeSlots.map((slot) => (
                <button
                  type="button"
                  key={slot.time}
                  disabled={slot.booked}
                  className={`time-option${time === slot.time ? ' time-option--selected' : ''}`}
                  onClick={() => setTime(slot.time)}
                  aria-pressed={time === slot.time}
                >
                  {slot.time}
                  {slot.booked && <small>Booked</small>}
                </button>
              ))}
            </div>
          )}

          {step === 4 && (
            <div className="form-grid">
              <label className="field">
                <span className="field__label">Patient name</span>
                <input
                  className="field__input"
                  value={patientInfo.name}
                  onChange={(event) => updatePatientInfo('name', event.target.value)}
                  autoComplete="name"
                />
              </label>

              <div className="form-grid form-grid--two">
                <label className="field">
                  <span className="field__label">Age</span>
                  <input
                    className="field__input"
                    inputMode="numeric"
                    value={patientInfo.age}
                    onChange={(event) => updatePatientInfo('age', event.target.value)}
                  />
                </label>
                <label className="field">
                  <span className="field__label">Phone number</span>
                  <input
                    className="field__input"
                    type="tel"
                    autoComplete="tel"
                    value={patientInfo.phone}
                    onChange={(event) => updatePatientInfo('phone', event.target.value)}
                  />
                </label>
              </div>

              <label className="field">
                <span className="field__label">Reason for appointment</span>
                <textarea
                  className="field__input field__textarea"
                  rows="3"
                  value={patientInfo.reason}
                  onChange={(event) => updatePatientInfo('reason', event.target.value)}
                />
              </label>
            </div>
          )}

          {step === 5 && (
            <div className="confirmation-review">
              <ReviewRow label="Patient" value={`${patientInfo.name} · Age ${patientInfo.age}`} />
              <ReviewRow label="Specialization" value={specialty} />
              <ReviewRow label="Doctor" value={`${doctor.name}, MD`} />
              <ReviewRow label="Date & time" value={`${date.full} · ${time}`} />
              <ReviewRow label="Clinic" value="Harborview Family Clinic · Room 3B" />
              <ReviewRow label="Reason" value={patientInfo.reason} />
            </div>
          )}

          {error && <p className="form-alert form-alert--error" role="alert">{error}</p>}

          <div className="booking-actions">
            {step > 0 && (
              <Button variant="secondary" onClick={goBack}>
                Back
              </Button>
            )}
            <Button onClick={continueBooking}>
              {step === 5 ? 'Confirm Booking' : 'Continue'}
              <Icon name="arrow" size={16} />
            </Button>
          </div>
        </Card>

        <Card className="panel booking-summary">
          <div className="panel__heading">
            <h2>Booking Summary</h2>
            <span className="badge badge--success">Live</span>
          </div>
          <ReviewRow label="Specialization" value={specialty} />
          <ReviewRow label="Doctor" value={doctor.name} />
          <ReviewRow label="Date" value={date.date} />
          <ReviewRow label="Time Slot" value={time} />
          <div className="summary-total">
            <strong>Consultation Fee</strong>
            <strong>{doctor.fee}</strong>
          </div>
        </Card>
      </div>
    </DashboardLayout>
  );
}
