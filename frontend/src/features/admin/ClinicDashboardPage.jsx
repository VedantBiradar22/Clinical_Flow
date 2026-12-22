import { useLiveRevision } from '../../lib/useLiveRevision.js';
import '../../styles/admin.css';
import { useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';

const preview = {
  clinic: { name: 'Sunrise Family Clinic', city: 'Pune', status: 'active' },
  counts: { patients: 1640, doctors: 12, appointments_today: 38, waiting_now: 7, completed_today: 24, active_staff: 19 },
  appointments: [
    { id: 'a1', patient_name: 'Aarav Joshi', doctor_name: 'Dr. Sameer Kulkarni', appointment_time: '2026-12-09T04:30:00Z', status: 'in_consultation' },
    { id: 'a2', patient_name: 'Neha Patwardhan', doctor_name: 'Dr. Priya Gokhale', appointment_time: '2026-12-09T04:45:00Z', status: 'confirmed' },
    { id: 'a3', patient_name: 'Rohan Chitale', doctor_name: 'Dr. Sameer Kulkarni', appointment_time: '2026-12-09T05:00:00Z', status: 'waiting' },
    { id: 'a4', patient_name: 'Kavita Bhosale', doctor_name: 'Dr. Anil Deshpande', appointment_time: '2026-12-09T04:00:00Z', status: 'completed' },
  ],
  waiting_queue: [
    { queue_number: 104, patient_name: 'Rohan Chitale', doctor_name: 'Dr. Sameer Kulkarni', status: 'waiting', wait_minutes: 12 },
    { queue_number: 105, patient_name: 'Meera Sawant', doctor_name: 'Dr. Priya Gokhale', status: 'checked_in', wait_minutes: 6 },
    { queue_number: 106, patient_name: 'Vikram Kale', doctor_name: 'Dr. Anil Deshpande', status: 'checked_in', wait_minutes: 3 },
  ],
  activities: [],
};

const formatTime = (value) => new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date(value));
const statusLabel = (status) => status.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());

