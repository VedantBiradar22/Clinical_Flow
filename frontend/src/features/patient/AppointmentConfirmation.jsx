import '../../styles/patient.css';
import { useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { patient } from '../../data/demoData.js';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';
import { apiRequest } from '../../lib/apiClient.js';

const appointment = {
  reference: '#CF-APT-8492',
  doctor: 'Dr. Maya Patel, MD',
  specialty: 'General Physician',
  dateTime: 'Dec 8, 2026 · 10:30 AM',
  clinic: 'Harborview Family Clinic · 420 Cedar Ave, Suite 200 · Exam Room 3B',
  phone: '(555) 234-8910',
};

function Detail({ label, children, wide = false }) {
  return (
    <div className={wide ? 'confirmation-details__wide' : undefined}>
      <small>{label}</small>
      <strong>{children}</strong>
    </div>
  );
}

export default function AppointmentConfirmation() {
  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const appointmentId = new URLSearchParams(window.location.search).get('appointmentId');
  const [appointment, setAppointment] = useState(null);
  const [loading, setLoading] = useState(!demoMode && Boolean(appointmentId));
  const [error, setError] = useState('');

  useEffect(() => {
    if (demoMode || !appointmentId) return undefined;
    const controller = new AbortController();
    apiRequest('/appointments/me', { signal: controller.signal })
      .then((appointments) => {
        const found = appointments.find((item) => item.id === appointmentId);
        if (found) setAppointment(found);
      })
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setError(loadError.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [appointmentId, demoMode]);

  if (currentRole !== 'patient') return <main className="access-denied"><h1>Patient access required</h1><p>Appointment confirmations are available to the patient who booked the visit.</p><Button href={`?screen=${currentRole === 'doctor' ? 'doctor-dashboard' : currentRole === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;
  if (!demoMode) {
    const content = loading ? (
      <Card className="confirmation-card"><h1>Loading your appointment</h1><p className="confirmation-card__intro">Checking the booking with your clinic…</p></Card>
    ) : error ? (
      <Card className="confirmation-card" role="alert"><h1>We couldn’t load this appointment</h1><p className="confirmation-card__intro">{error}</p><div className="confirmation-actions"><Button onClick={() => window.location.reload()}>Try again</Button><Button href="?screen=patient-dashboard" variant="secondary">Return to my account</Button></div></Card>
    ) : appointment ? (
      <Card className="confirmation-card">
        <span className="confirmation-success" aria-hidden="true"><Icon name="check" size={30} /></span>
        <h1>Appointment Confirmed</h1>
        <p className="confirmation-card__intro">Your clinic has confirmed this appointment. You can review it in your account at any time.</p>
        <div className="confirmation-tags"><span className="badge badge--neutral">Reference ID: {appointment.reference_code}</span><StatusBadge status={appointment.status} /></div>
        <div className="confirmation-details">
          <Detail label="Patient Name">{authUser?.full_name || 'Patient'}</Detail>
          <Detail label="Clinician">{appointment.doctor_name}</Detail>
          <Detail label="Specialization"><span className="text-primary">{appointment.specialization}</span></Detail>
          <Detail label="Appointment Date & Time">{new Date(appointment.appointment_at_utc).toLocaleString('en-IN', { dateStyle: 'full', timeStyle: 'short' })}</Detail>
          <Detail label="Duration">{appointment.duration_minutes} minutes</Detail>
          <Detail label="Consultation Fee">{new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(appointment.consultation_fee))}</Detail>
          {appointment.queue_number && <Detail label="Queue Number">{appointment.queue_number}</Detail>}
          {appointment.reason && <Detail label="Reason for visit" wide>{appointment.reason}</Detail>}
        </div>
        <div className="arrival-note" role="note"><Icon name="clock" size={19} /><span>Please arrive 15 minutes before your appointment. Contact the clinic directly if you need to change your booking.</span></div>
        <div className="confirmation-actions"><Button href="?screen=patient-dashboard">View My Appointments</Button><Button href="?screen=booking" variant="secondary">Book Another Visit</Button></div>
      </Card>
    ) : (
      <Card className="confirmation-card"><h1>Appointment not found</h1><p className="confirmation-card__intro">We couldn’t find a matching booking in your account. Start a new booking or check your appointments.</p><div className="confirmation-actions"><Button href="?screen=booking">Book an Appointment</Button><Button href="?screen=patient-dashboard" variant="secondary">View My Appointments</Button></div></Card>
    );

    return <DashboardLayout role="patient" active="booking" userName={authUser?.full_name || 'Patient'} subtitle="Patient Account"><div className="confirmation-page">{content}</div></DashboardLayout>;
  }

  return (
    <DashboardLayout
      role="patient"
      active="booking"
      userName={patient.name}
      subtitle={`Patient · #${patient.id}`}
    >
      <div className="confirmation-page">
        <Card className="confirmation-card">
          <span className="confirmation-success" aria-hidden="true">
            <Icon name="check" size={30} />
          </span>

          <h1>Appointment Confirmed!</h1>
          <p className="confirmation-card__intro">
            Your visit has been scheduled and added to the clinic queue.
          </p>

          <div className="confirmation-tags">
            <span className="badge badge--neutral">
              Reference ID: {appointment.reference}
            </span>
            <StatusBadge status="Confirmed" />
          </div>

          <div className="confirmation-details">
            <Detail label="Patient Name">{patient.name}</Detail>
            <Detail label="Doctor Name">{appointment.doctor}</Detail>
            <Detail label="Specialization">
              <span className="text-primary">{appointment.specialty}</span>
            </Detail>
            <Detail label="Appointment Date & Time">{appointment.dateTime}</Detail>
            <Detail label="Clinic Information" wide>
              {appointment.clinic}
              <br />
              Front Desk: {appointment.phone}
            </Detail>
          </div>

          <div className="arrival-note" role="note">
            <Icon name="clock" size={19} />
            <span>
              Please arrive 15 minutes before your appointment and bring a valid
              photo ID and insurance card.
            </span>
          </div>

          <div className="confirmation-actions">
            <Button
              href="?screen=patient-dashboard#appointments"
              icon={<Icon name="calendar" size={16} />}
            >
              View My Appointments
            </Button>
            <Button href="?screen=patient-dashboard" variant="secondary">
              Return to Dashboard
            </Button>
          </div>
        </Card>
      </div>
    </DashboardLayout>
  );
}
