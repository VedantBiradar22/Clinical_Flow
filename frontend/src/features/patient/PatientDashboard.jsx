import { useLiveRevision } from '../../lib/useLiveRevision.js';
import '../../styles/patient.css';
import { useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import DataTable from '../../components/ui/DataTable.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { patient } from '../../data/demoData.js';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';
import { canChangeAppointment } from '../../lib/appointmentChanges.js';
import AppointmentChangeDialog from './AppointmentChangeDialog.jsx';

const history = [
  { id: 'apt-4821', date: 'Dec 8, 2026 · 10:30 AM', doctor: 'Dr. Ananya Rao', department: 'Cardiology', status: 'Confirmed', summary: 'Upcoming' },
  { id: 'apt-4820', date: 'Dec 6, 2026 · 11:15 AM', doctor: 'Dr. Sarah Chen', department: 'General Medicine', status: 'Waiting', summary: 'Queue #B-04' },
  { id: 'apt-4819', date: 'Nov 18, 2026 · 09:00 AM', doctor: 'Dr. Maya Patel', department: 'Primary Care', status: 'Completed', summary: 'AI Summary' },
  { id: 'apt-4818', date: 'Oct 29, 2026 · 02:30 PM', doctor: 'Dr. David Kim', department: 'Dermatology', status: 'Cancelled', summary: '—' },
];

const formatDateTime = (value, timeZone) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Date unavailable';
  return new Intl.DateTimeFormat('en-IN', {
    weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
    hour: 'numeric', minute: '2-digit', ...(timeZone ? { timeZone } : {}),
  }).format(date);
};

const displayStatus = (value = '') => value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());

