import { useLiveRevision } from '../../lib/useLiveRevision.js';
import '../../styles/patient.css';
import { useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const demoVisits = [
  { date: 'Nov 18, 2026', type: 'Cardiology Follow-up', doctor: 'Dr. Ananya Rao', summary: 'Blood pressure readings improved. Continue the existing care plan and attend the scheduled follow-up.' },
  { date: 'Sep 4, 2026', type: 'General Medicine', doctor: 'Dr. Vikram Sharma', summary: 'Visit for tension headaches. Hydration and ergonomic adjustments were discussed.' },
  { date: 'Jun 12, 2026', type: 'Annual Physical', doctor: 'Dr. Maya Patel', summary: 'Routine preventive visit completed. Follow the clinician-provided care instructions.' },
];

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Date unavailable' : new Intl.DateTimeFormat('en-IN', { dateStyle: 'long', timeStyle: 'short' }).format(date);
}

function titleStatus(value = '') {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function VisitCard({ visit }) {
  const note = visit.clinical_note;
  const summary = note?.ai_summary || note?.assessment || note?.treatment_plan;
  return <Card className="panel">
    <div className="panel__heading"><div><span className="eyebrow">{formatDate(visit.appointment_at_utc)}</span><h2>{visit.specialization} visit</h2><p>{visit.doctor_name} · Reference {visit.reference_code}</p></div><StatusBadge status={titleStatus(visit.status)} /></div>
    {visit.reason && <p><strong>Reason for visit:</strong> {visit.reason}</p>}
    {summary ? <div><h3>Clinician summary</h3><p>{summary}</p></div> : <p className="field__hint">No clinician-reviewed summary has been shared for this visit yet.</p>}
    {note?.treatment_plan && note.treatment_plan !== summary && <div><h3>Care plan</h3><p>{note.treatment_plan}</p></div>}
    {note?.follow_up_recommendations && <div><h3>Follow-up</h3><p>{note.follow_up_recommendations}</p></div>}
    <p className="field__hint">This view shows only notes your clinician has approved for sharing. Contact your clinic if you need help understanding your record.</p>
  </Card>;
}

export default function PatientMedicalHistoryPage() {
  const authUser = getAuthUser();
  const role = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const [record, setRecord] = useState(null);
  const [loading, setLoading] = useState(!demoMode);
  const [error, setError] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);

  const liveRevision = useLiveRevision(!demoMode && role === 'patient');

  useEffect(() => {
    if (demoMode || !getAccessToken()) return undefined;
    const controller = new AbortController();
    if (!record) setLoading(true);
    setError('');
    apiRequest('/patients/record', { signal: controller.signal })
      .then(setRecord)
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setError(loadError.message || 'We could not load your medical history.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [demoMode, refreshKey, liveRevision]);

  if (role !== 'patient') return <main className="access-denied"><h1>Patient account required</h1><p>This view is for a patient's own visit history. Staff should use the patient record workspace.</p><Card className="panel"><a href={`?screen=${role === 'doctor' ? 'doctor-dashboard' : role === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}>Return to your dashboard</a></Card></main>;

  const visits = demoMode ? demoVisits : record?.visit_history || [];
  return <DashboardLayout role="patient" active="patient-medical-history" userName={record?.patient?.full_name || authUser?.full_name || (demoMode ? 'Rahul Menon' : 'Patient')} subtitle="Patient Account" contextLink="?screen=patient-dashboard" contextLabel="Back to Dashboard">
    <PageHeader title="Medical History" description="Review clinician-approved visit summaries and care information shared with your patient account." />
    {demoMode && <p className="inline-notice" role="status">Sample preview data · Sign in with a patient account to see your own clinic history.</p>}
    {error && <div className="form-alert form-alert--error" role="alert">{error} <button className="text-button" type="button" onClick={() => setRefreshKey((key) => key + 1)}>Try again</button></div>}
    {loading ? <Card className="panel clinic-loading" role="status">Loading your medical history…</Card> : <div className="section-stack">
      {visits.length ? visits.map((visit) => demoMode
        ? <Card className="panel" key={`${visit.date}-${visit.type}`}><div className="panel__heading"><div><span className="eyebrow">{visit.date}</span><h2>{visit.type}</h2><p>{visit.doctor}</p></div></div><p>{visit.summary}</p><p className="field__hint">Sample patient-facing summary.</p></Card>
        : <VisitCard key={visit.appointment_id} visit={visit} />)
        : <Card className="panel empty-state"><strong>No visit history yet</strong>Completed visits and clinician-approved summaries will appear here after your clinic records them.<div><Button href="?screen=booking">Book an Appointment</Button></div></Card>}
    </div>}
  </DashboardLayout>;
}
