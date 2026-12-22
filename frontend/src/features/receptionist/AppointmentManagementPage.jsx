import { useLiveRevision } from '../../lib/useLiveRevision.js';
import '../../styles/receptionist.css';
import { useEffect, useMemo, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import DataTable from '../../components/ui/DataTable.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import Modal from '../../components/ui/Modal.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import { appointments as sampleAppointments } from '../../data/demoData.js';
import { statusTone } from '../../data/statusTone.js';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const statusLabel = {
  booked: 'Booked', confirmed: 'Confirmed', checked_in: 'Checked In', waiting: 'Waiting',
  in_consultation: 'In Consultation', completed: 'Completed', cancelled: 'Cancelled', no_show: 'No Show',
};

function formatDate(value) {
  return new Date(value).toLocaleString(undefined, {
    month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit',
  });
}

function demoRecords() {
  return sampleAppointments.map((item) => ({
    appointmentId: item.id,
    id: item.id,
    patient: item.patient,
    doctor: item.doctor,
    department: item.department,
    datetime: item.datetime,
    status: item.status,
    reason: 'Preview appointment',
  }));
}

export default function AppointmentManagementPage() {
  const authUser = getAuthUser();
  const role = authUser?.role || getSavedDemoRole();
  const allowed = role === 'admin' || role === 'receptionist';
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const userName = authUser?.full_name || (role === 'admin' ? 'Anita Rao' : 'Priya Verma');
  const [appointments, setAppointments] = useState(() => demoMode ? demoRecords() : []);
  const [total, setTotal] = useState(demoMode ? sampleAppointments.length : 0);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [date, setDate] = useState('');
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(!demoMode);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [reload, setReload] = useState(0);
  const pageSize = 20;

  const liveRevision = useLiveRevision(!demoMode && allowed);

  useEffect(() => {
    if (demoMode || !getAccessToken()) return undefined;
    const controller = new AbortController();
    if (liveRevision === 0) setLoading(true);
    setError('');
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({ limit: String(pageSize), offset: String(offset) });
      if (search.trim()) params.set('search', search.trim());
      if (status) params.set('status', status);
      if (date) params.set('date', date);
      apiRequest(`/admin/appointments?${params}`, { signal: controller.signal })
        .then((page) => {
          setTotal(page.total);
          setAppointments(page.items.map((item) => ({
            appointmentId: item.appointment_id,
            id: item.reference_code,
            patient: item.patient_name,
            doctor: item.doctor_name,
            department: item.specialization,
            datetime: formatDate(item.appointment_at_utc),
            status: statusLabel[item.status] || item.status,
            statusCode: item.status,
            reason: item.reason || '—',
            queueNumber: item.queue_number,
          })));
        })
        .catch((loadError) => {
          if (loadError.name !== 'AbortError') setError(loadError.message);
        })
        .finally(() => setLoading(false));
    }, 250);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [demoMode, search, status, date, offset, reload, liveRevision]);

  const completedOnPage = useMemo(() => appointments.filter((item) => item.statusCode === 'completed' || item.status === 'Completed').length, [appointments]);
  const activeOnPage = useMemo(() => appointments.filter((item) => ['waiting', 'checked_in', 'in_consultation'].includes(item.statusCode)).length, [appointments]);

  if (!allowed) return <main className="access-denied"><h1>Staff access required</h1><p>Appointment management is restricted to clinic staff.</p><Button href={`?screen=${role === 'patient' ? 'patient-dashboard' : 'doctor-dashboard'}`}>Return to dashboard</Button></main>;

  async function advance(item) {
    if (demoMode) {
      setNotice('Appointment status changes in preview mode are local to this page.');
      return;
    }
    const nextStatus = item.statusCode === 'booked' || item.statusCode === 'confirmed'
      ? 'checked_in'
      : item.statusCode === 'checked_in' || item.statusCode === 'waiting'
        ? 'in_consultation'
        : item.statusCode === 'in_consultation' ? 'completed' : null;
    if (!nextStatus) return;
    setError('');
    try {
      await apiRequest(`/queue/${item.appointmentId}/status`, {
        method: 'PATCH', body: { status: nextStatus },
      });
      setNotice(`Appointment ${item.id} moved to ${statusLabel[nextStatus]}; the change was audit logged.`);
      setSelected(null);
      setReload((value) => value + 1);
    } catch (updateError) {
      setError(updateError.message);
    }
  }

  function nextAction(item) {
    if (['booked', 'confirmed'].includes(item.statusCode)) return 'Check In';
    if (['checked_in', 'waiting'].includes(item.statusCode)) return 'Start Consultation';
    if (item.statusCode === 'in_consultation') return 'Mark Completed';
    return null;
  }

  const rows = appointments.map((item) => {
    const action = nextAction(item);
    return {
      id: item.id,
      cells: [
        <span className="table-id" key={`${item.id}-id`}>{item.id}</span>,
        <strong key={`${item.id}-patient`}>{item.patient}</strong>,
        item.doctor,
        item.department,
        item.datetime,
        <Badge tone={statusTone[item.status] || 'neutral'} key={`${item.id}-status`}>{item.status}</Badge>,
        <div className="button-row" key={`${item.id}-actions`}>
          {action && <Button size="small" key="advance" onClick={() => advance(item)}>{action}</Button>}
          <Button size="small" variant="secondary" key="details" onClick={() => setSelected(item)}>Details</Button>
        </div>,
      ],
    };
  });

  return <DashboardLayout role={role} active="appointment-management" userName={userName} subtitle={role === 'admin' ? 'Clinic Admin' : 'Receptionist'} contextLink={`?screen=${role === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`} contextLabel="Back to Dashboard">
    <PageHeader eyebrow="Clinic Operations" title="Appointment History" description="Search and manage appointments belonging to this clinic." />
    {demoMode && <p className="inline-notice" role="status">Preview mode. Sign in to load this clinic’s appointments and audit logged status changes.</p>}
    {notice && <p className="inline-notice" role="status">{notice}</p>}
    {error && <p className="form-alert" role="alert">{error}</p>}
    <div className="stat-grid">
      <StatCard label="Total Appointments" value={total} detail="Matches current filters" icon="calendar" />
      <StatCard label="Completed on Page" value={completedOnPage} detail="Current result page" icon="check" tone="green" />
      <StatCard label="Active on Page" value={activeOnPage} detail="Checked in or consulting" icon="clock" tone="orange" />
      <StatCard label="Page Size" value={pageSize} detail="Paginated for mobile data use" icon="clipboard" tone="blue" />
    </div>
    <section className="card table-panel" aria-labelledby="appointment-history-title">
      <div className="table-panel__head">
        <div><h2 id="appointment-history-title">Clinic Appointments</h2><p>{total} appointment{total === 1 ? '' : 's'} match your filters</p></div>
        <div className="table-toolbar__filters">
          <label className="search-control"><Icon name="search" size={15} /><span className="sr-only">Search appointments</span><input value={search} onChange={(event) => { setOffset(0); setSearch(event.target.value); }} placeholder="Search patient, doctor, or ID…" /></label>
          <label><span className="sr-only">Appointment date</span><input aria-label="Appointment date" type="date" className="filter-select" value={date} onChange={(event) => { setOffset(0); setDate(event.target.value); }} /></label>
          <label><span className="sr-only">Filter appointment status</span><select className="filter-select" value={status} onChange={(event) => { setOffset(0); setStatus(event.target.value); }}><option value="">All statuses</option>{['booked', 'confirmed', 'checked_in', 'waiting', 'in_consultation', 'completed', 'cancelled', 'no_show'].map((value) => <option key={value} value={value}>{statusLabel[value]}</option>)}</select></label>
        </div>
      </div>
      {loading ? <div className="empty-state" role="status">Loading appointments for this clinic…</div> : rows.length ? <DataTable caption="Clinic appointment history" columns={['Appointment ID', 'Patient', 'Doctor', 'Department', 'Date & Time', 'Status', 'Action']} rows={rows} /> : <div className="empty-state"><strong>{error ? 'Appointments could not be loaded' : 'No appointments match'}</strong>{error ? 'Check that the backend is running, then reload.' : 'Try a different date or status filter.'}</div>}
      <div className="table-panel__foot"><span>Showing {appointments.length ? offset + 1 : 0}–{offset + appointments.length} of {total}</span><div className="button-row"><Button size="small" variant="secondary" disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - pageSize))}>Previous</Button><Button size="small" variant="secondary" disabled={loading || offset + pageSize >= total} onClick={() => setOffset(offset + pageSize)}>Next</Button></div></div>
    </section>
    <Modal open={Boolean(selected)} title="Appointment details" onClose={() => setSelected(null)}>{selected && <div className="profile-fields"><Field id="appointment-detail-id" label="Reference" value={selected.id} readOnly /><Field id="appointment-detail-status" label="Status" value={selected.status} readOnly /><Field id="appointment-detail-patient" label="Patient" value={selected.patient} readOnly /><Field id="appointment-detail-doctor" label="Doctor" value={selected.doctor} readOnly /><Field id="appointment-detail-department" label="Department" value={selected.department} readOnly /><Field id="appointment-detail-time" label="Date and time" value={selected.datetime} readOnly /><Field id="appointment-detail-reason" label="Reason" value={selected.reason} readOnly />{nextAction(selected) && <Button onClick={() => advance(selected)}>{nextAction(selected)}</Button>}</div>}</Modal>
  </DashboardLayout>;
}
