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
import { getAccessToken, getAuthUser, apiRequest } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const sampleDoctors = [
  { id: 'DR-018', name: 'Dr. Vikram Sharma', specialty: 'General Medicine', email: 'vikram.sharma@example.test', phone: '+15552040101', experience: '14 years', status: 'Active' },
  { id: 'DR-017', name: 'Dr. Meera Iyer', specialty: 'Cardiology', email: 'meera.iyer@example.test', phone: '+15552040102', experience: '11 years', status: 'Active' },
  { id: 'DR-016', name: 'Dr. Rohan Verma', specialty: 'Orthopedics', email: 'rohan.verma@example.test', phone: '+15552040103', experience: '9 years', status: 'Active' },
  { id: 'DR-015', name: 'Dr. Kavita Rao', specialty: 'Dermatology', email: 'kavita.rao@example.test', phone: '+15552040104', experience: '8 years', status: 'Inactive' },
];

const sampleReceptionists = [
  { id: 'ST-009', name: 'Priya Verma', email: 'priya.verma@example.test', phone: '+15552040201', status: 'Active' },
  { id: 'ST-008', name: 'Anita Rao', email: 'anita.rao@example.test', phone: '+15552040202', status: 'Active' },
  { id: 'ST-007', name: 'Nikhil Shah', email: 'nikhil.shah@example.test', phone: '+15552040203', status: 'Active' },
  { id: 'ST-006', name: 'Sara Thomas', email: 'sara.thomas@example.test', phone: '+15552040204', status: 'Inactive' },
];

const blankDraft = {
  name: '', email: '', phone: '', specialty: '', experience: '0', fee: '0',
  password: '', verified: false,
};
const PAGE_SIZE = 20;

function mapDoctor(item) {
  return {
    id: item.doctor_profile_id,
    userId: item.user_id,
    name: item.full_name,
    email: item.email,
    phone: item.phone_number,
    specialty: item.specialization,
    experience: `${item.experience_years} years`,
    fee: item.consultation_fee,
    status: item.is_active ? 'Active' : 'Inactive',
  };
}

function mapReceptionist(item) {
  return {
    id: item.id,
    name: item.full_name,
    email: item.email,
    phone: item.phone_number,
    status: item.is_active ? 'Active' : 'Inactive',
  };
}

