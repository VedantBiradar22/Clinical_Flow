import { useState } from 'react';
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
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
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
    return <DashboardLayout role="admin" active="admin-dashboard" userName={authUser?.full_name || 'Clinic Admin'} subtitle="Clinic Admin" searchPlaceholder="Search your clinic's staff or appointments...">
      <PageHeader title="Administrator Dashboard" description="Clinic operations, staffing capacity, and appointment analytics." />
      <p className="inline-notice" role="status">Dashboard metrics are not populated with shared sample data for authenticated accounts. Clinic-scoped reporting and admin actions will be connected during database integration.</p>
      <div className="stat-grid"><StatCard label="Total Patients" value="—" detail="Waiting for clinic data" icon="users" /><StatCard label="Total Doctors" value="—" detail="Waiting for clinic data" icon="stethoscope" tone="blue" /><StatCard label="Total Staff" value="—" detail="Waiting for clinic data" icon="user" tone="slate" /><StatCard label="Total Appointments" value="—" detail="Waiting for clinic data" icon="calendar" tone="green" /></div>
      <Card className="panel empty-state"><strong>Clinic analytics will appear here</strong>Staff, appointment, report, and audit data will be scoped to this administrator’s clinic on the server.</Card>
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
