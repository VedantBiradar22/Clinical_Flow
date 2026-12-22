import { useLiveRevision } from '../../lib/useLiveRevision.js';
import '../../styles/doctor.css';
import { useCallback, useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const statusLabels = {
  booked: 'Booked',
  confirmed: 'Confirmed',
  checked_in: 'Checked In',
  waiting: 'Waiting',
  in_consultation: 'In Consultation',
  completed: 'Completed',
  cancelled: 'Cancelled',
  no_show: 'No Show',
};

function displayStatus(status) {
  return statusLabels[status] || status;
}

function displayQueueNumber(row) {
  if (row.queue_number == null) return row.reference_code;
  return `#Q-${String(row.queue_number).padStart(3, '0')}`;
}

function displayTime(value) {
  if (!value) return '—';

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';

  return new Intl.DateTimeFormat(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  }).format(date);
}

function clinicalNoteHref(appointmentId) {
  return `?screen=clinical-notes&appointmentId=${encodeURIComponent(appointmentId)}`;
}

export default function DoctorDashboard() {
  const [dashboard, setDashboard] = useState(null);
  const [search, setSearch] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [busyAppointmentId, setBusyAppointmentId] = useState('');

  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();

  const liveRevision = useLiveRevision(currentRole === 'doctor');

  const loadDashboard = useCallback(async (background = false) => {
    setError('');

    if (currentRole !== 'doctor') {
      setDashboard(null);
      setError('Doctor access is required to view this queue.');
      setIsLoading(false);
      return;
    }

    if (!getAccessToken()) {
      setDashboard(null);
      setError('Sign in with a doctor account to view appointments.');
      setIsLoading(false);
      return;
    }

    if (background !== true) setIsLoading(true);

    try {
      const result = await apiRequest('/doctor/dashboard');
      setDashboard(result);
    } catch (requestError) {
      setError(requestError.message || 'Could not load the doctor dashboard.');
    } finally {
      setIsLoading(false);
    }
  }, [currentRole]);

  useEffect(() => {
    loadDashboard(liveRevision > 0);
  }, [loadDashboard, liveRevision]);

  const rows = dashboard?.queue || [];
  const shownRows = rows.filter((row) =>
    `${row.reference_code} ${row.patient_name} ${row.reason || ''}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );

  async function startConsultation(row) {
    setBusyAppointmentId(row.appointment_id);
    setError('');
    setMessage('');

    try {
      await apiRequest(`/queue/${row.appointment_id}/status`, {
        method: 'PATCH',
        body: { status: 'in_consultation' },
      });

      window.location.assign(clinicalNoteHref(row.appointment_id));
    } catch (requestError) {
      setError(requestError.message || 'Could not start this consultation.');
      setBusyAppointmentId('');
      await loadDashboard();
    }
  }

  const doctorName = dashboard?.doctor_name || authUser?.full_name || 'Doctor';
  const specialization = dashboard?.specialization || 'Clinic care team';

  if (currentRole !== 'doctor') return <main className="access-denied"><h1>Doctor access required</h1><p>Consultation queues are restricted to the treating clinic’s authorized doctors.</p><Button href={`?screen=${currentRole === 'patient' ? 'patient-dashboard' : currentRole === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;

  return (
    <DashboardLayout
      role="doctor"
      active="doctor-dashboard"
      userName={doctorName}
      subtitle={specialization}
      searchPlaceholder="Search patients, queue number, or visit reason..."
    >
      <PageHeader
        title={`Good Morning, ${doctorName}.`}
        description="Today's appointments and consultation queue."
        action={
          <Button
            variant="secondary"
            onClick={loadDashboard}
            disabled={isLoading}
            icon={<Icon name="history" size={16} />}
          >
            {isLoading ? 'Refreshing…' : 'Refresh'}
          </Button>
        }
      />

      {error && (
        <p className="form-alert" role="alert">
          {error}
        </p>
      )}

      {message && (
        <p className="inline-notice" role="status">
          {message}
        </p>
      )}

      <div className="stat-grid">
        <StatCard
          label="Today's Appointments"
          value={isLoading ? '…' : String(dashboard?.appointments_today ?? 0)}
          detail="Scheduled for today"
          icon="calendar"
        />
        <StatCard
          label="Waiting Patients"
          value={isLoading ? '…' : String(dashboard?.currently_waiting ?? 0)}
          detail="Checked in and waiting"
          icon="clock"
          tone="orange"
        />
        <StatCard
          label="Completed Consultations"
          value={
            isLoading ? '…' : String(dashboard?.completed_consultations ?? 0)
          }
          detail="Completed today"
          icon="check"
          tone="green"
        />
        <StatCard
          label="Upcoming Appointments"
          value={
            isLoading ? '…' : String(dashboard?.upcoming_appointments ?? 0)
          }
          detail="Booked for a future time"
          icon="calendar"
          tone="blue"
        />
      </div>

      <Card className="table-panel" id="appointments">
        <div className="table-panel__head">
          <div>
            <h2>Patient Queue</h2>
            <p>Start consultations for checked-in and waiting patients.</p>
          </div>

          <label className="search-control">
            <Icon name="search" size={15} />
            <span className="sr-only">Search patient name or reason</span>
            <input
              placeholder="Search patient name or reason..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Doctor patient queue</caption>
            <thead>
              <tr>
                <th>Queue Number</th>
                <th>Patient Name</th>
                <th>Appointment Time</th>
                <th>Reason for Visit</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                <tr>
                  <td colSpan="6">
                    <div className="empty-state">Loading appointments…</div>
                  </td>
                </tr>
              ) : shownRows.length > 0 ? (
                shownRows.map((row) => (
                  <tr key={row.appointment_id}>
                    <td className="table-id">{displayQueueNumber(row)}</td>
                    <td>
                      <span className="table-name">
                        <strong>{row.patient_name}</strong>
                        <small>{row.reference_code}</small>
                        <a className="table-link" href={`?screen=patient-record&patientId=${encodeURIComponent(row.patient_id)}`}>Open patient record</a>
                      </span>
                    </td>
                    <td>{displayTime(row.appointment_at_utc)}</td>
                    <td>{row.reason || '—'}</td>
                    <td>
                      <StatusBadge status={displayStatus(row.status)} />
                    </td>
                    <td>
                      <div className="table-action">
                        {['checked_in', 'waiting'].includes(row.status) ? (
                          <Button
                            size="small"
                            onClick={() => startConsultation(row)}
                            disabled={busyAppointmentId === row.appointment_id}
                          >
                            {busyAppointmentId === row.appointment_id
                              ? 'Starting…'
                              : 'Start Consultation'}
                          </Button>
                        ) : row.status === 'in_consultation' ? (
                          <Button
                            size="small"
                            variant="secondary"
                            href={clinicalNoteHref(row.appointment_id)}
                          >
                            Open Clinical Note
                          </Button>
                        ) : row.status === 'completed' ? (
                          <Button
                            size="small"
                            variant="secondary"
                            href={clinicalNoteHref(row.appointment_id)}
                          >
                            View Clinical Note
                          </Button>
                        ) : (
                          <span className="muted">Not checked in</span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="6">
                    <div className="empty-state">
                      <strong>
                        {search
                          ? 'No appointments match this search'
                          : 'No appointments in today’s queue'}
                      </strong>
                      {search
                        ? 'Try another patient name, queue number, or visit reason.'
                        : 'Appointments assigned to your account will appear here.'}
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </DashboardLayout>
  );
}
