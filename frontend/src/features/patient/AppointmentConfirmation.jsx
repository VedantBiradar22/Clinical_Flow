import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { patient } from '../../data/demoData.js';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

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

  if (currentRole !== 'patient') return <main className="access-denied"><h1>Patient access required</h1><p>Appointment confirmations are available to the patient who booked the visit.</p><Button href={`?screen=${currentRole === 'doctor' ? 'doctor-dashboard' : currentRole === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;
  if (!demoMode) return <DashboardLayout role="patient" active="booking" userName={authUser?.full_name || 'Patient'} subtitle="Patient Account"><div className="confirmation-page"><Card className="confirmation-card"><h1>Appointment Confirmation</h1><p className="confirmation-card__intro">A confirmation will appear here after the clinic booking API creates your appointment.</p><div className="confirmation-actions"><Button href="?screen=patient-dashboard#appointments">View My Appointments</Button><Button href="?screen=patient-dashboard" variant="secondary">Return to Dashboard</Button></div></Card></div></DashboardLayout>;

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
