import '../../styles/multiclinic.css';
import { useEffect, useState } from 'react';
import ClinicLogo from '../../components/brand/ClinicLogo.jsx';
import Button from '../../components/ui/Button.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import { apiRequest, saveAuthSession } from '../../lib/apiClient.js';

export default function AcceptInvitationPage() {
  const token = new URLSearchParams(window.location.search).get('token') || '';
  const [invitation, setInvitation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ full_name: '', phone_number: '', password: '', confirm: '', specialization: '' });
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!token) { setError('This invitation link is missing its private token.'); setLoading(false); return undefined; }
    const controller = new AbortController();
    apiRequest(`/auth/invitations/${encodeURIComponent(token)}`, { signal: controller.signal })
      .then(setInvitation)
      .catch((reason) => { if (reason.name !== 'AbortError') setError(reason.message); })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [token]);

  async function accept(event) {
    event.preventDefault(); setError('');
    if (form.password.length < 12) { setError('Use at least 12 characters for your password.'); return; }
    if (form.password !== form.confirm) { setError('The passwords do not match.'); return; }
    setSaving(true);
    try {
      const session = await apiRequest('/auth/invitations/accept', { method: 'POST', body: {
        token, full_name: form.full_name, phone_number: form.phone_number,
        password: form.password, specialization: form.specialization || undefined,
      } });
      saveAuthSession(session); setDone(true);
      const screen = session.user.role === 'admin' ? 'clinic-dashboard' : session.user.role === 'doctor' ? 'doctor-dashboard' : 'receptionist-dashboard';
      window.setTimeout(() => window.location.assign(`?screen=${screen}`), 700);
    } catch (reason) { setError(reason.message); }
    finally { setSaving(false); }
  }

  const roleName = invitation?.role === 'admin' ? 'Clinic Admin' : invitation?.role?.[0]?.toUpperCase() + invitation?.role?.slice(1);
  return <main className="invitation-page"><section className="invitation-card"><header className="invitation-brand"><ClinicLogo/><span className={`invitation-status${invitation?.valid ? '' : ' invitation-status--expired'}`}>{loading ? 'Checking link' : invitation?.valid ? 'Valid link' : 'Expired'}</span></header>
    <span className="invitation-kicker"><Icon name="check" size={13}/> Clinic invitation</span>
    <h1>{done ? 'Your account is ready' : 'Accept your invitation'}</h1>
    {loading ? <p role="status">Checking this invitation…</p> : invitation?.valid ? <>
      <p className="invitation-description">You’ve been invited to join <strong>{invitation.clinic_name}</strong> as <strong>{roleName}</strong>.</p>
      <p className="invitation-email">Invitation sent to <strong>{invitation.email}</strong></p>
      {done ? <div className="invitation-success" role="status"><Icon name="check" size={20}/> Account activated. Taking you to your workspace…</div> : <form className="invitation-form" onSubmit={accept}>
        <Field id="invite-full-name" label="Full name" autoComplete="name" required value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })}/>
        <Field id="invite-phone" label="Phone number" type="tel" autoComplete="tel" placeholder="+919876543210" required value={form.phone_number} onChange={(event) => setForm({ ...form, phone_number: event.target.value })}/>
        {invitation.role === 'doctor' && <Field id="invite-specialty" label="Specialization" required value={form.specialization} onChange={(event) => setForm({ ...form, specialization: event.target.value })}/>}
        <Field id="invite-password" label="Create password" type="password" autoComplete="new-password" hint="Use at least 12 characters." required value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })}/>
        <Field id="invite-confirm" label="Confirm password" type="password" autoComplete="new-password" required value={form.confirm} onChange={(event) => setForm({ ...form, confirm: event.target.value })}/>
        {error && <p className="form-alert" role="alert">{error}</p>}
        <Button className="invitation-submit" type="submit" disabled={saving}>{saving ? 'Activating…' : 'Activate Account'}</Button>
      </form>}
    </> : <div className="invitation-expired"><p>{error || 'This invitation has expired or was already accepted.'}</p><a href="?screen=login">Back to sign in</a></div>}
  </section></main>;
}
