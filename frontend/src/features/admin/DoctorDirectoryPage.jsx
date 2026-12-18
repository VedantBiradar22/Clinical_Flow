import '../../styles/admin.css';
import { formatConsultationFee } from '../../lib/consultationFee.js';
import { useEffect, useMemo, useState } from 'react';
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
import { getAccessToken, getAuthUser, apiRequest } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const PAGE_SIZE = 20;
const weekdays = [
  ['Monday', 0], ['Tuesday', 1], ['Wednesday', 2], ['Thursday', 3],
  ['Friday', 4], ['Saturday', 5], ['Sunday', 6],
];

const demoDoctors = [
  { id: 'demo-dr-18', name: 'Dr. Vikram Sharma', email: 'vikram.sharma@example.test', phone: '+15552040101', specialty: 'General Medicine', experience: 14, fee: 85, status: 'Active' },
  { id: 'demo-dr-17', name: 'Dr. Meera Iyer', email: 'meera.iyer@example.test', phone: '+15552040102', specialty: 'Cardiology', experience: 11, fee: 110, status: 'Active' },
  { id: 'demo-dr-16', name: 'Dr. Rohan Verma', email: 'rohan.verma@example.test', phone: '+15552040103', specialty: 'Orthopedics', experience: 9, fee: 95, status: 'Active' },
  { id: 'demo-dr-15', name: 'Dr. Kavita Rao', email: 'kavita.rao@example.test', phone: '+15552040104', specialty: 'Dermatology', experience: 8, fee: 90, status: 'Inactive' },
  { id: 'demo-dr-14', name: 'Dr. Ananya Rao', email: 'ananya.rao@example.test', phone: '+15552040105', specialty: 'Pediatrics', experience: 12, fee: 80, status: 'Active' },
];

const emptyDraft = {
  name: '', email: '', phone: '', specialty: '', experience: '0', fee: '0',
  password: '', verified: false, days: [0, 1, 2, 3, 4],
  start: '09:00', end: '17:00', slot: '30',
};

function mapDoctor(item) {
  return {
    id: item.doctor_profile_id,
    name: item.full_name,
    email: item.email,
    phone: item.phone_number,
    specialty: item.specialization,
    experience: item.experience_years,
    fee: Number(item.consultation_fee),
    status: item.is_active ? 'Active' : 'Inactive',
    availability: item.availability || [],
  };
}

function initials(name) {
  return name.split(/\s+/).filter(Boolean).map((part) => part[0]).slice(0, 2).join('').toUpperCase();
}

