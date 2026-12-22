import '../../styles/admin.css';
import { useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';

const emptySettings = { name: '', registration_number: '', city: '', state: '', phone_number: '', owner_email: '', timezone: 'Asia/Kolkata', status: 'active' };
const demoSettings = { ...emptySettings, name: 'Sunrise Family Clinic', registration_number: 'CLN-102', city: 'Pune', state: 'Maharashtra', phone_number: '+91 20 2345 6789', owner_email: 'admin@sunrisefamily.example' };

export default function ClinicSettingsPage() {
  const user = getAuthUser();
  const preview = import.meta.env.DEV && !getAccessToken();
  const [form, setForm] = useState(preview ? demoSettings : emptySettings);
  const [loading, setLoading] = useState(Boolean(getAccessToken()));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    if (!getAccessToken()) return undefined;
    const controller = new AbortController();
    apiRequest('/clinic/settings', { signal: controller.signal })
      .then((settings) => setForm({ ...emptySettings, ...settings }))
      .catch((reason) => { if (reason.name !== 'AbortError') setError(reason.message); })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, []);

  async function save(event) {
    event.preventDefault(); setError(''); setNotice('');
    if (preview) { setNotice('Preview only. Sign in as a clinic administrator to save changes.'); return; }
    setSaving(true);
    try {
      const result = await apiRequest('/clinic/settings', { method: 'PATCH', body: {
        name: form.name, registration_number: form.registration_number || null,
        city: form.city || null, state: form.state || null,
        phone_number: form.phone_number || null, owner_email: form.owner_email || null,
        timezone: form.timezone,
      } });
      setForm({ ...emptySettings, ...result }); setNotice('Clinic settings saved.');
    } catch (reason) { setError(reason.message); }
    finally { setSaving(false); }
  }

  if (user && user.role !== 'admin') return <main className="access-denied"><h1>Clinic administrator access required</h1><Button href="?screen=clinic-dashboard">Return to clinic overview</Button></main>;

  return <DashboardLayout role="admin" active="clinic-settings" userName={user?.full_name || 'Dr. Aditi Kulkarni'} subtitle="Clinic Admin">
    <PageHeader title="Clinic Settings" description="Manage clinic identity, contact details, and local operating time." />
    {preview && <p className="inline-notice" role="status">Preview data only · Saved changes require an authenticated clinic administrator.</p>}
    {error && <p className="form-alert" role="alert">{error}</p>}{notice && <p className="inline-notice" role="status">{notice}</p>}
    {loading ? <div className="clinic-loading" role="status">Loading clinic settings…</div> : <div className="clinic-settings-stack">
      <Card className="panel clinic-settings-panel"><div className="settings-card-heading"><div><h2>Clinic Information</h2><p>These details appear in staff workspaces and appointment communications.</p></div><span className="clinic-settings-icon"><Icon name="building" size={18}/></span></div>
        <form className="clinic-settings-form" onSubmit={save}>
          <Field id="clinic-name" label="Clinic name" required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })}/>
          <Field id="clinic-reg" label="Registration number" value={form.registration_number || ''} onChange={(event) => setForm({ ...form, registration_number: event.target.value })}/>
          <Field id="clinic-city" label="City" value={form.city || ''} onChange={(event) => setForm({ ...form, city: event.target.value })}/>
          <Field id="clinic-state" label="State / region" value={form.state || ''} onChange={(event) => setForm({ ...form, state: event.target.value })}/>
          <Field id="clinic-phone" label="Clinic phone" type="tel" value={form.phone_number || ''} onChange={(event) => setForm({ ...form, phone_number: event.target.value })}/>
          <Field id="clinic-email" label="Clinic contact email" type="email" value={form.owner_email || ''} onChange={(event) => setForm({ ...form, owner_email: event.target.value })}/>
          <label className="field"><span className="field__label">Clinic timezone</span><select className="field__input" value={form.timezone} onChange={(event) => setForm({ ...form, timezone: event.target.value })}><option value="Asia/Kolkata">India Standard Time (Asia/Kolkata)</option><option value="UTC">Coordinated Universal Time (UTC)</option><option value="America/New_York">Eastern Time (America/New_York)</option><option value="America/Los_Angeles">Pacific Time (America/Los_Angeles)</option><option value="Europe/London">London (Europe/London)</option></select></label>
          <div className="clinic-settings-actions"><Button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save Clinic Settings'}</Button></div>
        </form>
      </Card>
      <Card className="panel clinic-settings-panel"><div className="settings-card-heading"><div><h2>Access & Data Isolation</h2><p>Clinic access follows your assigned account role.</p></div><span className="clinic-settings-icon"><Icon name="shield" size={18}/></span></div><div className="security-summary"><strong>{form.name || 'Current clinic'}</strong><p>Clinic records are scoped on the server to the clinic in your signed-in session. Clinic-wide changes are recorded in Audit Logs.</p><a href="?screen=audit-logs">Review audit logs →</a></div></Card>
    </div>}
  </DashboardLayout>;
}
