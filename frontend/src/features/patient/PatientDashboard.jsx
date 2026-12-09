import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import DataTable from '../../components/ui/DataTable.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { patient } from '../../data/demoData.js';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const history = [
  {
    id: 'apt-4821',
    date: 'Dec 8, 2026 · 10:30 AM',
    doctor: 'Dr. Ananya Rao',
    department: 'Cardiology',
    status: 'Confirmed',
    summary: 'Upcoming',
  },
  {
    id: 'apt-4820',
    date: 'Dec 6, 2026 · 11:15 AM',
    doctor: 'Dr. Sarah Chen',
    department: 'General Medicine',
    status: 'Waiting',
    summary: 'Queue #B-04',
  },
  {
    id: 'apt-4819',
    date: 'Nov 18, 2026 · 09:00 AM',
    doctor: 'Dr. Maya Patel',
    department: 'Primary Care',
    status: 'Completed',
    summary: 'AI Summary',
  },
  {
    id: 'apt-4818',
    date: 'Oct 29, 2026 · 02:30 PM',
    doctor: 'Dr. David Kim',
    department: 'Dermatology',
    status: 'Cancelled',
    summary: '—',
  },
];

function Notification({ icon, title, body, time }) {
  return (
    <div className="notification-row">
      <span className="notification-row__icon">
        <Icon name={icon} size={16} />
      </span>
      <div>
        <strong>{title}</strong>
        <p>{body}</p>
        <small>{time}</small>
      </div>
    </div>
  );
}

export default function PatientDashboard() {
  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();

  if (currentRole !== 'patient') return <main className="access-denied"><h1>Patient access required</h1><p>This dashboard displays the signed-in patient's own clinic data.</p><Button href={`?screen=${currentRole === 'admin' ? 'admin-dashboard' : currentRole === 'doctor' ? 'doctor-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;

  if (!demoMode) {
    return <DashboardLayout role="patient" active="patient-dashboard" userName={authUser?.full_name || 'Patient'} subtitle="Patient Account" searchPlaceholder="Search appointments or visit notes...">
      <PageHeader title={`Good Morning, ${(authUser?.full_name || 'there').split(' ')[0]}.`} description="Your clinic-specific appointments and care information will appear here." action={<Button href="?screen=booking" icon={<Icon name="calendar" size={17} />}>Book New Appointment</Button>} />
      <p className="inline-notice" role="status">Authenticated clinic data is loaded only from your account and clinic. Live patient APIs will be connected during database integration; shared demo records are hidden.</p>
      <div className="stat-grid stat-grid--three"><StatCard label="Upcoming Appointments" value="—" detail="Waiting for clinic data" icon="calendar" /><StatCard label="Completed Visits" value="—" detail="Waiting for clinic data" icon="check" /><StatCard label="Visit Summaries" value="—" detail="Shared after clinician review" icon="sparkle" /></div>
      <Card className="panel empty-state"><strong>Your clinic dashboard is ready</strong>Appointment, queue, and medical history records will be requested from the server using your authenticated account.</Card>
    </DashboardLayout>;
  }

  const rows = history.map((item) => ({
    id: item.id,
    cells: [
      <strong>{item.date}</strong>,
      item.doctor,
      item.department,
      <StatusBadge status={item.status} />,
      item.summary,
    ],
  }));

  return (
    <DashboardLayout
      role="patient"
      active="patient-dashboard"
      userName={patient.name}
      subtitle={`Patient · #${patient.id}`}
      searchPlaceholder="Search appointments, doctors, or visit notes..."
    >
      <PageHeader
        title={`Good Morning, ${patient.name.split(' ')[0]}.`}
        description="Here is your upcoming care schedule and clinic updates."
        action={(
          <Button href="?screen=booking" icon={<Icon name="calendar" size={17} />}>
            Book New Appointment
          </Button>
        )}
      />

      <div className="stat-grid stat-grid--three">
        <StatCard label="Upcoming Appointments" value="2" detail="Next: Dec 8 at 10:30 AM" icon="calendar" />
        <StatCard label="Completed Visits" value="14" detail="In the last 12 months" icon="check" />
        <StatCard label="AI Visit Summaries" value="11" detail="Available after clinician review" icon="sparkle" />
      </div>

      <div className="content-grid patient-dashboard-grid">
        <div className="section-stack">
          <Card className="panel upcoming-card">
            <span className="eyebrow">Upcoming Appointment</span>
            <h2>Cardiology Follow-up</h2>

            <div className="appointment-meta">
              <span><Icon name="calendar" size={16} /> Tuesday, Dec 8, 2026</span>
              <span><Icon name="clock" size={16} /> 10:30 AM (30 mins)</span>
              <span><Icon name="user" size={16} /> Harborview Clinic · Room 3B</span>
            </div>

            <StatusBadge status="Confirmed" />

            <div className="doctor-inline">
              <span className="avatar">AR</span>
              <div>
                <strong>Dr. Ananya Rao, MD</strong>
                <small>Interventional Cardiology · 12 years experience</small>
              </div>
              <div className="doctor-inline__actions">
                <Button href="?screen=booking" size="small" variant="secondary">Reschedule</Button>
                <Button href="?screen=confirmation" size="small">Pre-visit Check-in</Button>
              </div>
            </div>
          </Card>

          <section className="section-stack" id="appointments">
            <div className="section-subhead">
              <h2>Recent Appointment History</h2>
              <a href="?screen=patient-medical-history">View all history</a>
            </div>
            <Card className="table-panel">
              <DataTable
                caption="Recent appointment history"
                columns={['Date & Time', 'Doctor', 'Department', 'Status', 'Summary']}
                rows={rows}
              />
            </Card>
          </section>
        </div>

        <aside className="section-stack">
          <Card className="panel profile-mini" id="profile">
            <div className="profile-mini__head">
              <span className="avatar avatar--large">RS</span>
              <div>
                <strong>{patient.name}</strong>
                <small>ID #{patient.id} · Age {patient.age} · Blood {patient.bloodType}</small>
              </div>
            </div>

            <div className="profile-mini__details">
              <div><small>Allergies</small><strong>{patient.allergies}</strong></div>
              <div><small>Insurance</small><strong>BlueCross PPO</strong></div>
            </div>

            <small className="muted">Contact Phone</small>
            <p>{patient.phone}</p>
          </Card>

          <Card className="panel care-team">
            <div className="panel__heading">
              <h2>Your Care Team</h2>
              <a href="?screen=booking">Primary Care</a>
            </div>
            <div className="doctor-inline">
              <span className="avatar">MP</span>
              <div>
                <strong>Dr. Maya Patel, MD</strong>
                <small>Family Medicine · Harborview Clinic</small>
              </div>
            </div>
            <div className="care-team__slot">
              <span>Next available slot</span>
              <strong>Tomorrow, 09:00 AM</strong>
            </div>
          </Card>

          <Card className="panel notification-card">
            <div className="panel__heading">
              <h2>Notifications</h2>
              <span className="badge badge--success">3 new</span>
            </div>
            <Notification
              icon="sparkle"
              title="AI Visit Summary Ready"
              body="Your clinician approved a recent visit summary."
              time="2 hours ago"
            />
            <Notification
              icon="clock"
              title="Queue Update: #B-04"
              body="Your estimated wait is 10 minutes."
              time="Today, 11:02 AM"
            />
            <Notification
              icon="calendar"
              title="Appointment Confirmed"
              body="Cardiology follow-up on Dec 8 at 10:30 AM."
              time="Yesterday"
            />
          </Card>
        </aside>
      </div>
    </DashboardLayout>
  );
}
