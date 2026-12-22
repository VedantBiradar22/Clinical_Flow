import '../../styles/receptionist.css';
import { useMemo, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import Modal from '../../components/ui/Modal.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import Select from '../../components/ui/Select.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import { queuePatients } from '../../data/demoData.js';
import QueueTable, { nextStatus } from './QueueTable.jsx';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';
import { useClinicQueue } from './useClinicQueue.js';

export default function ReceptionistDashboard() {
  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const liveQueue = useClinicQueue({ enabled: !demoMode && currentRole === 'receptionist' });
  const [rows, setRows] = useState(() => demoMode ? queuePatients : []);
  const [search, setSearch] = useState('');
  const [doctorFilter, setDoctorFilter] = useState('all');
  const [dateFilter, setDateFilter] = useState('today');
  const [walkInOpen, setWalkInOpen] = useState(false);
  const [message, setMessage] = useState('');
  const [walkIn, setWalkIn] = useState({
    name: '',
    doctor: 'Dr. Maya Patel',
  });

  const filteredRows = useMemo(() => {
    return rows.filter((row) => {
      const searchText = `${row.queue} ${row.name} ${row.patientId}`.toLowerCase();
      const matchesSearch = searchText.includes(search.toLowerCase());
      const matchesDoctor = doctorFilter === 'all' || row.doctor === doctorFilter;
      const matchesDate = dateFilter === 'today';

      return matchesSearch && matchesDoctor && matchesDate;
    });
  }, [rows, search, doctorFilter, dateFilter]);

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

  function addWalkIn(event) {
    event.preventDefault();

    const name = walkIn.name.trim();
    if (!name) return;

    const nextQueueNumber =
      rows.reduce((highest, row) => {
        const number = Number(row.queue.match(/\d+/)?.[0] || 0);
        return Math.max(highest, number);
      }, 0) + 1;

    const newPatient = {
      id: `walk-in-${Date.now()}`,
      queue: `#Q-${nextQueueNumber}`,
      name,
      patientId: 'CF-NEW',
      doctor: walkIn.doctor,
      specialty: 'General Medicine',
      time: '12:00 PM',
      checkIn: 'Now',
      reason: 'Walk-in visit',
      status: 'Checked In',
      waiting: '0 mins',
    };

    setRows((current) => [newPatient, ...current]);
    setWalkIn({ name: '', doctor: 'Dr. Maya Patel' });
    setWalkInOpen(false);
    setMessage('Walk-in added to this local preview queue.');
  }

  if (currentRole !== 'receptionist') return <main className="access-denied"><h1>Receptionist access required</h1><p>Patient queue operations are restricted to reception staff.</p><Button href={`?screen=${currentRole === 'patient' ? 'patient-dashboard' : currentRole === 'doctor' ? 'doctor-dashboard' : 'admin-dashboard'}`}>Return to dashboard</Button></main>;

  if (!demoMode) {
    const waitingCount = liveQueue.rows.filter((row) => ['Checked In', 'Waiting'].includes(row.status)).length;
    const checkedInCount = liveQueue.rows.filter((row) => row.status === 'Checked In').length;
    const completedCount = liveQueue.rows.filter((row) => row.status === 'Completed').length;
    const liveRows = liveQueue.rows.filter((row) => `${row.queue} ${row.name} ${row.doctor}`.toLowerCase().includes(search.toLowerCase()) && (doctorFilter === 'all' || row.doctor === doctorFilter));
    async function updateLiveStatus(id) {
      const row = liveQueue.rows.find((item) => item.id === id);
      if (!row) return;
      const next = ['Booked', 'Confirmed'].includes(row.status) ? 'checked_in' : row.status === 'Checked In' ? 'waiting' : null;
      if (next) await liveQueue.updateStatus(id, next);
    }

    return <DashboardLayout role="receptionist" active="receptionist-dashboard" userName={authUser?.full_name || 'Receptionist'} subtitle="Receptionist" searchPlaceholder="Search clinic queue..." navCounts={{ 'Patient Queue': waitingCount }}>
      <PageHeader title="Clinic Overview" description="Today’s appointments and live patient queue for your assigned clinic." action={<Button href="?screen=appointment-management" icon={<Icon name="calendar" size={17} />}>View Appointments</Button>} />
      {liveQueue.error && <div className="form-alert form-alert--error" role="alert">{liveQueue.error} <button className="text-button" type="button" onClick={liveQueue.reload}>Try again</button></div>}
      {liveQueue.message && <p className="inline-notice" role="status">{liveQueue.message}</p>}
      <div className="stat-grid"><StatCard label="Today's Appointments" value={liveQueue.loading ? '…' : liveQueue.rows.length} detail="At your clinic" icon="calendar" /><StatCard label="Waiting Patients" value={liveQueue.loading ? '…' : waitingCount} detail="Checked in or waiting" icon="clock" tone="orange" /><StatCard label="Checked-In Patients" value={liveQueue.loading ? '…' : checkedInCount} detail="Ready for the queue" icon="users" /><StatCard label="Completed Appointments" value={liveQueue.loading ? '…' : completedCount} detail="Today" icon="check" tone="blue" /></div>
      <Card className="table-panel" id="appointments">
        <div className="table-panel__head"><div><h2>Daily Patient Queue</h2><p>Check patients in, then move them to waiting for their clinician.</p></div><div className="table-toolbar__filters"><label className="search-control"><Icon name="search" size={15} /><span className="sr-only">Search patient or queue number</span><input placeholder="Search patient or #…" value={search} onChange={(event) => setSearch(event.target.value)} /></label><Select className="filter-select-field" id="live-doctor-filter" label="Doctor" value={doctorFilter} onChange={(event) => setDoctorFilter(event.target.value)} options={[{ value: 'all', label: 'All Doctors' }, ...Array.from(new Set(liveQueue.rows.map((row) => row.doctor))).map((name) => ({ value: name, label: name }))]} /></div></div>
        {liveQueue.loading ? <div className="empty-state" role="status">Loading today’s clinic queue…</div> : <QueueTable rows={liveRows} onAction={updateLiveStatus} />}
      </Card>
    </DashboardLayout>;
  }

  return (
    <DashboardLayout
      role="receptionist"
      active="receptionist-dashboard"
      userName="Priya Verma"
      subtitle="Receptionist"
      searchPlaceholder="Search patients, queue #, or doctors..."
    >
      <PageHeader
        title="Clinic Overview"
        description="Harborview Family Clinic · Live daily operations and patient queue desk"
        action={
          <Button onClick={() => setWalkInOpen(true)} icon={<Icon name="plus" size={17} />}>
            New Walk-In / Booking
          </Button>
        }
      />

      <div className="stat-grid">
        <StatCard label="Total Appointments" value="42" detail="+6 vs yesterday" icon="calendar" />
        <StatCard label="Waiting Patients" value="8" detail="Average wait: 11 mins" icon="clock" tone="orange" />
        <StatCard label="Checked-In Patients" value="14" detail="Ready for triage" icon="users" />
        <StatCard label="Completed Appointments" value="20" detail="On schedule today" icon="check" tone="blue" />
      </div>

      <Card className="table-panel" id="appointments">
        <div className="table-panel__head">
          <div>
            <h2>Daily Patient Queue</h2>
            <p>Manage check-ins, room routing, and consultation progress.</p>
          </div>

          <div className="table-toolbar__filters">
            <label className="search-control">
              <Icon name="search" size={15} />
              <span className="sr-only">Filter patient or queue number</span>
              <input
                placeholder="Filter patient or #..."
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </label>

            <Select
              className="filter-select-field"
              id="appointment-date"
              label="Date"
              value={dateFilter}
              onChange={(event) => setDateFilter(event.target.value)}
              options={[
                { value: 'today', label: 'Today · Dec 6, 2026' },
                { value: 'tomorrow', label: 'Tomorrow · Dec 7, 2026' },
              ]}
            />

            <Select
              className="filter-select-field"
              id="doctor-filter"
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
          </div>
        </div>

        {message && <p className="inline-notice" role="status">{message}</p>}

        <QueueTable rows={filteredRows} onAction={updateStatus} />
      </Card>

      <Modal
        open={walkInOpen}
        title="Add a walk-in patient"
        onClose={() => setWalkInOpen(false)}
      >
        <form className="form-grid" onSubmit={addWalkIn}>
          <Field
            id="walkin-name"
            label="Patient name"
            value={walkIn.name}
            onChange={(event) => setWalkIn({ ...walkIn, name: event.target.value })}
            placeholder="Enter patient name"
            required
          />

          <label className="field">
            <span className="field__label">Doctor</span>
            <select
              className="field__input"
              value={walkIn.doctor}
              onChange={(event) => setWalkIn({ ...walkIn, doctor: event.target.value })}
            >
              <option>Dr. Maya Patel</option>
              <option>Dr. Sarah Chen</option>
              <option>Dr. David Kim</option>
            </select>
          </label>

          <div className="modal__actions">
            <Button variant="secondary" onClick={() => setWalkInOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Add to Queue</Button>
          </div>
        </form>
      </Modal>
    </DashboardLayout>
  );
}
