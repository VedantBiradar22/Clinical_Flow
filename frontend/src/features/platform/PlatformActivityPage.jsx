import '../../styles/multiclinic.css';
import '../../styles/admin.css';
import { useEffect, useState } from 'react';
import ClinicLogo from '../../components/brand/ClinicLogo.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import { clearPlatformSession, getPlatformToken, getPlatformUser, platformApiRequest } from '../../lib/apiClient.js';

export default function PlatformActivityPage() {
  const [user, setUser] = useState(getPlatformUser());
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(Boolean(getPlatformToken()));
  const [error, setError] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);
  useEffect(() => {
    if (!getPlatformToken()) return undefined;
    const controller = new AbortController();
    setLoading(true); setError('');
    platformApiRequest('/platform/activity?limit=50', { signal: controller.signal })
      .then(setRows).catch((reason) => {
        if (reason.name !== 'AbortError') {
          setError(reason.message);
          if (!getPlatformToken()) { setUser(null); window.location.replace('?screen=platform-clinics'); }
        }
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [refreshKey]);
  function logout() { clearPlatformSession(); setUser(null); window.location.assign('?screen=platform-clinics'); }
  if (!getPlatformToken()) return <main className="platform-login-page"><Card className="platform-login-card"><ClinicLogo/><h1>Platform sign-in required</h1><p>Sign in to view platform activity.</p><Button href="?screen=platform-clinics">Go to sign in</Button></Card></main>;
  return <div className="platform-shell"><header className="platform-topbar"><div className="platform-brand"><ClinicLogo/><Badge tone="success">Platform Admin</Badge></div><div className="platform-user"><span className="platform-avatar">{user?.full_name?.split(' ').map((part) => part[0]).slice(0,2).join('').toUpperCase() || 'PA'}</span><div><strong>{user?.full_name || 'Platform Owner'}</strong><small>Platform Owner</small></div><button className="text-button" onClick={logout}>Sign out</button></div></header><aside className="platform-sidebar"><a className="platform-nav-link" href="?screen=platform-clinics"><Icon name="building" size={17}/>Clinics</a><a className="platform-nav-link platform-nav-link--active" href="?screen=platform-activity"><Icon name="history" size={17}/>Platform Activity</a><small>ClinicFlow Multi-Clinic Platform</small></aside><main className="platform-main"><div className="platform-page-heading"><div><h1>Platform Activity</h1><p>Read-only audit history for platform-level actions.</p></div><Button variant="secondary" onClick={() => setRefreshKey((key) => key + 1)} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh Activity'}</Button></div>{error && <p className="form-alert" role="alert">{error}</p>}<Card className="platform-clinic-table"><div className="staff-directory-heading"><div><h2>Event History</h2><p>Clinic creation, activation, and platform sign-ins</p></div><Badge tone="neutral">{rows.length} events</Badge></div>{loading ? <div className="empty-state" role="status">Loading platform activity…</div> : rows.length ? <div className="platform-clinic-list">{rows.map((row) => <article className="platform-clinic-row platform-activity-row" key={row.id}><div className="platform-clinic-name"><strong>{row.action.replaceAll('.', ' ')}</strong><small>{new Date(row.created_at).toLocaleString()}</small></div><div><small>Resource</small><span>{row.resource_type}</span></div><div className="platform-activity-resource"><small>Record</small><span>{row.resource_id}</span></div><div><small>Outcome</small><Badge tone={row.outcome === 'success' ? 'success' : 'warning'}>{row.outcome}</Badge></div></article>)}</div> : <div className="empty-state">No platform events yet.</div>}</Card></main></div>;
}
