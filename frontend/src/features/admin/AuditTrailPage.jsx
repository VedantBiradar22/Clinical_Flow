import '../../styles/admin.css';
import { useEffect, useMemo, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import DataTable from '../../components/ui/DataTable.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const demoEvents = [
  { id: 'EVT-9008', time: 'Dec 6, 2026 · 11:42 AM', actor: 'Priya Verma', action: 'Queue status changed', resource: 'Appointment · APT-4821', result: 'Success' },
  { id: 'EVT-9007', time: 'Dec 6, 2026 · 11:30 AM', actor: 'Dr. Vikram Sharma', action: 'Clinical note approved', resource: 'Clinical Note · NOTE-318', result: 'Success' },
  { id: 'EVT-9006', time: 'Dec 6, 2026 · 10:58 AM', actor: 'Anita Rao', action: 'Staff profile updated', resource: 'Staff · ST-008', result: 'Success' },
];

function mapEvent(event) {
  const action = event.action.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
  const resource = `${event.resource_type.replaceAll('_', ' ')} · ${event.resource_id.slice(0, 12)}`;
  return {
    id: event.id,
    time: new Date(event.created_at).toLocaleString(),
    actor: event.actor_user_id ? `Staff · ${event.actor_user_id.slice(0, 8)}` : 'System',
    action,
    resource,
    result: event.outcome === 'denied' ? 'Blocked' : 'Success',
  };
}

export default function AuditTrailPage() {
  const authUser = getAuthUser();
  const role = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const [search, setSearch] = useState('');
  const [events, setEvents] = useState(() => demoMode ? demoEvents : []);
  const [loading, setLoading] = useState(!demoMode);
  const [error, setError] = useState('');
  const userName = authUser?.full_name || (demoMode ? 'Anita Rao' : 'Clinic Admin');

  useEffect(() => {
    if (demoMode || !getAccessToken()) return undefined;
    const controller = new AbortController();
    setLoading(true);
    apiRequest('/admin/audit-events?limit=100', { signal: controller.signal })
      .then((rows) => setEvents(rows.map(mapEvent)))
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setError(loadError.message);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [demoMode]);

  const filtered = useMemo(() => events.filter((event) => `${event.id} ${event.actor} ${event.action} ${event.resource} ${event.result}`.toLowerCase().includes(search.trim().toLowerCase())), [events, search]);

  if (role !== 'admin') return <main className="access-denied"><h1>Administrator access required</h1><p>Audit events contain security-sensitive information.</p><Button href="?screen=admin-dashboard">Return to dashboard</Button></main>;

  const rows = filtered.map((event) => ({
    id: event.id,
    cells: [event.time, event.actor, event.action, event.resource, <Badge tone={event.result === 'Success' ? 'success' : 'danger'} key={`${event.id}-result`}>{event.result}</Badge>],
  }));
  return <DashboardLayout role="admin" active="audit-trail" userName={userName} subtitle="Clinic Admin" contextLink="?screen=admin-dashboard" contextLabel="Back to Dashboard">
    <PageHeader eyebrow="Security & Compliance" title="Audit Trail" description="Review staff and system actions recorded for this clinic." />
    {demoMode && <p className="inline-notice" role="status">Preview events only. Sign in as a clinic administrator to load the clinic’s append-only audit records.</p>}
    {error && <p className="form-alert" role="alert">{error}</p>}
    <div className="card table-panel"><div className="table-panel__head"><div><h2>Recent activity</h2><p>Clinical note text and patient details are excluded from this view.</p></div><label className="search-control"><Icon name="search" size={15} /><span className="sr-only">Search audit events</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search actor, action, or reference…" /></label></div>{loading ? <div className="empty-state" role="status">Loading this clinic’s audit history…</div> : rows.length ? <DataTable caption="Audit trail events" columns={['Timestamp', 'Actor', 'Action', 'Record reference', 'Result']} rows={rows} /> : <div className="empty-state"><strong>{error ? 'Audit history could not be loaded' : 'No events match your search'}</strong>{error ? 'Check the API and retry.' : 'Try another action or reference.'}</div>}<div className="table-panel__foot"><span>{filtered.length} recent event{filtered.length === 1 ? '' : 's'}</span><span>Clinic-scoped · append-only · read-only</span></div></div>
  </DashboardLayout>;
}