export default function DoctorDirectoryPage() {
  const authUser = getAuthUser();
  const role = authUser?.role || getSavedDemoRole();
  const userName = authUser?.full_name || (role === 'admin' ? 'Anita Rao' : 'Priya Verma');
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const canManage = role === 'admin';

  const [doctors, setDoctors] = useState(() => demoMode ? demoDoctors : []);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [page, setPage] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [loading, setLoading] = useState(!demoMode);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [selected, setSelected] = useState(null);
  const [scheduleDraft, setScheduleDraft] = useState(null);
  const [addOpen, setAddOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [draft, setDraft] = useState(emptyDraft);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    if (demoMode) {
      const term = search.trim().toLowerCase();
      const filtered = demoDoctors.filter((doctor) => {
        const matchesText = !term || `${doctor.name} ${doctor.email} ${doctor.specialty}`.toLowerCase().includes(term);
        const matchesStatus = statusFilter === 'all' || doctor.status.toLowerCase() === statusFilter;
        return matchesText && matchesStatus;
      });
      const start = page * PAGE_SIZE;
      setDoctors(filtered.slice(start, start + PAGE_SIZE));
      setHasNext(start + PAGE_SIZE < filtered.length);
      setLoading(false);
      return undefined;
    }

    if (!getAccessToken()) {
      setDoctors([]);
      setLoading(false);
      setError('Sign in to view this clinic’s doctor directory.');
      return undefined;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError('');
      const params = new URLSearchParams({ limit: String(PAGE_SIZE + 1), offset: String(page * PAGE_SIZE) });
      if (search.trim()) params.set('search', search.trim());
      if (statusFilter !== 'all') params.set('is_active', String(statusFilter === 'active'));

      apiRequest(`/admin/doctors?${params.toString()}`, { signal: controller.signal })
        .then((records) => {
          const pageRecords = records.slice(0, PAGE_SIZE);
          setDoctors(pageRecords.map(mapDoctor));
          setHasNext(records.length > PAGE_SIZE);
        })
        .catch((loadError) => {
          if (loadError.name !== 'AbortError') setError(loadError.message);
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, search ? 250 : 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [demoMode, search, statusFilter, page, reload]);

  const activeOnPage = useMemo(() => doctors.filter((doctor) => doctor.status === 'Active').length, [doctors]);
  const inactiveOnPage = doctors.length - activeOnPage;

  if (!['admin', 'receptionist'].includes(role)) {
    return <main className="access-denied"><h1>Clinic staff access required</h1><p>The doctor directory is available to clinic administrators and receptionists.</p><Button href={`?screen=${role === 'patient' ? 'patient-dashboard' : 'doctor-dashboard'}`}>Return to dashboard</Button></main>;
  }

  function updateDraft(key, value) {
    setDraft((current) => ({ ...current, [key]: value }));
  }

  function toggleDay(day) {
    setDraft((current) => ({
      ...current,
      days: current.days.includes(day)
        ? current.days.filter((item) => item !== day)
        : [...current.days, day].sort((a, b) => a - b),
    }));
  }

  function editSchedule(doctor) {
    setError('');
    setScheduleDraft(doctor.availability?.length ? doctor.availability.map((period) => ({
      weekday: period.weekday,
      start_time: period.start_time.slice(0, 5),
      end_time: period.end_time.slice(0, 5),
      slot_minutes: period.slot_minutes,
    })) : [{ weekday: 0, start_time: '09:00', end_time: '17:00', slot_minutes: 30 }]);
  }

  function updatePeriod(index, key, value) {
    setScheduleDraft((current) => current.map((period, position) => position === index
      ? { ...period, [key]: value } : period));
  }

  async function saveSchedule(event) {
    event.preventDefault();
    setError('');
    setSaving(true);
    try {
      await apiRequest(`/admin/doctors/${selected.id}/availability`, {
        method: 'PUT',
        body: { availability: scheduleDraft.map((period) => ({
          weekday: Number(period.weekday), start_time: `${period.start_time}:00`,
          end_time: `${period.end_time}:00`, slot_minutes: Number(period.slot_minutes),
        })) },
      });
      setScheduleDraft(null);
      setSelected(null);
      setNotice('Doctor availability saved.');
      setReload((value) => value + 1);
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setSaving(false);
    }
  }

  async function submitDoctor(event) {
    event.preventDefault();
    setError('');
    setNotice('');
    if (!demoMode && !draft.verified) {
      setError('Confirm you have verified this doctor’s contact details before creating the account.');
      return;
    }
    if (!demoMode && draft.days.length === 0) {
      setError('Select at least one available day.');
      return;
    }

    setSaving(true);
    try {
      if (demoMode) {
        setDoctors((current) => [{
          id: `preview-${Date.now()}`, name: draft.name, email: draft.email,
          phone: draft.phone, specialty: draft.specialty, experience: Number(draft.experience),
          fee: Number(draft.fee), status: 'Active',
        }, ...current]);
        setNotice('Doctor added to the local preview only.');
      } else {
        await apiRequest('/admin/doctors', {
          method: 'POST',
          body: {
            full_name: draft.name.trim(),
            email: draft.email.trim(),
            phone_number: draft.phone.trim(),
            initial_password: draft.password,
            contact_verified_by_admin: draft.verified,
            specialization: draft.specialty.trim(),
            experience_years: Number(draft.experience),
            consultation_fee: Number(draft.fee),
            availability: draft.days.map((weekday) => ({
              weekday,
              start_time: `${draft.start}:00`,
              end_time: `${draft.end}:00`,
              slot_minutes: Number(draft.slot),
            })),
          },
        });
        setNotice('Doctor account created for this clinic.');
        setPage(0);
        setReload((value) => value + 1);
      }
      setDraft(emptyDraft);
      setAddOpen(false);
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setSaving(false);
    }
  }

  async function changeStatus(doctor) {
    const activating = doctor.status !== 'Active';
    if (demoMode) {
      setDoctors((current) => current.map((item) => item.id === doctor.id
        ? { ...item, status: activating ? 'Active' : 'Inactive' }
        : item));
      setSelected(null);
      setNotice(`Preview account ${activating ? 'activated' : 'deactivated'}.`);
      return;
    }
    setError('');
    try {
      await apiRequest(`/admin/doctors/${doctor.id}`, { method: 'PATCH', body: { is_active: activating } });
      setSelected(null);
      setNotice(`Doctor account ${activating ? 'activated' : 'deactivated'}.`);
      setReload((value) => value + 1);
    } catch (updateError) {
      setError(updateError.message);
    }
  }

  const rows = doctors.map((doctor) => ({
    id: doctor.id,
    cells: [
      <span className="doctor-directory-person" key={`${doctor.id}-identity`}>
        <span className="doctor-directory-avatar" aria-hidden="true">{initials(doctor.name)}</span>
        <span><strong>{doctor.name}</strong><small>{doctor.email}</small></span>
      </span>,
      doctor.specialty,
      `${doctor.experience} years`,
      formatConsultationFee(doctor.fee),
      <Badge key={`${doctor.id}-status`} tone={doctor.status === 'Active' ? 'success' : 'neutral'} dot>{doctor.status}</Badge>,
      <Button key={`${doctor.id}-action`} size="small" variant="secondary" onClick={() => setSelected(doctor)}>{canManage ? 'Manage' : 'View'}</Button>,
    ],
  }));

  return (
    <DashboardLayout role={role === 'admin' ? 'admin' : 'receptionist'} active="doctor-directory" userName={userName} subtitle={role === 'admin' ? 'Clinic Admin' : 'Receptionist'} contextLink={`?screen=${role === 'admin' ? 'clinic-dashboard' : 'receptionist-dashboard'}`} contextLabel="Back to Dashboard">
      <PageHeader
        eyebrow="Clinic Team"
        title="Doctor Directory"
        description="Find clinicians, review specialties, and manage access for your clinic."
        action={canManage && <Button onClick={() => { setError(''); setNotice(''); setAddOpen(true); }} icon={<Icon name="plus" size={16} />}>Add Doctor</Button>}
      />

      {notice && <p className="inline-notice" role="status">{notice}</p>}
      {error && <p className="form-alert" role="alert">{error}</p>}
      {demoMode && <p className="inline-notice" role="status">Preview data only. Sign in as a clinic administrator to manage clinic records.</p>}

      <div className="stat-grid doctor-directory-stats">
        <StatCard label="Doctors shown" value={doctors.length} detail={`Page ${page + 1} · ${PAGE_SIZE} per page`} icon="stethoscope" />
        <StatCard label="Active shown" value={activeOnPage} detail="On this page" icon="check" tone="green" />
        <StatCard label="Inactive shown" value={inactiveOnPage} detail="On this page" icon="clock" tone="orange" />
      </div>

      <Card className="doctor-directory-panel">
        <div className="doctor-directory-toolbar">
          <div><h2>Clinic Doctors</h2><p>Results are scoped to the clinic attached to your sign-in.</p></div>
          <div className="doctor-directory-filters">
            <label className="search-control"><Icon name="search" size={16} /><span className="sr-only">Search doctor directory</span><input value={search} onChange={(event) => { setPage(0); setSearch(event.target.value); }} placeholder="Search doctor or specialty" /></label>
            <label><span className="sr-only">Filter doctors by status</span><select className="filter-select" value={statusFilter} onChange={(event) => { setPage(0); setStatusFilter(event.target.value); }}><option value="all">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
          </div>
        </div>

        {loading ? (
          <div className="doctor-directory-loading" role="status" aria-live="polite"><span className="loading-indicator" />Loading doctors…</div>
        ) : rows.length ? (
          <DataTable caption="Clinic doctor directory" columns={['Doctor', 'Specialty', 'Experience', 'Consultation fee', 'Status', 'Action']} rows={rows} />
        ) : (
          <div className="empty-state"><strong>{error ? 'Directory unavailable' : 'No doctors found'}</strong><span>{error ? 'Check the connection and retry.' : 'Try another search or status filter.'}</span>{error && <Button size="small" variant="secondary" onClick={() => setReload((value) => value + 1)}>Retry</Button>}</div>
        )}

        <div className="doctor-directory-pagination">
          <span>Page {page + 1} · Showing up to {PAGE_SIZE} doctors</span>
          <div>
            <Button size="small" variant="secondary" disabled={page === 0 || loading} onClick={() => setPage((value) => Math.max(0, value - 1))}>Previous</Button>
            <Button size="small" variant="secondary" disabled={!hasNext || loading} onClick={() => setPage((value) => value + 1)}>Next</Button>
          </div>
        </div>
      </Card>

      <Modal open={addOpen} title="Add a doctor" onClose={() => !saving && setAddOpen(false)}>
        <form className="form-grid doctor-create-form" onSubmit={submitDoctor}>
          <Field id="doctor-name" label="Full name" value={draft.name} onChange={(event) => updateDraft('name', event.target.value)} placeholder="Dr. Aditi Kulkarni" minLength={2} maxLength={120} required />
          <div className="form-grid form-grid--two">
            <Field id="doctor-email" label="Work email" type="email" value={draft.email} onChange={(event) => updateDraft('email', event.target.value)} autoComplete="email" required />
            <Field id="doctor-phone" label="Phone (international format)" type="tel" value={draft.phone} onChange={(event) => updateDraft('phone', event.target.value)} placeholder="+919876543210" required />
          </div>
          <div className="form-grid form-grid--two">
            <Field id="doctor-specialty" label="Specialty" value={draft.specialty} onChange={(event) => updateDraft('specialty', event.target.value)} maxLength={100} placeholder="General Medicine" required />
            <Field id="doctor-experience" label="Experience (years)" type="number" min="0" max="80" value={draft.experience} onChange={(event) => updateDraft('experience', event.target.value)} required />
            <Field id="doctor-fee" label="Consultation fee (INR)" type="number" min="0" step="0.01" value={draft.fee} onChange={(event) => updateDraft('fee', event.target.value)} required />
            {!demoMode && <Field id="doctor-temp-password" label="Temporary password (12+ characters)" type="password" minLength={12} autoComplete="new-password" value={draft.password} onChange={(event) => updateDraft('password', event.target.value)} required />}
          </div>
          {!demoMode && <>
            <fieldset className="doctor-availability">
              <legend>Weekly availability</legend>
              <div className="doctor-day-options">{weekdays.map(([label, value]) => <label key={value}><input type="checkbox" checked={draft.days.includes(value)} onChange={() => toggleDay(value)} /><span>{label.slice(0, 3)}</span></label>)}</div>
              <div className="form-grid form-grid--three">
                <Field id="doctor-start-time" label="Start time" type="time" value={draft.start} onChange={(event) => updateDraft('start', event.target.value)} required />
                <Field id="doctor-end-time" label="End time" type="time" value={draft.end} onChange={(event) => updateDraft('end', event.target.value)} required />
                <label className="field"><span className="field__label">Visit length</span><select className="field__input" value={draft.slot} onChange={(event) => updateDraft('slot', event.target.value)}><option value="15">15 minutes</option><option value="30">30 minutes</option><option value="45">45 minutes</option><option value="60">60 minutes</option></select></label>
              </div>
            </fieldset>
            <label className="checkbox-line"><input type="checkbox" checked={draft.verified} onChange={(event) => updateDraft('verified', event.target.checked)} /><span>I verified the doctor’s email and phone number.</span></label>
          </>}
          {demoMode && <p className="field__hint">Preview entries are fictional and stay in this browser session.</p>}
          {error && <p className="form-alert" role="alert">{error}</p>}
          <div className="modal__actions"><Button type="button" variant="secondary" onClick={() => setAddOpen(false)} disabled={saving}>Cancel</Button><Button type="submit" disabled={saving}>{saving ? 'Creating…' : 'Create Doctor'}</Button></div>
        </form>
      </Modal>

      <Modal open={Boolean(selected)} title={scheduleDraft ? 'Edit doctor availability' : 'Doctor profile'} onClose={() => {
        if (!saving) { setSelected(null); setScheduleDraft(null); setError(''); }
      }}>
        {selected && <div className="doctor-detail">
          <div className="doctor-detail__identity"><span className="doctor-directory-avatar doctor-directory-avatar--large">{initials(selected.name)}</span><div><h3>{selected.name}</h3><Badge tone={selected.status === 'Active' ? 'success' : 'neutral'} dot>{selected.status}</Badge></div></div>
          <dl><div><dt>Specialty</dt><dd>{selected.specialty}</dd></div><div><dt>Experience</dt><dd>{selected.experience} years</dd></div><div><dt>Email</dt><dd>{selected.email}</dd></div><div><dt>Phone</dt><dd>{selected.phone}</dd></div><div><dt>Consultation fee</dt><dd>{formatConsultationFee(selected.fee)}</dd></div></dl>
          {scheduleDraft ? <form className="form-grid" onSubmit={saveSchedule}>
            <p>Set the weekly periods patients can book. Existing appointments are preserved.</p>
            {scheduleDraft.map((period, index) => <fieldset className="doctor-availability" key={index}>
              <legend>Period {index + 1}</legend>
              <div className="form-grid form-grid--two">
                <label className="field"><span className="field__label">Day</span><select className="field__input" value={period.weekday} onChange={(event) => updatePeriod(index, 'weekday', event.target.value)}>{weekdays.map(([label, value]) => <option value={value} key={value}>{label}</option>)}</select></label>
                <label className="field"><span className="field__label">Visit length</span><select className="field__input" value={period.slot_minutes} onChange={(event) => updatePeriod(index, 'slot_minutes', event.target.value)}>{[15, 30, 45, 60, ...([15, 30, 45, 60].includes(Number(period.slot_minutes)) ? [] : [Number(period.slot_minutes)])].map((minutes) => <option key={minutes} value={minutes}>{minutes} minutes</option>)}</select></label>
                <Field id={`schedule-start-${index}`} label="Start time" type="time" value={period.start_time} onChange={(event) => updatePeriod(index, 'start_time', event.target.value)} required />
                <Field id={`schedule-end-${index}`} label="End time" type="time" value={period.end_time} onChange={(event) => updatePeriod(index, 'end_time', event.target.value)} required />
              </div>
              <Button type="button" variant="secondary" size="small" disabled={scheduleDraft.length === 1} onClick={() => setScheduleDraft((current) => current.filter((_, position) => position !== index))}>Remove period</Button>
            </fieldset>)}
            <Button type="button" variant="secondary" disabled={scheduleDraft.length >= 14} onClick={() => setScheduleDraft((current) => [...current, { weekday: 0, start_time: '09:00', end_time: '17:00', slot_minutes: 30 }])}>Add period</Button>
            {error && <p className="form-alert" role="alert">{error}</p>}
            <div className="modal__actions"><Button type="button" variant="secondary" disabled={saving} onClick={() => { setScheduleDraft(null); setError(''); }}>Cancel</Button><Button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save availability'}</Button></div>
          </form> : canManage && <div className="modal__actions">
            {!demoMode && <Button variant="secondary" onClick={() => editSchedule(selected)}>Edit availability</Button>}
            <Button variant="secondary" onClick={() => changeStatus(selected)}>{selected.status === 'Active' ? 'Deactivate account' : 'Activate account'}</Button>
          </div>}
        </div>}
      </Modal>
    </DashboardLayout>
  );
}
