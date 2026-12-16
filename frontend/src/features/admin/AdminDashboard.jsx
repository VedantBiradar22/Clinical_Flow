import '../../styles/admin.css';
import { useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import DataTable from '../../components/ui/DataTable.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import Modal from '../../components/ui/Modal.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { appointments } from '../../data/demoData.js';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const doctors = [
  {
    initials: 'VS',
    name: 'Dr. Vikram Sharma',
    specialty: 'General Medicine',
    visits: 142,
    wait: '14m',
    rating: '4.9',
    utilization: 92,
    color: 'teal',
  },
  {
    initials: 'MI',
    name: 'Dr. Meera Iyer',
    specialty: 'Cardiology',
    visits: 118,
    wait: '18m',
    rating: '4.8',
    utilization: 86,
    color: 'blue',
  },
  {
    initials: 'RV',
    name: 'Dr. Rohan Verma',
    specialty: 'Orthopedics',
    visits: 104,
    wait: '16m',
    rating: '4.8',
    utilization: 79,
    color: 'green',
  },
  {
    initials: 'KR',
    name: 'Dr. Kavita Rao',
    specialty: 'Dermatology',
    visits: 96,
    wait: '12m',
    rating: '4.7',
    utilization: 74,
    color: 'orange',
  },
];

const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

const appointmentTrends = {
  this: [168, 194, 212, 186, 224, 178, 122],
  last: [151, 173, 187, 198, 205, 164, 130],
};

const appointmentStatuses = import.meta.env.DEV
  ? [...new Set(appointments.map((appointment) => appointment.status))]
  : [];

export default function AdminDashboard() {
  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const [week, setWeek] = useState('this');
  const [statusFilter, setStatusFilter] = useState('all');
  const [modal, setModal] = useState('');
  const [notice, setNotice] = useState('');
  const [liveData, setLiveData] = useState(null);
  const [liveLoading, setLiveLoading] = useState(!demoMode);
  const [liveError, setLiveError] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    if (demoMode || !getAccessToken()) return undefined;
    const controller = new AbortController();
    setLiveLoading(true);
    setLiveError('');
    apiRequest('/clinic/dashboard', { signal: controller.signal })
      .then(setLiveData)
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setLiveError(loadError.message || 'Clinic analytics could not be loaded.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLiveLoading(false);
      });
    return () => controller.abort();
  }, [demoMode, refreshKey]);

  const trendValues = appointmentTrends[week];
  const weeklyTotal = trendValues.reduce((total, value) => total + value, 0);
  const peakIndex = trendValues.indexOf(Math.max(...trendValues));

  const filteredAppointments = appointments.filter(
    (appointment) =>
      statusFilter === 'all' || appointment.status === statusFilter
  );

  const rows = filteredAppointments.map((appointment) => ({
    id: appointment.id,
    cells: [
      appointment.id,
      <strong key={`${appointment.id}-patient`}>{appointment.patient}</strong>,
      appointment.doctor,
      appointment.datetime,
      <StatusBadge key={`${appointment.id}-status`} status={appointment.status} />,
      <a
        className="table-link"
        href="?screen=patient-record"
        key={`${appointment.id}-view`}
      >
        View
      </a>,
    ],
  }));

  function submitAdminForm(event) {
    event.preventDefault();

    const itemType = modal === 'doctor' ? 'Doctor' : 'Receptionist';
    setModal('');
    setNotice(
      `${itemType} form submitted in demo mode. No account or record was created.`
    );
  }

  if (currentRole !== 'admin') return <main className="access-denied"><h1>Administrator access required</h1><p>Clinic-wide metrics and staff administration are restricted to clinic administrators.</p><Button href={`?screen=${currentRole === 'patient' ? 'patient-dashboard' : currentRole === 'doctor' ? 'doctor-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;

  if (!demoMode) {
    const counts = liveData?.counts || {};
    const todayRows = (liveData?.appointments || []).map((item) => ({
      id: item.id,
      cells: [<strong key={`${item.id}-patient`}>{item.patient_name}</strong>, item.doctor_name, new Date(item.appointment_time).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }), <StatusBadge key={`${item.id}-status`} status={item.status.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())} />],
    }));
    return <DashboardLayout role="admin" active="admin-dashboard" userName={authUser?.full_name || 'Clinic Admin'} subtitle="Clinic Admin" searchPlaceholder="Search your clinic's staff or appointments...">
      <PageHeader title="Clinic Analytics" description={`${liveData?.clinic?.name || 'Your clinic'} · Live clinic-scoped counts for today.`} action={<Button variant="secondary" onClick={() => setRefreshKey((key) => key + 1)} disabled={liveLoading}><Icon name="history" size={16} />{liveLoading ? 'Refreshing…' : 'Refresh'}</Button>} />
      {liveError && <div className="form-alert form-alert--error" role="alert">{liveError} <button className="text-button" type="button" onClick={() => setRefreshKey((key) => key + 1)}>Try again</button></div>}
      <div className="stat-grid" id="reports"><StatCard label="Patients" value={liveLoading ? '…' : counts.patients ?? 0} detail="Registered with this clinic" icon="users" /><StatCard label="Doctors" value={liveLoading ? '…' : counts.doctors ?? 0} detail="Active clinician profiles" icon="stethoscope" tone="blue" /><StatCard label="Active Staff" value={liveLoading ? '…' : counts.active_staff ?? 0} detail="Clinic accounts" icon="user" tone="slate" /><StatCard label="Appointments Today" value={liveLoading ? '…' : counts.appointments_today ?? 0} detail="Clinic local date" icon="calendar" tone="green" /></div>
      <div className="clinic-dashboard-grid">
        <Card className="panel clinic-list-panel"><div className="panel__heading"><div><h2>Today’s Appointments</h2><p>Clinic appointment schedule</p></div><a className="table-link" href="?screen=appointment-management">View appointment history</a></div>{liveLoading ? <div className="empty-state" role="status">Loading clinic appointments…</div> : todayRows.length ? <DataTable caption="Today's clinic appointments" columns={['Patient', 'Doctor', 'Time', 'Status']} rows={todayRows} /> : <div className="empty-state"><strong>No appointments today</strong>New bookings will appear here.</div>}</Card>
        <Card className="panel clinic-list-panel"><div className="panel__heading"><div><h2>Current Queue</h2><p>Patients checked in, waiting, or in consultation</p></div><Badge tone="warning">{liveData?.waiting_queue?.length || 0} in queue</Badge></div>{liveLoading ? <div className="empty-state" role="status">Loading queue…</div> : liveData?.waiting_queue?.length ? <div className="clinic-item-list">{liveData.waiting_queue.map((item) => <article className="clinic-list-row" key={`${item.queue_number}-${item.patient_name}`}><div><strong>#{item.queue_number ?? '—'} · {item.patient_name}</strong><small>{item.doctor_name} · {new Date(item.appointment_time).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })}</small></div><StatusBadge status={item.status.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())} /></article>)}</div> : <div className="empty-state">The clinic queue is clear.</div>}</Card>
      </div>
      <Card className="panel clinic-quick-links"><h2>Clinic administration</h2><a href="?screen=clinic-dashboard"><Icon name="menuGrid" size={17}/>Operational overview</a><a href="?screen=doctor-directory"><Icon name="stethoscope" size={17}/>Doctor directory</a><a href="?screen=staff-roles"><Icon name="users" size={17}/>Staff and invitations</a><a href="?screen=audit-logs"><Icon name="history" size={17}/>Audit history</a></Card>
    </DashboardLayout>;
  }

  return (
    <DashboardLayout
      role="admin"
      active="admin-dashboard"
      userName="Anita Rao"
      subtitle="Clinic Admin"
      searchPlaceholder="Search doctors, patients, or appointments..."
    >
      <PageHeader
        title="Administrator Dashboard"
        description="Platform-wide clinic operations, staffing capacity, and appointment analytics · Dec 6, 2026"
        action={
          <div className="admin-actions">
            <Button
              size="small"
              onClick={() => setModal('doctor')}
              icon={<Icon name="plus" size={15} />}
            >
              Add Doctor
            </Button>
            <Button
              size="small"
              variant="secondary"
              onClick={() => setModal('receptionist')}
              icon={<Icon name="plus" size={15} />}
            >
              Add Receptionist
            </Button>
            <Button
              size="small"
              variant="outline"
              href="?screen=patient-directory"
            >
              Manage Patients
            </Button>
            <Button
              size="small"
              variant="outline"
              href="?screen=appointment-management"
            >
              Manage Appointments
            </Button>
          </div>
        }
      />

      {notice && (
        <p className="inline-notice" role="status" aria-live="polite">
          {notice}
        </p>
      )}

      <div className="stat-grid">
        <StatCard
          label="Total Patients"
          value="2,486"
          detail="+124 this month"
          icon="users"
        />
        <StatCard
          label="Total Doctors"
          value="18"
          detail="15 active today"
          icon="stethoscope"
          tone="blue"
        />
        <StatCard
          label="Total Staff"
          value="24"
          detail="9 receptionists"
          icon="user"
          tone="slate"
        />
        <StatCard
          label="Total Appointments"
          value="1,284"
          detail="+11.4% vs Nov"
          icon="calendar"
          tone="green"
        />
      </div>

      <div className="admin-chart-grid" id="reports">
        <Card className="panel appointment-stats-card">
          <div className="panel__heading">
            <div>
              <h2>Appointment Statistics</h2>
              <p>Status breakdown for 1,284 visits</p>
            </div>
            <Badge tone="success">Dec 2026</Badge>
          </div>

          <div className="donut-layout">
            <div
              className="donut-chart"
              role="img"
              aria-label="69.5 percent of appointments completed"
            >
              <div>
                <strong>69.5%</strong>
                <small>Completed</small>
              </div>
            </div>

            <ul className="chart-legend">
              <li>
                <span className="legend-dot legend-dot--teal" />
                Completed <strong>892</strong>
              </li>
              <li>
                <span className="legend-dot legend-dot--blue" />
                Confirmed <strong>248</strong>
              </li>
              <li>
                <span className="legend-dot legend-dot--orange" />
                Waiting / Queue <strong>86</strong>
              </li>
              <li>
                <span className="legend-dot legend-dot--red" />
                Cancelled <strong>58</strong>
              </li>
            </ul>
          </div>

          <div className="chart-footnotes">
            <span>No-show rate: <strong>3.1%</strong></span>
            <span>Avg wait time: <strong>11 mins</strong></span>
          </div>
        </Card>

        <Card className="panel trend-card">
          <div className="panel__heading">
            <div>
              <h2>Weekly Appointment Trends</h2>
              <p>Daily completed and scheduled visits across departments</p>
            </div>
          </div>

          <div className="chart-tabs" aria-label="Choose appointment week">
            <button
              type="button"
              className={week === 'this' ? 'is-selected' : ''}
              aria-pressed={week === 'this'}
              onClick={() => setWeek('this')}
            >
              This Week
            </button>
            <button
              type="button"
              className={week === 'last' ? 'is-selected' : ''}
              aria-pressed={week === 'last'}
              onClick={() => setWeek('last')}
            >
              Last Week
            </button>
          </div>

          <div className="bar-chart">
            {trendValues.map((value, index) => (
              <div
                className={`bar-chart__item${
                  index === peakIndex ? ' is-highlighted' : ''
                }`}
                key={days[index]}
              >
                <strong>{value}</strong>
                <span style={{ height: `${(value / 240) * 100}%` }} />
                <small>{days[index]}</small>
              </div>
            ))}
          </div>

          <div className="chart-footnotes">
            <span>
              Weekly total: <strong>{weeklyTotal.toLocaleString()} visits</strong>
            </span>
            <span>
              Daily average: <strong>{Math.round(weeklyTotal / 7)} / day</strong>
            </span>
          </div>
        </Card>
      </div>

      <Card className="panel performance-panel" id="doctors">
        <div className="panel__heading">
          <div>
            <h2>Doctor Performance Overview</h2>
            <p>Monthly consultations, schedule utilization, and patient ratings</p>
          </div>
          <Button
            variant="quiet"
            size="small"
            onClick={() => setModal('doctor')}
          >
            Add Doctor
          </Button>
        </div>

        <div className="doctor-performance-grid">
          {doctors.map((doctor) => (
            <article
              className="doctor-performance-card"
              key={doctor.initials}
            >
              <div className="doctor-performance-card__top">
                <span className={`avatar avatar--${doctor.color}`}>
                  {doctor.initials}
                </span>
                <div>
                  <strong>{doctor.name}</strong>
                  <small>{doctor.specialty}</small>
                </div>
              </div>

              <div className="doctor-performance-card__metrics">
                <strong>{doctor.visits} visits</strong>
                <span>
                  Avg {doctor.wait} · {doctor.rating} ★
                </span>
              </div>

              <div
                className="utilization-track"
                role="meter"
                aria-label={`${doctor.name} schedule utilization`}
                aria-valuemin="0"
                aria-valuemax="100"
                aria-valuenow={doctor.utilization}
              >
                <span style={{ width: `${doctor.utilization}%` }} />
              </div>

              <small>{doctor.utilization}% utilization</small>
            </article>
          ))}
        </div>
      </Card>

      <Card className="table-panel admin-appointments-panel">
        <div className="table-panel__head">
          <div>
            <h2>Recent Appointments</h2>
            <p>Latest bookings and consultation statuses</p>
          </div>

          <label className="sr-only" htmlFor="appointment-status-filter">
            Filter appointments by status
          </label>
          <select
            id="appointment-status-filter"
            className="filter-select"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="all">All Statuses</option>
            {appointmentStatuses.map((status) => (
              <option value={status} key={status}>
                {status}
              </option>
            ))}
          </select>
        </div>

        {rows.length > 0 ? (
          <DataTable
            caption="Recent appointments"
            columns={['ID', 'Patient', 'Doctor', 'Date & Time', 'Status', 'Action']}
            rows={rows}
          />
        ) : (
          <p className="field__hint">No appointments match this status.</p>
        )}

        <div className="table-panel__foot">
          <span>Showing {rows.length} of 1,284 appointments</span>
          <a href="?screen=appointment-management">
            Manage Appointments →
          </a>
        </div>
      </Card>

      <Modal
        open={Boolean(modal)}
        title={modal === 'doctor' ? 'Add Doctor' : 'Add Receptionist'}
        onClose={() => setModal('')}
      >
        <form className="form-grid" onSubmit={submitAdminForm}>
          <Field
            id="admin-name"
            label="Full name"
            placeholder="Enter full name"
            required
          />
          <Field
            id="admin-email"
            label="Email address"
            type="email"
            placeholder="name@clinicflow.org"
            required
          />

          {modal === 'doctor' && (
            <Field
              id="admin-specialty"
              label="Specialization"
              placeholder="General Medicine"
              required
            />
          )}

          <p className="field__hint">
            Demo only: this form does not create an account or save data.
          </p>

          <div className="modal__actions">
            <Button variant="secondary" onClick={() => setModal('')}>
              Cancel
            </Button>
            <Button type="submit">Save</Button>
          </div>
        </form>
      </Modal>
    </DashboardLayout>
  );
}