export default function StaffDirectoryPage() {
  const screen = new URLSearchParams(window.location.search).get('screen');
  const isReceptionistList = screen === 'receptionist-directory';
  const authUser = getAuthUser();
  const role = authUser?.role || getSavedDemoRole();
  const allowed = isReceptionistList
    ? role === 'admin'
    : ['admin', 'receptionist'].includes(role);
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const title = isReceptionistList ? 'Receptionist Directory' : 'Doctor Directory';
  const entityLabel = isReceptionistList ? 'Receptionist' : 'Doctor';
  const dashboardRole = role === 'admin' ? 'admin' : 'receptionist';
  const userName = authUser?.full_name || (role === 'admin' ? 'Anita Rao' : 'Priya Verma');
  const [items, setItems] = useState(() => demoMode ? (isReceptionistList ? sampleReceptionists : sampleDoctors) : []);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [selected, setSelected] = useState(null);
  const [showAdd, setShowAdd] = useState(false);
  const [draft, setDraft] = useState(blankDraft);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(!demoMode);
  const [isSaving, setIsSaving] = useState(false);
  const [reload, setReload] = useState(0);
  const [offset, setOffset] = useState(0);
  const [hasNext, setHasNext] = useState(false);

  useEffect(() => {
    if (demoMode) {
      setHasNext(false);
      return undefined;
    }
    if (!getAccessToken()) return undefined;
    const controller = new AbortController();
    setIsLoading(true);
    setError('');
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({
        limit: String(isReceptionistList ? PAGE_SIZE + 1 : 100),
        offset: String(isReceptionistList ? offset : 0),
      });
      if (isReceptionistList) {
        if (search.trim()) params.set('search', search.trim());
        if (statusFilter !== 'all') params.set('is_active', String(statusFilter === 'Active'));
      }
      const path = isReceptionistList ? '/admin/receptionists' : '/admin/doctors';
      apiRequest(`${path}?${params.toString()}`, { signal: controller.signal })
        .then((records) => {
          if (isReceptionistList) {
            setHasNext(records.length > PAGE_SIZE);
            setItems(records.slice(0, PAGE_SIZE).map(mapReceptionist));
          } else {
            setItems(records.map(mapDoctor));
            setHasNext(false);
          }
        })
        .catch((loadError) => {
          if (loadError.name !== 'AbortError') {
            setItems([]);
            setHasNext(false);
            setError(loadError.message);
          }
        })
        .finally(() => { if (!controller.signal.aborted) setIsLoading(false); });
    }, isReceptionistList && search ? 250 : 0);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [demoMode, isReceptionistList, reload, offset, search, statusFilter]);

  const filteredItems = useMemo(() => items.filter((item) => {
    if (isReceptionistList && !demoMode) return true;
    const query = search.trim().toLowerCase();
    const searchable = `${item.name} ${item.id} ${item.email} ${item.specialty || ''}`.toLowerCase();
    return (!query || searchable.includes(query)) && (statusFilter === 'all' || item.status === statusFilter);
  }), [items, search, statusFilter, isReceptionistList, demoMode]);

  const displayedItems = demoMode && isReceptionistList
    ? filteredItems.slice(offset, offset + PAGE_SIZE)
    : filteredItems;
  const canGoNext = demoMode && isReceptionistList
    ? offset + PAGE_SIZE < filteredItems.length
    : hasNext;

  if (!allowed) {
    return <main className="access-denied"><h1>Staff access required</h1><p>This staff directory is not available for your account role.</p><Button href={`?screen=${role === 'patient' ? 'patient-dashboard' : 'doctor-dashboard'}`}>Return to dashboard</Button></main>;
  }

  async function addStaff(event) {
    event.preventDefault();
    setError('');
    if (!demoMode && !draft.verified) {
      setError('Confirm that the contact details have been verified before creating the account.');
      return;
    }
    setIsSaving(true);
    try {
      if (demoMode) {
        const preview = {
          id: `PREVIEW-${Date.now()}`,
          name: draft.name,
          email: draft.email,
          phone: draft.phone,
          specialty: draft.specialty,
          experience: `${draft.experience} years`,
          status: 'Active',
        };
        setItems((current) => [preview, ...current]);
        setNotice(`${entityLabel} added to this local preview only.`);
      } else if (isReceptionistList) {
        await apiRequest('/admin/receptionists', {
          method: 'POST',
          body: {
            full_name: draft.name,
            email: draft.email,
            phone_number: draft.phone,
            initial_password: draft.password,
            contact_verified_by_admin: draft.verified,
          },
        });
        setNotice('Receptionist account created and recorded in the clinic audit trail.');
        setReload((value) => value + 1);
      } else {
        await apiRequest('/admin/doctors', {
          method: 'POST',
          body: {
            full_name: draft.name,
            email: draft.email,
            phone_number: draft.phone,
            initial_password: draft.password,
            contact_verified_by_admin: draft.verified,
            specialization: draft.specialty,
            experience_years: Number(draft.experience),
            consultation_fee: Number(draft.fee),
            availability: [0, 1, 2, 3, 4].map((weekday) => ({
              weekday, start_time: '09:00:00', end_time: '17:00:00', slot_minutes: 30,
            })),
          },
        });
        setNotice('Doctor account created and recorded in the clinic audit trail.');
        setReload((value) => value + 1);
      }
      setDraft(blankDraft);
      setShowAdd(false);
      if (isReceptionistList) setOffset(0);
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setIsSaving(false);
    }
  }

  async function toggleStatus(item) {
    if (demoMode) {
      setItems((current) => current.map((entry) => entry.id === item.id
        ? { ...entry, status: entry.status === 'Active' ? 'Inactive' : 'Active' }
        : entry));
      return;
    }
    setError('');
    try {
      await apiRequest(
        isReceptionistList ? `/admin/receptionists/${item.id}` : `/admin/doctors/${item.id}`,
        { method: 'PATCH', body: { is_active: item.status !== 'Active' } },
      );
      setNotice(`${entityLabel} access ${item.status === 'Active' ? 'suspended' : 'restored'} and audit logged.`);
      setSelected(null);
      setReload((value) => value + 1);
    } catch (updateError) {
      setError(updateError.message);
    }
  }

  const rows = displayedItems.map((item) => ({
    id: item.id,
    cells: [
      <span className="table-name" key={`${item.id}-name`}><strong>{item.name}</strong><small>{item.email}</small></span>,
      isReceptionistList ? item.phone : item.specialty,
      isReceptionistList ? 'Clinic staff' : item.experience,
      <Badge tone={item.status === 'Active' ? 'success' : 'neutral'} key={`${item.id}-status`}>{item.status}</Badge>,
      <Button size="small" variant="secondary" key={`${item.id}-view`} onClick={() => setSelected(item)}>Manage</Button>,
    ],
  }));

  return (
    <DashboardLayout role={dashboardRole} active={screen} userName={userName} subtitle={role === 'admin' ? 'Clinic Admin' : 'Receptionist'} contextLink={`?screen=${dashboardRole === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`} contextLabel="Back to Dashboard">
      <PageHeader
        eyebrow="Clinic Team"
        title={title}
        description={isReceptionistList ? 'Manage front-desk accounts for this clinic.' : 'Review clinician specialties, availability, and account access for this clinic.'}
        action={role === 'admin' && <Button onClick={() => { setShowAdd(true); setError(''); setNotice(''); }} icon={<Icon name="plus" size={16} />}>Add {entityLabel}</Button>}
      />
      {notice && <p className="inline-notice" role="status">{notice}</p>}
      {error && <p className="form-alert" role="alert">{error}</p>}
      {demoMode && <p className="inline-notice" role="status">Preview mode. Sign in as a clinic administrator to create or suspend real staff accounts.</p>}
      <div className="stat-grid">
        <StatCard label={`${entityLabel}s shown`} value={items.length} detail="Current page" icon={isReceptionistList ? 'user' : 'stethoscope'} />
        <StatCard label="Active shown" value={items.filter((item) => item.status === 'Active').length} detail="Current page" icon="check" tone="green" />
        <StatCard label="Specialties" value={isReceptionistList ? '—' : new Set(items.map((item) => item.specialty).filter(Boolean)).size} detail={isReceptionistList ? 'Front-desk coverage' : 'Care departments'} icon="clipboard" tone="blue" />
        <StatCard label="Suspended" value={items.filter((item) => item.status !== 'Active').length} detail="No sign-in access" icon="clock" tone="orange" />
      </div>
      <section className="card table-panel" aria-labelledby="staff-list-title">
        <div className="table-panel__head">
          <div><h2 id="staff-list-title">{isReceptionistList ? 'Front Desk Team' : 'Clinic Doctors'}</h2><p>{filteredItems.length} team member{filteredItems.length === 1 ? '' : 's'} match your filters</p></div>
          <div className="table-toolbar__filters">
          <label className="search-control"><Icon name="search" size={15} /><span className="sr-only">Search staff</span><input value={search} onChange={(event) => { setOffset(0); setSearch(event.target.value); }} placeholder="Search name, email, or specialty..." /></label>
            <label><span className="sr-only">Filter staff status</span><select className="filter-select" value={statusFilter} onChange={(event) => { setOffset(0); setStatusFilter(event.target.value); }}><option value="all">All statuses</option><option value="Active">Active</option><option value="Inactive">Inactive</option></select></label>
          </div>
        </div>
        {isLoading ? <div className="empty-state" role="status">Loading this clinic’s staff…</div> : rows.length ? <DataTable caption={title} columns={isReceptionistList ? ['Staff member', 'Phone', 'Role', 'Status', 'Action'] : ['Doctor', 'Specialty', 'Experience', 'Status', 'Action']} rows={rows} /> : <div className="empty-state"><strong>{error ? 'Staff could not be loaded' : `No ${entityLabel.toLowerCase()} records yet`}</strong>{error ? 'Check that the backend is running, then reload.' : 'Records are limited to the clinic assigned to your account.'}</div>}
        <div className="table-panel__foot"><span>{isReceptionistList ? `Showing ${items.length ? offset + 1 : 0}–${offset + rows.length} · Page ${Math.floor(offset / PAGE_SIZE) + 1}` : `Showing ${rows.length} of ${items.length} records`}</span>{isReceptionistList ? <div className="button-row"><Button size="small" variant="secondary" disabled={offset === 0 || isLoading} onClick={() => setOffset((value) => Math.max(0, value - PAGE_SIZE))}>Previous</Button><Button size="small" variant="secondary" disabled={!canGoNext || isLoading} onClick={() => setOffset((value) => value + PAGE_SIZE)}>Next</Button></div> : <span>Clinic-scoped results · max 100 per request</span>}</div>
      </section>

      <Modal open={showAdd} title={`Add ${entityLabel.toLowerCase()}`} onClose={() => !isSaving && setShowAdd(false)}>
        <form className="form-grid" onSubmit={addStaff}>
          <Field id="staff-name" label="Full name" value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} placeholder={isReceptionistList ? 'Full name' : 'Dr. Full Name'} required />
          <Field id="staff-email" label="Work email" type="email" value={draft.email} onChange={(event) => setDraft({ ...draft, email: event.target.value })} placeholder="name@clinic.example" required />
          <Field id="staff-phone" label="Phone number (international format)" type="tel" value={draft.phone} onChange={(event) => setDraft({ ...draft, phone: event.target.value })} placeholder="+919876543210" required />
          {!isReceptionistList && <div className="form-grid form-grid--two"><Field id="staff-specialty" label="Specialty" value={draft.specialty} onChange={(event) => setDraft({ ...draft, specialty: event.target.value })} placeholder="General Medicine" required /><Field id="staff-experience" label="Experience (years)" type="number" min="0" max="80" value={draft.experience} onChange={(event) => setDraft({ ...draft, experience: event.target.value })} required /><Field id="staff-fee" label="Consultation fee" type="number" min="0" step="0.01" value={draft.fee} onChange={(event) => setDraft({ ...draft, fee: event.target.value })} required /></div>}
          {!demoMode && <Field id="staff-password" label="Temporary password (12+ characters)" type="password" minLength={12} autoComplete="new-password" value={draft.password} onChange={(event) => setDraft({ ...draft, password: event.target.value })} required />}
          {!demoMode && <label className="checkbox-line"><input type="checkbox" checked={draft.verified} onChange={(event) => setDraft({ ...draft, verified: event.target.checked })} /><span>I verified this staff member’s contact details.</span></label>}
          <p className="field__hint">New accounts belong only to your clinic. Creation and access changes are added to the audit trail.</p>
          {error && <p className="form-alert" role="alert">{error}</p>}
          <div className="modal__actions"><Button type="button" variant="secondary" onClick={() => setShowAdd(false)}>Cancel</Button><Button type="submit" disabled={isSaving}>{isSaving ? 'Saving…' : `Add ${entityLabel}`}</Button></div>
        </form>
      </Modal>
      <Modal open={Boolean(selected)} title={`${entityLabel} details`} onClose={() => setSelected(null)}>
        {selected && <div className="section-stack"><div className="profile-identity"><span className="avatar avatar--teal">{selected.name.split(/\s+/).map((part) => part[0]).slice(0, 2).join('').toUpperCase()}</span><div><strong>{selected.name} <Badge tone={selected.status === 'Active' ? 'success' : 'neutral'}>{selected.status}</Badge></strong><small>Clinic staff ID: {selected.id}</small></div></div><div className="profile-fields"><Field id="staff-detail-email" label="Work email" value={selected.email} readOnly /><Field id="staff-detail-phone" label="Phone" value={selected.phone} readOnly />{selected.specialty && <Field id="staff-detail-specialty" label="Specialty" value={selected.specialty} readOnly />}{selected.experience && <Field id="staff-detail-experience" label="Experience" value={selected.experience} readOnly />}</div>{role === 'admin' && <Button variant={selected.status === 'Active' ? 'secondary' : 'primary'} onClick={() => toggleStatus(selected)}>{selected.status === 'Active' ? 'Suspend account' : 'Restore account'}</Button>}</div>}
      </Modal>
    </DashboardLayout>
  );
}