export default function ClinicDashboardPage() {
  const user = getAuthUser();
  const [data, setData] = useState(import.meta.env.DEV && !getAccessToken() ? preview : null);
  const [loading, setLoading] = useState(Boolean(getAccessToken()));
  const [error, setError] = useState('');
  const isPreview = import.meta.env.DEV && !getAccessToken();

  const liveRevision = useLiveRevision(!isPreview && user?.role === 'admin');

  useEffect(() => {
    if (!getAccessToken()) return undefined;
    const controller = new AbortController();
    apiRequest('/clinic/dashboard', { signal: controller.signal })
      .then((result) => { setData(result); setError(''); })
      .catch((reason) => { if (reason.name !== 'AbortError') setError(reason.message); })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [liveRevision]);

  if (user && user.role !== 'admin') return <main className="access-denied"><h1>Clinic administrator access required</h1><p>This overview contains clinic-wide operational data.</p><Button href={`?screen=${user.role === 'doctor' ? 'doctor-dashboard' : user.role === 'patient' ? 'patient-dashboard' : 'receptionist-dashboard'}`}>Return to your dashboard</Button></main>;

  const counts = data?.counts || {};
  return <DashboardLayout role="admin" active="clinic-dashboard" userName={user?.full_name || 'Dr. Aditi Kulkarni'} subtitle="Clinic Admin" searchPlaceholder="Search staff, patients, or queue…">
    <PageHeader title="Clinic Overview" description={`${data?.clinic?.name || 'Your clinic'} · Live daily operations and patient queue desk`} action={<Button href="?screen=appointment-management" icon={<Icon name="plus" size={16} />}>New Walk-In / Booking</Button>} />
    {isPreview && <p className="inline-notice" role="status">Preview data only · Sign in as a clinic admin to load this clinic’s records.</p>}
    {error && <div className="form-alert" role="alert">{error} <button className="text-button" onClick={() => window.location.reload()}>Retry</button></div>}
    {loading ? <div className="clinic-loading" role="status">Loading clinic overview…</div> : <>
      <Card className="clinic-identity-card">
        <div><small>Clinic Name</small><strong>{data?.clinic?.name || '—'}</strong></div>
        <div><small>Clinic ID</small><strong className="clinic-id">{data?.clinic?.registration_number || '—'}</strong></div>
        <div><small>City</small><strong>{data?.clinic?.city || '—'}</strong></div>
        <Badge tone={data?.clinic?.status === 'active' ? 'success' : 'warning'}>{statusLabel(data?.clinic?.status || 'unknown')}</Badge>
        <Button variant="outline" size="small" href="?screen=clinic-settings">Clinic Settings</Button>
      </Card>
      <div className="stat-grid clinic-stats-grid">
        <StatCard label="Patients" value={counts.patients ?? '—'} icon="users" />
        <StatCard label="Doctors" value={counts.doctors ?? '—'} icon="stethoscope" tone="blue" />
        <StatCard label="Today's Appointments" value={counts.appointments_today ?? '—'} icon="calendar" />
        <StatCard label="Waiting Now" value={counts.waiting_now ?? '—'} icon="clock" tone="orange" />
        <StatCard label="Completed Today" value={counts.completed_today ?? '—'} icon="check" tone="green" />
        <StatCard label="Active Staff" value={counts.active_staff ?? '—'} icon="user" tone="slate" />
      </div>
      <div className="clinic-dashboard-grid">
        <Card className="panel clinic-list-panel">
          <div className="panel__heading"><div><h2>Today's Appointments</h2><p>Appointment activity for your clinic</p></div><a className="table-link" href="?screen=appointment-management">View all</a></div>
          {data?.appointments?.length ? <div className="clinic-item-list">{data.appointments.map((item) => <article className="clinic-list-row" key={item.id}><div><strong>{item.patient_name}</strong><small>{item.doctor_name} · {formatTime(item.appointment_time)}</small></div><Badge tone={item.status === 'completed' ? 'success' : item.status === 'waiting' ? 'warning' : item.status === 'in_consultation' ? 'info' : 'neutral'}>{statusLabel(item.status)}</Badge></article>)}</div> : <div className="empty-state">No appointments scheduled for today.</div>}
        </Card>
        <Card className="panel clinic-list-panel">
          <div className="panel__heading"><div><h2>Waiting Queue</h2><p>Patients checked in or waiting</p></div><Badge tone="warning">{data?.waiting_queue?.length || 0} waiting</Badge></div>
          {data?.waiting_queue?.length ? <div className="clinic-item-list">{data.waiting_queue.map((item) => <article className="clinic-list-row" key={`${item.queue_number}-${item.patient_name}`}><div><strong>#{item.queue_number ?? '—'} · {item.patient_name}</strong><small>Wait: {item.wait_minutes} mins · {item.doctor_name}</small></div><Badge tone={item.status === 'waiting' ? 'warning' : item.status === 'in_consultation' ? 'info' : 'success'}>{statusLabel(item.status)}</Badge></article>)}</div> : <div className="empty-state">The clinic queue is clear.</div>}
        </Card>
        <Card className="panel clinic-list-panel">
          <div className="panel__heading"><div><h2>Recent Activity</h2><p>Latest clinic audit events</p></div><a className="table-link" href="?screen=audit-logs">Open audit logs</a></div>
          {data?.activities?.length ? <div className="clinic-item-list">{data.activities.slice(0, 5).map((item) => <article className="clinic-list-row" key={item.id}><div><strong>{item.action.replaceAll('.', ' ')}</strong><small>{item.actor_name || 'System'} · {item.resource_type} · {new Date(item.created_at).toLocaleString()}</small></div></article>)}</div> : <div className="empty-state">{isPreview ? 'Sample activity will appear when connected.' : 'No recent activity.'}</div>}
        </Card>
        <Card className="panel clinic-quick-links"><h2>Clinic workspace</h2><a href="?screen=staff-roles"><Icon name="users" size={17}/>Staff & Roles</a><a href="?screen=doctor-directory"><Icon name="stethoscope" size={17}/>Doctor Directory</a><a href="?screen=appointment-management"><Icon name="calendar" size={17}/>Appointment History</a><a href="?screen=clinic-settings"><Icon name="settings" size={17}/>Clinic Settings</a></Card>
      </div>
    </>}
  </DashboardLayout>;
}
