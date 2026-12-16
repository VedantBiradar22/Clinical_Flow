import '../../styles/admin.css';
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
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';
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
  const [total, setTotal] = useState(demoMode ? initialPatients.length : 0);
  const [loading, setLoading] = useState(!demoMode);
  const [error, setError] = useState('');
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [notice, setNotice] = useState('');
  const [newPatient, setNewPatient] = useState({ name: '', age: '', phone: '', email: '' });

  useEffect(() => {
    if (demoMode || !getAccessToken()) return undefined;
    const controller = new AbortController();
    const params = new URLSearchParams({ limit: '50', offset: String(offset) });
    if (search.trim()) params.set('search', search.trim());
    if (statusFilter !== 'all') params.set('is_active', String(statusFilter === 'Active'));
    setLoading(true);
    setError('');
    apiRequest(`/admin/patients?${params.toString()}`, { signal: controller.signal })
      .then((page) => {
        const items = Array.isArray(page?.items) ? page.items : [];
        setPatients(items.map((item) => ({
          id: item.id,
          name: item.full_name,
          phone: item.phone_number,
          email: item.email,
          lastVisit: item.last_visit_at ? new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium' }).format(new Date(item.last_visit_at)) : 'No completed visits',
          createdAt: item.created_at,
          status: item.is_active ? 'Active' : 'Inactive',
        })));
        setTotal(page.total || 0);
        setHasMore(Boolean(page.has_more));
      })
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setError(loadError.message || 'We could not load this clinic’s patient directory.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [demoMode, offset, refreshKey, search, statusFilter]);

  const filteredPatients = useMemo(() => patients.filter((patient) => {
    const query = search.trim().toLowerCase();
    const matchesSearch = !demoMode || !query || `${patient.name} ${patient.id} ${patient.phone} ${patient.email}`.toLowerCase().includes(query);
    const matchesStatus = statusFilter === 'all' || patient.status === statusFilter;
    return matchesSearch && matchesStatus;
  }), [demoMode, patients, search, statusFilter]);

  const rows = filteredPatients.map((patient) => ({
    id: patient.id,
    cells: [
      <span className="table-name" key={`${patient.id}-name`}><strong>{patient.name}</strong><small>{patient.email}</small></span>,
      <span className="table-id" key={`${patient.id}-id`}>#{demoMode ? patient.id : patient.id.slice(0, 8)}</span>,
      demoMode ? `${patient.age} years` : patient.createdAt ? new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium' }).format(new Date(patient.createdAt)) : '—',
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
        description={demoMode ? 'Search fictional sample patient profiles.' : 'Search patient accounts registered with your clinic and review their contact details.'}
        action={demoMode ? <Button onClick={() => { setIsAddOpen(true); setNotice(''); }} icon={<Icon name="plus" size={16} />}>Add Sample Patient</Button> : undefined}
      />

      {notice && <p className="inline-notice" role="status" aria-live="polite">{notice}</p>}
      {error && <div className="form-alert form-alert--error" role="alert">{error} <button className="text-button" type="button" onClick={() => setRefreshKey((key) => key + 1)}>Try again</button></div>}

      <div className="stat-grid">
        <StatCard label="Patients in Directory" value={demoMode ? patients.length : total} detail={demoMode ? 'Fictional sample records' : 'Clinic-scoped patient accounts'} icon="users" />
        <StatCard label="Active on This Page" value={patients.filter((patient) => patient.status === 'Active').length} detail={loading ? 'Loading accounts' : `${patients.length} records shown`} icon="check" tone="green" />
        <StatCard label="Inactive on This Page" value={patients.filter((patient) => patient.status === 'Inactive').length} detail="Current page only" icon="clock" tone="orange" />
      </div>

      <section className="card table-panel" aria-labelledby="patient-directory-heading">
        <div className="table-panel__head">
          <div>
            <h2 id="patient-directory-heading">All Patients</h2>
            <p>{demoMode ? `${filteredPatients.length} sample patient${filteredPatients.length === 1 ? '' : 's'}` : `${total} clinic patient${total === 1 ? '' : 's'} match your filters`}</p>
          </div>
          <div className="table-toolbar__filters">
            <label className="search-control">
              <Icon name="search" size={15} />
              <span className="sr-only">Search patients</span>
              <input value={search} onChange={(event) => { setOffset(0); setSearch(event.target.value); }} placeholder="Search name, ID, or phone..." />
            </label>
            <label>
              <span className="sr-only">Filter patient status</span>
              <select className="filter-select" value={statusFilter} onChange={(event) => { setOffset(0); setStatusFilter(event.target.value); }}>
                <option value="all">All Statuses</option>
                <option value="Active">Active</option>
                {!demoMode && <option value="Inactive">Inactive</option>}
                {demoMode && <><option value="Follow-up">Follow-up</option><option value="Inactive">Inactive</option></>}
              </select>
            </label>
          </div>
        </div>

        {loading ? <div className="empty-state" role="status">Loading clinic patients…</div> : rows.length ? <DataTable caption="Patient directory" columns={['Patient', 'Patient ID', demoMode ? 'Age' : 'Registered', 'Phone', demoMode ? 'Last Visit' : 'Last Completed Visit', 'Status', 'Action']} rows={rows} /> : <div className="empty-state"><strong>{error ? 'Patient directory could not be loaded' : 'No patients found'}</strong>{error ? 'Check your connection and retry.' : 'Try another search or status filter. Newly registered patients will appear here.'}</div>}
        <div className="table-panel__foot"><span>{demoMode ? `Showing ${rows.length} of ${patients.length} sample patients` : `Showing ${total === 0 ? 0 : offset + 1}–${offset + patients.length} of ${total} patients`}</span><span>{demoMode ? 'Sample changes stay in this browser.' : 'Clinic-scoped account data · no clinical details shown here.'}</span></div>
        {!demoMode && total > 50 && <div className="doctor-directory-pagination"><span>Page {Math.floor(offset / 50) + 1}</span><div><Button size="small" variant="secondary" disabled={offset === 0 || loading} onClick={() => setOffset((value) => Math.max(0, value - 50))}>Previous</Button><Button size="small" variant="secondary" disabled={!hasMore || loading} onClick={() => setOffset((value) => value + 50)}>Next</Button></div></div>}
      </section>

      <Modal open={isAddOpen} title="Add patient" onClose={() => setIsAddOpen(false)}>
        <form className="form-grid" onSubmit={addPatient}>
          <Field id="directory-name" label="Full name" value={newPatient.name} onChange={(event) => setNewPatient({ ...newPatient, name: event.target.value })} placeholder="Enter patient's name" autoComplete="name" required />
          <Field id="directory-age" label="Age" type="number" min="0" max="120" value={newPatient.age} onChange={(event) => setNewPatient({ ...newPatient, age: event.target.value })} placeholder="Age in years" required />
          <Field id="directory-phone" label="Phone number" type="tel" value={newPatient.phone} onChange={(event) => setNewPatient({ ...newPatient, phone: event.target.value })} placeholder="Enter phone number" autoComplete="tel" required />
          <Field id="directory-email" label="Email address" type="email" value={newPatient.email} onChange={(event) => setNewPatient({ ...newPatient, email: event.target.value })} placeholder="name@example.com" autoComplete="email" required />
          <p className="field__hint">Demo only: this fictional record stays in browser memory and is cleared on refresh.</p>
          <div className="modal__actions"><Button variant="secondary" onClick={() => setIsAddOpen(false)}>Cancel</Button><Button type="submit">Add Patient</Button></div>
        </form>
      </Modal>

      <Modal open={Boolean(selectedPatient)} title="Patient details" onClose={() => setSelectedPatient(null)}>
        {selectedPatient && <div className="section-stack">
          <div className="profile-identity"><span className="avatar avatar--teal">{selectedPatient.name.split(/\s+/).map((part) => part[0]).slice(0, 2).join('').toUpperCase()}</span><div><strong>{selectedPatient.name} <Badge tone={badgeTone[selectedPatient.status]}>{selectedPatient.status}</Badge></strong><small>Patient ID: #{selectedPatient.id}</small></div></div>
          <div className="profile-fields">{demoMode && <Field id="patient-detail-age" label="Age" value={`${selectedPatient.age} years`} readOnly />}<Field id="patient-detail-phone" label="Phone" value={selectedPatient.phone} readOnly /><Field id="patient-detail-email" label="Email" value={selectedPatient.email} readOnly /><Field id="patient-detail-last-visit" label={demoMode ? 'Last visit' : 'Last completed visit'} value={selectedPatient.lastVisit} readOnly />{!demoMode && <Field id="patient-detail-created" label="Registered" value={selectedPatient.createdAt ? new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium' }).format(new Date(selectedPatient.createdAt)) : '—'} readOnly />}</div>
          <p className="field__hint">Patient contact details are shown for clinic operations. Clinical notes are available only in the authorized doctor record workspace.</p>
        </div>}
      </Modal>
    </DashboardLayout>
  );
}