export default function PatientDashboard() {
  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const [dashboard, setDashboard] = useState(null);
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(!demoMode);
  const [error, setError] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);
  const liveRevision = useLiveRevision(!demoMode && currentRole === 'patient');

  const [change, setChange] = useState(null);
  const [notice, setNotice] = useState('');

  function handleAppointmentUpdated(updated, mode) {
    setAppointments((items) => items.map((item) => item.id === updated.id ? updated : item));
    setChange(null);
    setNotice(mode === 'cancel' ? 'Appointment cancelled.' : 'Appointment rescheduled.');
    setRefreshKey((key) => key + 1);
  }

  useEffect(() => {
    if (demoMode || !getAccessToken()) return undefined;
    const controller = new AbortController();
    if (!dashboard) setLoading(true);
    setError('');
    Promise.all([
      apiRequest('/patient/dashboard', { signal: controller.signal }),
      apiRequest('/appointments/me', { signal: controller.signal }),
    ])
      .then(([summary, items]) => {
        setDashboard(summary);
        setAppointments(Array.isArray(items) ? items : []);
      })
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setError(loadError.message || 'We could not load your appointments.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [demoMode, refreshKey, liveRevision]);

  if (currentRole !== 'patient') return <main className="access-denied"><h1>Patient access required</h1><p>This dashboard displays the signed-in patient's own clinic data.</p><Button href={`?screen=${currentRole === 'admin' ? 'admin-dashboard' : currentRole === 'doctor' ? 'doctor-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;

  if (!demoMode) {
    const profile = dashboard?.profile;
    const upcomingCount = dashboard?.stats?.upcoming_appointments ?? 0;
    const completedCount = dashboard?.stats?.completed_visits_last_12_months ?? 0;
    const nextAppointment = dashboard?.next_appointment;
    const rows = appointments.map((item) => ({
      id: item.id,
      cells: [
        <strong key={`${item.id}-date`}>{formatDateTime(item.appointment_at_utc, item.clinic_timezone)}</strong>,
        item.doctor_name,
        item.specialization,
        <StatusBadge key={`${item.id}-status`} status={displayStatus(item.status)} />,
        item.reference_code,
        canChangeAppointment(item) ? <div className="appointment-change-actions" key={`${item.id}-actions`}>
          <button type="button" className="text-button" onClick={() => { setNotice(''); setChange({ item, mode: 'reschedule' }); }}>Reschedule</button>
          <button type="button" className="text-button appointment-cancel-link" onClick={() => { setNotice(''); setChange({ item, mode: 'cancel' }); }}>Cancel</button>
        </div> : '—',
      ],
    }));

    return <DashboardLayout role="patient" active="patient-dashboard" userName={profile?.full_name || authUser?.full_name || 'Patient'} subtitle="Patient Account" searchPlaceholder="Search appointments or visit notes..." navCounts={{ 'My Appointments': appointments.length }}>
      <PageHeader title={`Good Morning, ${((profile?.full_name || authUser?.full_name || 'there').split(' ')[0])}.`} description="Your clinic appointments and care information." action={<Button href="?screen=booking" icon={<Icon name="calendar" size={17} />}>Book New Appointment</Button>} />
      {error && <div className="form-alert form-alert--error" role="alert">{error} <button className="text-button" type="button" onClick={() => setRefreshKey((key) => key + 1)}>Try again</button></div>}
      {notice && <p className="inline-notice" role="status">{notice}</p>}
      {loading ? <Card className="panel clinic-loading" role="status">Loading your appointments and care information…</Card> : <>
        <div className="stat-grid stat-grid--three">
          <StatCard label="Upcoming Appointments" value={upcomingCount} detail="Scheduled with your clinic" icon="calendar" />
          <StatCard label="Completed Visits" value={completedCount} detail="In the last 12 months" icon="check" />
          <StatCard label="Appointments on Record" value={appointments.length} detail="All appointment statuses" icon="note" />
        </div>
        {nextAppointment && <Card className="panel upcoming-card">
          <span className="eyebrow">Next Appointment</span>
          <h2>{nextAppointment.specialization}</h2>
          <div className="appointment-meta">
            <span><Icon name="calendar" size={16} />{formatDateTime(nextAppointment.appointment_at_utc, appointments.find((item) => item.id === nextAppointment.id)?.clinic_timezone)}</span>
            <span><Icon name="user" size={16} />{nextAppointment.doctor_name}</span>
            <span>Reference: {nextAppointment.reference_code}</span>
          </div>
          <StatusBadge status={displayStatus(nextAppointment.status)} />
        </Card>}
        <section className="section-stack" id="appointments">
          <div className="section-subhead"><h2>My Appointments</h2><a href="?screen=patient-medical-history">View medical history</a></div>
          {appointments.length ? <Card className="table-panel"><DataTable caption="Your appointments" columns={['Date & Time', 'Clinician', 'Specialization', 'Status', 'Reference', 'Actions']} rows={rows} /></Card> : <Card className="panel empty-state"><strong>No appointments yet</strong>Your confirmed bookings will appear here. Book a visit with a clinician at your clinic to get started.<div><Button href="?screen=booking">Book an Appointment</Button></div></Card>}
        </section>
        <Card className="panel profile-mini" id="profile">
          <div className="panel__heading"><h2>Your Account</h2><a href="?screen=profile-settings">Manage profile</a></div>
          <p>{profile?.email || authUser?.email || 'Email unavailable'}</p>
          {profile?.phone_number && <p>{profile.phone_number}</p>}
        </Card>
      </>}
      {change && <AppointmentChangeDialog appointment={change.item} mode={change.mode}
        onClose={() => setChange(null)} onUpdated={handleAppointmentUpdated} />}
    </DashboardLayout>;
  }

  const rows = history.map((item) => ({
    id: item.id,
    cells: [<strong>{item.date}</strong>, item.doctor, item.department, <StatusBadge status={item.status} />, item.summary],
  }));

  return <DashboardLayout role="patient" active="patient-dashboard" userName={patient.name} subtitle={`Patient · #${patient.id}`} searchPlaceholder="Search appointments, doctors, or visit notes...">
    <PageHeader title={`Good Morning, ${patient.name.split(' ')[0]}.`} description="Here is your sample care schedule and clinic updates." action={<Button href="?screen=booking" icon={<Icon name="calendar" size={17} />}>Book New Appointment</Button>} />
    <p className="inline-notice" role="status">Sample preview data · Sign in with a patient account to see your clinic appointments.</p>
    <div className="stat-grid stat-grid--three"><StatCard label="Upcoming Appointments" value="2" detail="Sample preview" icon="calendar" /><StatCard label="Completed Visits" value="14" detail="Sample preview" icon="check" /><StatCard label="AI Visit Summaries" value="11" detail="Sample preview" icon="sparkle" /></div>
    <section className="section-stack" id="appointments"><div className="section-subhead"><h2>Sample Appointment History</h2><a href="?screen=patient-medical-history">View sample history</a></div><Card className="table-panel"><DataTable caption="Sample appointment history" columns={['Date & Time', 'Doctor', 'Department', 'Status', 'Summary']} rows={rows} /></Card></section>
  </DashboardLayout>;
}
