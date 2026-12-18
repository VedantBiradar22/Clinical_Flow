import '../../styles/multiclinic.css';
import '../../styles/admin.css';
import { useCallback, useEffect, useState } from 'react';
import ClinicLogo from '../../components/brand/ClinicLogo.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import Modal from '../../components/ui/Modal.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import { clearPlatformSession, getPlatformToken, getPlatformUser, platformApiRequest, savePlatformSession } from '../../lib/apiClient.js';

const blankClinic = { name: '', registration_number: '', city: '', state: '', phone_number: '', timezone: 'Asia/Kolkata', owner_email: '' };
const statusTone = { active: 'success', pending: 'warning', inactive: 'neutral' };
const showStatus = (value) => value?.[0]?.toUpperCase() + value?.slice(1);

export default function PlatformClinicsPage() {
  const [user, setUser] = useState(getPlatformUser());
  const [loggedIn, setLoggedIn] = useState(Boolean(getPlatformToken()));
  const [credentials, setCredentials] = useState({ email: '', password: '' });
  const [pageData, setPageData] = useState({ items: [], total: 0, stats: { total: 0, active: 0, pending: 0, inactive: 0 } });
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);
  const [loginBusy, setLoginBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [clinic, setClinic] = useState(blankClinic);
  const [saving, setSaving] = useState(false);
  const limit = 10;

  const load = useCallback(async (signal) => {
    if (!getPlatformToken()) return;
    setLoading(true); setError('');
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (search.trim()) params.set('search', search.trim());
    if (status) params.set('status', status);
    try { setPageData(await platformApiRequest(`/platform/clinics?${params}`, { signal })); }
    catch (reason) {
      if (reason.name !== 'AbortError') {
        setError(reason.message);
        if (!getPlatformToken()) { setLoggedIn(false); setUser(null); }
      }
    }
    finally { setLoading(false); }
  }, [limit, offset, search, status]);

  useEffect(() => {
    if (!loggedIn) return undefined;
    const controller = new AbortController();
    const timer = window.setTimeout(() => load(controller.signal), search ? 250 : 0);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [loggedIn, load]);

  async function login(event) {
    event.preventDefault(); setError(''); setLoginBusy(true);
    try {
      const result = await platformApiRequest('/platform/auth/login', { method: 'POST', body: credentials });
      savePlatformSession(result); setUser(result.user); setLoggedIn(true);
    } catch (reason) { setError(reason.message); if (!getPlatformToken()) { setLoggedIn(false); setUser(null); } }
    finally { setLoginBusy(false); }
  }

  async function createClinic(event) {
    event.preventDefault(); setError(''); setNotice(''); setSaving(true);
    try {
      const result = await platformApiRequest('/platform/clinics', { method: 'POST', body: clinic });
      setClinic(blankClinic); setModalOpen(false); setOffset(0);
      setNotice(result.invitation_sent ? `${result.name} was created. The clinic owner invitation was emailed.` : `${result.name} was created as pending. Invitation email delivery failed; check Brevo configuration.`);
      await load();
    } catch (reason) { setError(reason.message); if (!getPlatformToken()) { setLoggedIn(false); setUser(null); } }
    finally { setSaving(false); }
  }

  async function toggleStatus(row) {
    const nextStatus = row.status === 'inactive' ? (row.owner_setup_pending ? 'pending' : 'active') : 'inactive';
    setError(''); setNotice('');
    try {
      const result = await platformApiRequest(`/platform/clinics/${row.id}/status`, { method: 'PATCH', body: { status: nextStatus } });
      setNotice(`${row.name} is now ${result.status}.`); await load();
    } catch (reason) { setError(reason.message); }
  }

  function logout() { clearPlatformSession(); setLoggedIn(false); setUser(null); setPageData({ items: [], total: 0, stats: { total: 0, active: 0, pending: 0, inactive: 0 } }); }

  if (!loggedIn) return <main className="platform-login-page"><Card className="platform-login-card"><ClinicLogo/><span className="platform-eyebrow">Platform access</span><h1>Sign in to ClinicFlow</h1><p>Manage onboarding and status across the ClinicFlow platform.</p>{error && <p className="form-alert" role="alert">{error}</p>}<form className="form-grid" onSubmit={login}><Field id="platform-email" label="Platform admin email" type="email" autoComplete="username" required value={credentials.email} onChange={(event) => setCredentials({ ...credentials, email: event.target.value })}/><Field id="platform-password" label="Password" type="password" autoComplete="current-password" required value={credentials.password} onChange={(event) => setCredentials({ ...credentials, password: event.target.value })}/><Button className="platform-submit" type="submit" disabled={loginBusy}>{loginBusy ? 'Signing in…' : 'Sign in'}</Button></form><small>This area is restricted to ClinicFlow platform administrators.</small></Card></main>;

  const stats = pageData.stats || {};
  const currentPage = Math.floor(offset / limit) + 1;
  const pageCount = Math.max(1, Math.ceil(pageData.total / limit));
  return <div className="platform-shell"><header className="platform-topbar"><div className="platform-brand"><ClinicLogo/><Badge tone="success">Platform Admin</Badge></div><div className="platform-user"><span className="platform-avatar">{user?.full_name?.split(' ').map((part) => part[0]).slice(0,2).join('').toUpperCase() || 'PA'}</span><div><strong>{user?.full_name || 'Platform Owner'}</strong><small>Platform Owner</small></div><button className="text-button" onClick={logout}>Sign out</button></div></header>
    <aside className="platform-sidebar"><a className="platform-nav-link platform-nav-link--active" href="?screen=platform-clinics"><Icon name="building" size={17}/>Clinics</a><a className="platform-nav-link" href="?screen=platform-activity"><Icon name="history" size={17}/>Platform Activity</a><small>ClinicFlow Multi-Clinic Platform</small></aside>
    <main className="platform-main"><div className="platform-page-heading"><div><h1>Clinics</h1><p>Manage clinic onboarding and availability across the platform.</p></div><Button onClick={() => { setError(''); setModalOpen(true); }} icon={<Icon name="plus" size={16}/>}>Create Clinic</Button></div>
      {error && <p className="form-alert" role="alert">{error}</p>}{notice && <p className="inline-notice" role="status">{notice}</p>}
      <div className="stat-grid platform-stats"><StatCard label="Total Clinics" value={stats.total ?? '—'} detail="On ClinicFlow" icon="building"/><StatCard label="Active" value={stats.active ?? '—'} detail="Live on platform" icon="check" tone="green"/><StatCard label="Pending" value={stats.pending ?? '—'} detail="Awaiting owner setup" icon="clock" tone="orange"/><StatCard label="Inactive" value={stats.inactive ?? '—'} detail="Temporarily paused" icon="lock" tone="slate"/></div>
      <Card className="platform-clinic-table"><div className="platform-directory-heading"><h2>Clinic directory</h2><p>View and manage clinics on the platform.</p></div><div className="platform-filter-bar"><label className="staff-search"><Icon name="search" size={16}/><input aria-label="Search clinics" placeholder="Search by clinic ID, name, or city…" value={search} onChange={(event) => { setSearch(event.target.value); setOffset(0); }}/></label><label className="sr-only" htmlFor="platform-status">Filter by clinic status</label><select id="platform-status" className="filter-select" value={status} onChange={(event) => { setStatus(event.target.value); setOffset(0); }}><option value="">All Statuses</option><option value="active">Active</option><option value="pending">Pending</option><option value="inactive">Inactive</option></select></div>
        {loading ? <div className="empty-state" role="status">Loading clinics…</div> : pageData.items.length ? <><div className="platform-clinic-columns" aria-hidden="true"><span>Clinic</span><span>City</span><span>Doctors</span><span>Patients</span><span>Status</span><span>Actions</span></div><div className="platform-clinic-list">{pageData.items.map((row) => <article className="platform-clinic-row" key={row.id}><div className="platform-clinic-name"><strong>{row.name}</strong><small>#{row.slug} · {row.registration_number || 'Registration pending'}</small></div><div className="platform-clinic-meta platform-clinic-city"><small>City</small><span>{[row.city, row.state].filter(Boolean).join(', ') || '—'}</span></div><div className="platform-clinic-meta platform-clinic-doctors"><small>Doctors</small><span>{row.doctor_count}</span></div><div className="platform-clinic-meta platform-clinic-patients"><small>Patients</small><span>{row.patient_count.toLocaleString()}</span></div><Badge tone={statusTone[row.status] || 'neutral'}>{showStatus(row.status)}</Badge><div className="platform-row-actions"><button className="text-button" onClick={() => setNotice(`${row.name} · ${row.owner_email || 'No owner contact'} · ${row.timezone}`)}>Details</button>{row.status === 'pending' ? <button className="text-button text-button--danger" onClick={() => toggleStatus(row)}>Deactivate</button> : <button className={`text-button${row.status === 'active' ? ' text-button--danger' : ''}`} onClick={() => toggleStatus(row)}>{row.status === 'active' ? 'Deactivate' : row.owner_setup_pending ? 'Resume setup' : 'Activate'}</button>}</div></article>)}</div><div className="platform-pagination"><span>Showing {offset + 1}–{Math.min(offset + pageData.items.length, pageData.total)} of {pageData.total} clinics</span><div><Button size="small" variant="outline" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - limit))}>Previous</Button><span>Page {currentPage} of {pageCount}</span><Button size="small" variant="outline" disabled={offset + limit >= pageData.total} onClick={() => setOffset(offset + limit)}>Next</Button></div></div></> : <div className="empty-state">{search || status ? 'No clinics match these filters.' : 'No clinics have been created yet.'}</div>}</Card>
    </main>
    <Modal open={modalOpen} title="Create a clinic" onClose={() => setModalOpen(false)}><form className="form-grid platform-create-form" onSubmit={createClinic}><Field id="new-clinic-name" label="Clinic name" required value={clinic.name} onChange={(event) => setClinic({ ...clinic, name: event.target.value })}/><Field id="new-clinic-reg" label="Registration number" required value={clinic.registration_number} onChange={(event) => setClinic({ ...clinic, registration_number: event.target.value })}/><Field id="new-clinic-city" label="City" required value={clinic.city} onChange={(event) => setClinic({ ...clinic, city: event.target.value })}/><Field id="new-clinic-state" label="State / region" required value={clinic.state} onChange={(event) => setClinic({ ...clinic, state: event.target.value })}/><Field id="new-clinic-phone" label="Clinic phone" type="tel" required value={clinic.phone_number} onChange={(event) => setClinic({ ...clinic, phone_number: event.target.value })}/><label className="field"><span className="field__label">Timezone</span><select className="field__input" value={clinic.timezone} onChange={(event) => setClinic({ ...clinic, timezone: event.target.value })}><option value="Asia/Kolkata">Asia/Kolkata</option><option value="UTC">UTC</option><option value="America/New_York">America/New_York</option><option value="Europe/London">Europe/London</option></select></label><Field id="clinic-owner-email" label="Clinic owner email" type="email" required value={clinic.owner_email} onChange={(event) => setClinic({ ...clinic, owner_email: event.target.value })}/><p className="field__hint">The new clinic remains pending until its clinic admin accepts a private, 72-hour invitation.</p><div className="modal__actions"><Button variant="secondary" type="button" onClick={() => setModalOpen(false)}>Cancel</Button><Button type="submit" disabled={saving}>{saving ? 'Creating…' : 'Create Clinic'}</Button></div></form></Modal>
  </div>;
}
