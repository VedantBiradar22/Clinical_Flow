import '../../styles/receptionist.css';
import { useMemo, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import Select from '../../components/ui/Select.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { queuePatients } from '../../data/demoData.js';
import QueueTable, { nextStatus } from './QueueTable.jsx';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';
import { useClinicQueue } from './useClinicQueue.js';

export default function QueueManagementPage() {
  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const liveQueue = useClinicQueue({ enabled: !demoMode && currentRole === 'receptionist' });
  const [rows, setRows] = useState(() => demoMode ? queuePatients : []);
  const [search, setSearch] = useState('');
  const [doctorFilter, setDoctorFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const filteredRows = useMemo(() => {
    return rows.filter((row) => {
      const searchText = `${row.queue} ${row.name} ${row.doctor}`.toLowerCase();
      const matchesSearch = searchText.includes(search.toLowerCase());
      const matchesDoctor = doctorFilter === 'all' || row.doctor === doctorFilter;
      const matchesStatus = statusFilter === 'all' || row.status === statusFilter;

      return matchesSearch && matchesDoctor && matchesStatus;
    });
  }, [rows, search, doctorFilter, statusFilter]);

  const currentPatient =
    rows.find((row) => row.status === 'In Consultation') || rows[0];

  const nextPatient = rows.find(
    (row) =>
      row.id !== currentPatient?.id &&
      (row.status === 'Waiting' || row.status === 'Checked In'),
  );

  function updateStatus(id) {
    setRows((current) =>
      current.map((row) =>
        row.id === id
          ? {
              ...row,
              status: nextStatus(row.status),
              checkIn: row.checkIn === '—' ? 'Now' : row.checkIn,
            }
          : row,
      ),
    );
  }

  function checkInPatient() {
    const bookedPatient = rows.find((row) => row.status === 'Booked');
    if (bookedPatient) updateStatus(bookedPatient.id);
  }

  if (currentRole !== 'receptionist') return <main className="access-denied"><h1>Receptionist access required</h1><p>The live patient queue is restricted to authorized reception staff.</p><Button href={`?screen=${currentRole === 'patient' ? 'patient-dashboard' : currentRole === 'doctor' ? 'doctor-dashboard' : 'admin-dashboard'}`}>Return to dashboard</Button></main>;

  if (!demoMode) {
    const liveRows = liveQueue.rows.filter((row) => {
      const matchesSearch = `${row.queue} ${row.name} ${row.doctor}`.toLowerCase().includes(search.toLowerCase());
      const matchesDoctor = doctorFilter === 'all' || row.doctor === doctorFilter;
      const matchesStatus = statusFilter === 'all' || row.status === statusFilter;
      return matchesSearch && matchesDoctor && matchesStatus;
    });
    const waitingCount = liveQueue.rows.filter((row) => ['Checked In', 'Waiting'].includes(row.status)).length;
    async function updateLiveStatus(id) {
      const row = liveQueue.rows.find((item) => item.id === id);
      if (!row) return;
      const next = ['Booked', 'Confirmed'].includes(row.status) ? 'checked_in' : row.status === 'Checked In' ? 'waiting' : null;
      if (next) await liveQueue.updateStatus(id, next);
    }

    return <DashboardLayout role="receptionist" active="queue" userName={authUser?.full_name || 'Receptionist'} subtitle="Receptionist" searchPlaceholder="Search patients, queue #, or doctors..." navCounts={{ 'Patient Queue': waitingCount }}>
      <PageHeader title="Patient Queue Management" description={`Today’s appointments · ${new Intl.DateTimeFormat('en-IN', { dateStyle: 'full' }).format(new Date())}`} action={<Button onClick={liveQueue.reload} variant="secondary" disabled={liveQueue.loading} icon={<Icon name="history" size={16} />}>{liveQueue.loading ? 'Refreshing…' : 'Refresh Queue'}</Button>} />
      {liveQueue.error && <div className="form-alert form-alert--error" role="alert">{liveQueue.error} <button className="text-button" type="button" onClick={liveQueue.reload}>Try again</button></div>}
      {liveQueue.message && <p className="inline-notice" role="status">{liveQueue.message}</p>}
      <div className="stat-grid"><StatCard label="Total Patients" value={liveQueue.loading ? '…' : liveQueue.rows.length} icon="users" /><StatCard label="Currently Waiting" value={liveQueue.loading ? '…' : waitingCount} icon="clock" tone="orange" /><StatCard label="In Consultation" value={liveQueue.loading ? '…' : liveQueue.rows.filter((row) => row.status === 'In Consultation').length} icon="stethoscope" tone="blue" /><StatCard label="Completed Patients" value={liveQueue.loading ? '…' : liveQueue.rows.filter((row) => row.status === 'Completed').length} icon="check" tone="green" /></div>
      <Card className="table-panel"><div className="table-toolbar"><label className="search-control"><Icon name="search" size={15} /><span className="sr-only">Search patients or queue number</span><input placeholder="Search patients or queue #..." value={search} onChange={(event) => setSearch(event.target.value)} /></label><div className="table-toolbar__filters"><Select className="filter-select-field" id="live-queue-doctor" label="Doctor" value={doctorFilter} onChange={(event) => setDoctorFilter(event.target.value)} options={[{ value: 'all', label: 'All Doctors' }, ...Array.from(new Set(liveQueue.rows.map((row) => row.doctor))).map((name) => ({ value: name, label: name }))]} /><Select className="filter-select-field" id="live-queue-status" label="Status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} options={[{ value: 'all', label: 'All Statuses' }, ...['Booked', 'Confirmed', 'Checked In', 'Waiting', 'In Consultation', 'Completed'].map((status) => ({ value: status, label: status }))]} /></div></div>{liveQueue.loading ? <div className="empty-state" role="status">Loading today’s patient queue…</div> : <QueueTable rows={liveRows} onAction={updateLiveStatus} doctorColumn="Doctor Name" showCheckIn={false} showWaiting />}</Card>
    </DashboardLayout>;
  }

  return (
    <DashboardLayout
      role="receptionist"
      active="queue"
      userName={authUser?.full_name || 'Priya Verma'}
      subtitle="Receptionist"
      searchPlaceholder="Search patients, queue #, or doctors..."
    >
      <PageHeader
        title="Patient Queue Management"
        description="Sunday, Dec 6, 2026"
        action={
          <Button onClick={checkInPatient} icon={<Icon name="plus" size={16} />}>
            Check-in Patient
          </Button>
        }
      />

      <div className="stat-grid">
        <StatCard label="Total Patients" value="38" icon="users" />
        <StatCard label="Currently Waiting" value="8" icon="clock" tone="orange" />
        <StatCard label="In Consultation" value="5" icon="stethoscope" tone="blue" />
        <StatCard label="Completed Patients" value="25" icon="check" tone="green" />
      </div>

      <div className="highlight-grid">
        {currentPatient && (
          <Card className="current-patient-card">
            <div className="current-patient-card__top">
              <span>Current Patient · Exam Room 2</span>
              <StatusBadge status={currentPatient.status} />
            </div>
            <div className="current-patient-card__body">
              <span className="queue-ticket">{currentPatient.queue}</span>
              <div>
                <h2>{currentPatient.name}</h2>
                <p>
                  {currentPatient.doctor} · {currentPatient.specialty} · Appt {currentPatient.time}
                </p>
              </div>
              <Button size="small" variant="secondary" onClick={() => updateStatus(currentPatient.id)}>
                Update Queue Status
              </Button>
            </div>
          </Card>
        )}

        {nextPatient && (
          <Card className="next-patient-card">
            <div className="current-patient-card__top">
              <span>Next Patient to Be Called</span>
              <span className="badge badge--warning">
                Waiting · {nextPatient.waiting}
              </span>
            </div>
            <div className="current-patient-card__body">
              <span className="queue-ticket queue-ticket--light">{nextPatient.queue}</span>
              <div>
                <h2>{nextPatient.name}</h2>
                <p>{nextPatient.doctor} · {nextPatient.time}</p>
              </div>
              <Button size="small" onClick={() => updateStatus(nextPatient.id)}>
                Call Next
              </Button>
            </div>
          </Card>
        )}
      </div>

      <Card className="table-panel">
        <div className="table-toolbar">
          <label className="search-control">
            <Icon name="search" size={15} />
            <span className="sr-only">Search patients or queue number</span>
            <input
              placeholder="Search patients or queue #..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>

          <div className="table-toolbar__filters">
            <Select
              className="filter-select-field"
              id="queue-doctor"
              label="Doctor"
              value={doctorFilter}
              onChange={(event) => setDoctorFilter(event.target.value)}
              options={[
                { value: 'all', label: 'All Doctors' },
                ...Array.from(new Set(rows.map((row) => row.doctor))).map((name) => ({
                  value: name,
                  label: name,
                })),
              ]}
            />

            <Select
              className="filter-select-field"
              id="queue-status"
              label="Status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              options={[
                { value: 'all', label: 'All Statuses' },
                ...['Booked', 'Checked In', 'Waiting', 'In Consultation', 'Completed'].map(
                  (status) => ({ value: status, label: status }),
                ),
              ]}
            />
          </div>
        </div>

        <QueueTable
          rows={filteredRows}
          onAction={updateStatus}
          doctorColumn="Doctor Name"
          showCheckIn={false}
          showWaiting
        />
      </Card>
    </DashboardLayout>
  );
}
