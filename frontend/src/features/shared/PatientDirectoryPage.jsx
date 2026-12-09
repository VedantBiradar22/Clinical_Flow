import { useMemo, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import DataTable from '../../components/ui/DataTable.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import Modal from '../../components/ui/Modal.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const initialPatients = [
  { id: 'CF-4821', name: 'Rahul Sharma', age: 34, phone: '(555) 892-3410', email: 'rahul.sharma@example.test', lastVisit: 'Dec 6, 2026', status: 'Active' },
  { id: 'CF-2841', name: 'Elena Rostova', age: 42, phone: '(555) 419-8230', email: 'elena.rostova@example.test', lastVisit: 'Dec 6, 2026', status: 'Follow-up' },
  { id: 'CF-3910', name: 'Daniela Morales', age: 29, phone: '(555) 618-2204', email: 'daniela.morales@example.test', lastVisit: 'Dec 6, 2026', status: 'Active' },
  { id: 'CF-1904', name: 'Marcus Vance', age: 51, phone: '(555) 702-1148', email: 'marcus.vance@example.test', lastVisit: 'Dec 5, 2026', status: 'Active' },
  { id: 'CF-1120', name: 'Priya Nair', age: 36, phone: '(555) 301-9081', email: 'priya.nair@example.test', lastVisit: 'Dec 4, 2026', status: 'Follow-up' },
  { id: 'CF-5732', name: 'Aarav Kulkarni', age: 28, phone: '(555) 422-7801', email: 'aarav.kulkarni@example.test', lastVisit: 'Dec 3, 2026', status: 'Active' },
  { id: 'CF-7741', name: 'Sneha Deshmukh', age: 45, phone: '(555) 611-0802', email: 'sneha.deshmukh@example.test', lastVisit: 'Nov 28, 2026', status: 'Inactive' },
  { id: 'CF-6608', name: 'Neha Joshi', age: 63, phone: '(555) 508-6711', email: 'neha.joshi@example.test', lastVisit: 'Nov 21, 2026', status: 'Active' },
];

const badgeTone = { Active: 'success', 'Follow-up': 'warning', Inactive: 'neutral' };

export default function PatientDirectoryPage() {
  const authUser = getAuthUser();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const currentRole = authUser?.role || getSavedDemoRole();
  const role = currentRole === 'admin' ? 'admin' : 'receptionist';
  const allowed = ['admin', 'receptionist'].includes(currentRole);
  const userName = authUser?.full_name || (demoMode ? (role === 'admin' ? 'Anita Rao' : 'Priya Verma') : role === 'admin' ? 'Clinic Admin' : 'Receptionist');
  const [patients, setPatients] = useState(() => demoMode ? initialPatients : []);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [notice, setNotice] = useState('');
  const [newPatient, setNewPatient] = useState({ name: '', age: '', phone: '', email: '' });

  const filteredPatients = useMemo(() => patients.filter((patient) => {
    const query = search.trim().toLowerCase();
    const matchesSearch = !query || `${patient.name} ${patient.id} ${patient.phone} ${patient.email}`.toLowerCase().includes(query);
    const matchesStatus = statusFilter === 'all' || patient.status === statusFilter;
    return matchesSearch && matchesStatus;
  }), [patients, search, statusFilter]);

  const rows = filteredPatients.map((patient) => ({
    id: patient.id,
    cells: [
      <span className="table-name" key={`${patient.id}-name`}><strong>{patient.name}</strong><small>{patient.email}</small></span>,
      <span className="table-id" key={`${patient.id}-id`}>#{patient.id}</span>,
      `${patient.age} years`,
      patient.phone,
      patient.lastVisit,
      <Badge tone={badgeTone[patient.status]} key={`${patient.id}-status`}>{patient.status}</Badge>,
      <Button size="small" variant="secondary" key={`${patient.id}-view`} onClick={() => setSelectedPatient(patient)}>View</Button>,
    ],
  }));

  function addPatient(event) {
    event.preventDefault();
    const patient = {
      ...newPatient,
      id: `CF-${String(Date.now()).slice(-4)}`,
      age: Number(newPatient.age),
      lastVisit: 'No visits yet',
      status: 'Active',
    };
    setPatients((current) => [patient, ...current]);
    setSearch(patient.name);
    setNewPatient({ name: '', age: '', phone: '', email: '' });
    setIsAddOpen(false);
    setNotice('Patient added to this local preview. Records are not saved to the database yet.');
  }

  if (!allowed) return <main className="access-denied"><h1>Staff access required</h1><p>Patient directory access is restricted to authorized clinic staff.</p><Button href={`?screen=${currentRole === 'patient' ? 'patient-dashboard' : 'doctor-dashboard'}`}>Return to dashboard</Button></main>;

  return (
    <DashboardLayout
      role={role}
      active="patient-directory"
      userName={userName}
      subtitle={role === 'admin' ? 'Clinic Admin' : 'Receptionist'}
      contextLink={`?screen=${role === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}
      contextLabel="Back to Dashboard"
    >
      <PageHeader
        eyebrow="Patient Management"
        title="Patient Directory"
        description="Search patient profiles and review their contact details and clinic status. Sample records are fictional."
        action={<Button disabled={!demoMode} onClick={() => { setIsAddOpen(true); setNotice(''); }} icon={<Icon name="plus" size={16} />}>Add Patient</Button>}
      />

      {notice && <p className="inline-notice" role="status" aria-live="polite">{notice}</p>}
      {!demoMode && <p className="inline-notice" role="status">Live clinic records will appear here after the tenant-scoped API is connected. Demo patient records are hidden in authenticated sessions.</p>}

      <div className="stat-grid">
        <StatCard label="Patients in Directory" value={patients.length} detail="Sample clinic records" icon="users" />
        <StatCard label="Active Patients" value={patients.filter((patient) => patient.status === 'Active').length} detail="Currently receiving care" icon="check" tone="green" />
        <StatCard label="Follow-up Needed" value={patients.filter((patient) => patient.status === 'Follow-up').length} detail="Review upcoming care" icon="clock" tone="orange" />
        <StatCard label="New This Month" value="2" detail="Added in December" icon="calendar" tone="blue" />
      </div>

      <section className="card table-panel" aria-labelledby="patient-directory-heading">
        <div className="table-panel__head">
          <div>
            <h2 id="patient-directory-heading">All Patients</h2>
            <p>{filteredPatients.length} patient{filteredPatients.length === 1 ? '' : 's'} match your filters</p>
          </div>
          <div className="table-toolbar__filters">
            <label className="search-control">
              <Icon name="search" size={15} />
              <span className="sr-only">Search patients</span>
              <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name, ID, or phone..." />
            </label>
            <label>
              <span className="sr-only">Filter patient status</span>
              <select className="filter-select" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
                <option value="all">All Statuses</option>
                <option value="Active">Active</option>
                <option value="Follow-up">Follow-up</option>
                <option value="Inactive">Inactive</option>
              </select>
            </label>
          </div>
        </div>

        {rows.length ? <DataTable caption="Patient directory" columns={['Patient', 'Patient ID', 'Age', 'Phone', 'Last Visit', 'Status', 'Action']} rows={rows} /> : <div className="empty-state"><strong>{demoMode ? 'No patients found' : 'Clinic data is not connected yet'}</strong>{demoMode ? 'Try a different name, ID, phone number, or status.' : 'The database phase will load only records for the signed-in user’s clinic.'}</div>}
        <div className="table-panel__foot"><span>Showing {rows.length} of {patients.length} sample patients</span><span>Changes are local until database integration.</span></div>
      </section>

      <Modal open={isAddOpen} title="Add patient" onClose={() => setIsAddOpen(false)}>
        <form className="form-grid" onSubmit={addPatient}>
          <Field id="directory-name" label="Full name" value={newPatient.name} onChange={(event) => setNewPatient({ ...newPatient, name: event.target.value })} placeholder="Enter patient's name" autoComplete="name" required />
          <Field id="directory-age" label="Age" type="number" min="0" max="120" value={newPatient.age} onChange={(event) => setNewPatient({ ...newPatient, age: event.target.value })} placeholder="Age in years" required />
          <Field id="directory-phone" label="Phone number" type="tel" value={newPatient.phone} onChange={(event) => setNewPatient({ ...newPatient, phone: event.target.value })} placeholder="Enter phone number" autoComplete="tel" required />
          <Field id="directory-email" label="Email address" type="email" value={newPatient.email} onChange={(event) => setNewPatient({ ...newPatient, email: event.target.value })} placeholder="name@example.com" autoComplete="email" required />
          <p className="field__hint">Demo only: this record stays in browser memory and is cleared on refresh.</p>
          <div className="modal__actions"><Button variant="secondary" onClick={() => setIsAddOpen(false)}>Cancel</Button><Button type="submit">Add Patient</Button></div>
        </form>
      </Modal>

      <Modal open={Boolean(selectedPatient)} title="Patient details" onClose={() => setSelectedPatient(null)}>
        {selectedPatient && <div className="section-stack">
          <div className="profile-identity"><span className="avatar avatar--teal">{selectedPatient.name.split(/\s+/).map((part) => part[0]).slice(0, 2).join('').toUpperCase()}</span><div><strong>{selectedPatient.name} <Badge tone={badgeTone[selectedPatient.status]}>{selectedPatient.status}</Badge></strong><small>Patient ID: #{selectedPatient.id}</small></div></div>
          <div className="profile-fields"><Field id="patient-detail-age" label="Age" value={`${selectedPatient.age} years`} readOnly /><Field id="patient-detail-phone" label="Phone" value={selectedPatient.phone} readOnly /><Field id="patient-detail-email" label="Email" value={selectedPatient.email} readOnly /><Field id="patient-detail-last-visit" label="Last visit" value={selectedPatient.lastVisit} readOnly /></div>
          <p className="field__hint">Fictional preview record. Clinical history will be connected after the database stage.</p>
        </div>}
      </Modal>
    </DashboardLayout>
  );
}
