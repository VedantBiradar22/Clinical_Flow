import '../../styles/admin.css';
import { useEffect, useMemo, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import Modal from '../../components/ui/Modal.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatCard from '../../components/ui/StatCard.jsx';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';

const demoStaff = [
  { id: 'd1', full_name: 'Dr. Vikram Deshmukh', email: 'vikram.deshmukh@sunrisefamily.example', role: 'doctor', is_active: true },
  { id: 'd2', full_name: 'Dr. Meera Joshi', email: 'meera.joshi@sunrisefamily.example', role: 'doctor', is_active: true },
  { id: 'r1', full_name: 'Sneha Gokhale', email: 'sneha.gokhale@sunrisefamily.example', role: 'receptionist', is_active: true },
  { id: 'r2', full_name: 'Kiran Bhosale', email: 'kiran.bhosale@sunrisefamily.example', role: 'receptionist', is_active: true },
  { id: 'a1', full_name: 'Priya Nair', email: 'priya.nair@sunrisefamily.example', role: 'admin', is_active: true },
];

const labelRole = (role) => role === 'admin' ? 'Clinic Admin' : role[0].toUpperCase() + role.slice(1);

export default function StaffRolesPage() {
  const user = getAuthUser();
  const preview = import.meta.env.DEV && !getAccessToken();
  const [staff, setStaff] = useState(preview ? demoStaff : []);
  const [invitations, setInvitations] = useState([]);
  const [loading, setLoading] = useState(Boolean(getAccessToken()));
  const [query, setQuery] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({ email: '', role: 'doctor', specialization: '' });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!getAccessToken()) return undefined;
    const controller = new AbortController();
    Promise.all([
      apiRequest('/admin/staff?limit=100', { signal: controller.signal }),
      apiRequest('/admin/invitations', { signal: controller.signal }),
    ]).then(([members, invites]) => { setStaff(members); setInvitations(invites); })
      .catch((reason) => { if (reason.name !== 'AbortError') setError(reason.message); })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, []);

  const filtered = useMemo(() => staff.filter((member) => `${member.full_name} ${member.email} ${member.role}`.toLowerCase().includes(query.toLowerCase())), [staff, query]);
  const activeCount = staff.filter((person) => person.is_active).length;
  const countByRole = (role) => staff.filter((person) => person.role === role).length;

  async function inviteStaff(event) {
    event.preventDefault();
    if (preview) { setError('Sign in as a clinic administrator to send real invitations.'); return; }
    setBusy(true); setError(''); setNotice('');
    try {
      const result = await apiRequest('/admin/invitations', { method: 'POST', body: form });
      setInvitations((current) => [result, ...current]);
      setModalOpen(false); setForm({ email: '', role: 'doctor', specialization: '' });
      setNotice(result.delivery_sent ? `Invitation sent to ${result.email}.` : `Invitation created, but email delivery failed. Check Brevo settings and resend from the clinic admin tools.`);
    } catch (reason) { setError(reason.message); }
    finally { setBusy(false); }
  }

  async function updateRole(member, role) {
    const specialization = role === 'doctor' ? window.prompt('Doctor specialization (required)', '') : null;
    if (role === 'doctor' && specialization === null) return;
    try {
      const updated = await apiRequest(`/admin/staff/${member.id}/role`, { method: 'PATCH', body: { role, specialization: specialization || undefined } });
      setStaff((current) => current.map((row) => row.id === member.id ? updated : row));
      setNotice(`${member.full_name}'s role was updated.`); setError('');
    } catch (reason) { setError(reason.message); }
  }

  async function toggleStatus(member) {
    try {
      const updated = await apiRequest(`/admin/staff/${member.id}/status`, { method: 'PATCH', body: { is_active: !member.is_active } });
      setStaff((current) => current.map((row) => row.id === member.id ? updated : row));
      setNotice(`${member.full_name} is now ${updated.is_active ? 'active' : 'deactivated'}.`); setError('');
    } catch (reason) { setError(reason.message); }
  }

  if (user && user.role !== 'admin') return <main className="access-denied"><h1>Clinic administrator access required</h1><Button href="?screen=clinic-dashboard">Return to clinic overview</Button></main>;

  return <DashboardLayout role="admin" active="staff-roles" userName={user?.full_name || 'Dr. Aditi Kulkarni'} subtitle="Clinic Admin" searchPlaceholder="Search staff…">
    <PageHeader title="Staff & Roles" description="Manage clinic staff, invitations, and access roles." action={<Button onClick={() => { setError(''); setModalOpen(true); }} icon={<Icon name="plus" size={16} />}>Invite Staff</Button>} />
    {preview && <p className="inline-notice" role="status">Preview directory · Sign in as a clinic admin to invite staff or change access.</p>}
    {error && <p className="form-alert" role="alert">{error}</p>}{notice && <p className="inline-notice" role="status">{notice}</p>}
    <div className="stat-grid staff-stats"><StatCard label="Total Staff" value={preview ? 10 : staff.length} icon="users" tone="slate"/><StatCard label="Active" value={preview ? 7 : activeCount} icon="user" tone="green"/><StatCard label="Pending Invitations" value={preview ? 2 : invitations.filter((invite) => !invite.accepted_at && new Date(invite.expires_at) > new Date()).length} icon="mail" tone="orange"/><StatCard label="Doctors" value={preview ? 4 : countByRole('doctor')} icon="stethoscope"/><StatCard label="Receptionists" value={preview ? 3 : countByRole('receptionist')} icon="clipboard" tone="blue"/></div>
    <Card className="panel staff-table-panel">
      <div className="staff-directory-heading"><div><h2>Clinic Staff Directory</h2><p>Only staff assigned to the active clinic are shown.</p></div><label className="staff-search"><Icon name="search" size={16}/><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search name, email, or role" aria-label="Search staff directory"/></label></div>
      {loading ? <div className="empty-state" role="status">Loading staff directory…</div> : filtered.length ? <div className="staff-member-list">{filtered.map((member) => <article className="staff-member" key={member.id}><span className="staff-avatar">{member.full_name.split(' ').map((part) => part[0]).slice(0,2).join('').toUpperCase()}</span><div className="staff-member__identity"><strong>{member.full_name}</strong><small>{member.email}</small></div><label className="staff-role-select"><span className="sr-only">Role for {member.full_name}</span><select value={member.role} disabled={preview || member.id === user?.id} onChange={(event) => updateRole(member, event.target.value)}><option value="admin">Clinic Admin</option><option value="doctor">Doctor</option><option value="receptionist">Receptionist</option></select></label><Badge tone={member.is_active ? 'success' : 'neutral'}>{member.is_active ? 'Active' : 'Deactivated'}</Badge><Button size="small" variant="outline" disabled={preview || member.id === user?.id} onClick={() => toggleStatus(member)}>{member.is_active ? 'Deactivate' : 'Activate'}</Button></article>)}</div> : <div className="empty-state">{query ? 'No staff match your search.' : 'No clinic staff yet. Invite your first team member.'}</div>}
    </Card>
    <Card className="panel staff-invitations-panel"><div className="panel__heading"><div><h2>Invitations</h2><p>One-time links expire after 72 hours.</p></div></div>{invitations.length ? <div className="invitation-list">{invitations.map((invite) => <div className="invitation-row" key={invite.id}><strong>{invite.email}</strong><span>{labelRole(invite.role)}</span><Badge tone={invite.accepted_at ? 'success' : new Date(invite.expires_at) > new Date() ? 'warning' : 'neutral'}>{invite.accepted_at ? 'Accepted' : new Date(invite.expires_at) > new Date() ? 'Pending' : 'Expired'}</Badge></div>)}</div> : <div className="empty-state">No invitations to display.</div>}</Card>
    <Modal open={modalOpen} title="Invite clinic staff" onClose={() => setModalOpen(false)}><form className="form-grid" onSubmit={inviteStaff}><Field id="staff-invite-email" label="Email address" type="email" required value={form.email} onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))}/><label className="field"><span className="field__label">Clinic role</span><select className="field__input" value={form.role} onChange={(event) => setForm((current) => ({ ...current, role: event.target.value }))}><option value="doctor">Doctor</option><option value="receptionist">Receptionist</option><option value="admin">Clinic Admin</option></select></label>{form.role === 'doctor' && <Field id="staff-invite-specialization" label="Specialization" required value={form.specialization} onChange={(event) => setForm((current) => ({ ...current, specialization: event.target.value }))}/>}<p className="field__hint">The invited person creates their own password using a private, expiring link.</p><div className="modal__actions"><Button variant="secondary" type="button" onClick={() => setModalOpen(false)}>Cancel</Button><Button type="submit" disabled={busy}>{busy ? 'Sending…' : 'Send Invitation'}</Button></div></form></Modal>
  </DashboardLayout>;
}
