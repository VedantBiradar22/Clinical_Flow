import { useLiveRevision } from '../../lib/useLiveRevision.js';
import '../../styles/doctor.css';
import { useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { apiRequest, getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const demoVisits = [
  { date: 'Nov 18, 2026', title: 'Cardiology Follow-up', doctor: 'Dr. Ananya Rao, MD', note: 'Reports improved blood pressure readings with no dizziness or ankle swelling.', summary: 'Continue the clinician-reviewed care plan and repeat the recommended follow-up.' },
  { date: 'Sep 4, 2026', title: 'General Medicine', doctor: 'Dr. Vikram Sharma, MD', note: 'Presented with mild tension headaches after work travel.', summary: 'Hydration and ergonomic adjustments were discussed.' },
];

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Date unavailable' : new Intl.DateTimeFormat('en-IN', { dateStyle: 'long', timeStyle: 'short' }).format(date);
}

function displayStatus(value = '') {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function NoteField({ label, value }) {
  return value ? <div><strong>{label}</strong><p>{value}</p></div> : null;
}

export default function PatientRecordPage() {
  const authUser = getAuthUser();
  const role = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const patientId = new URLSearchParams(window.location.search).get('patientId');
  const [record, setRecord] = useState(null);
  const [patients, setPatients] = useState([]);
  const [patientSearch, setPatientSearch] = useState('');
  const [directoryLoading, setDirectoryLoading] = useState(!patientId && !demoMode);
  const [directoryError, setDirectoryError] = useState('');
  const [loading, setLoading] = useState(Boolean(patientId) && !demoMode);
  const [error, setError] = useState('');
  const [retryKey, setRetryKey] = useState(0);

  const liveRevision = useLiveRevision(!demoMode && role === 'doctor');

  useEffect(() => {
    if (demoMode || !getAccessToken() || !patientId) return undefined;
    const controller = new AbortController();
    if (!record) setLoading(true);
    setError('');
    apiRequest(`/patients/${encodeURIComponent(patientId)}/record`, { signal: controller.signal })
      .then(setRecord)
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setError(loadError.message || 'We could not load this patient record.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [demoMode, patientId, retryKey, liveRevision]);

  useEffect(() => {
    if (demoMode || patientId) return undefined;
    if (!getAccessToken()) {
      setDirectoryLoading(false);
      setDirectoryError('Sign in with a doctor account to view assigned patient records.');
      return undefined;
    }

    const controller = new AbortController();
    setDirectoryLoading(true);
    setDirectoryError('');
    apiRequest('/doctor/patients?limit=100', { signal: controller.signal })
      .then((result) => setPatients(result.items || []))
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') {
          setDirectoryError(loadError.message || 'We could not load your assigned patients.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setDirectoryLoading(false);
      });
    return () => controller.abort();
  }, [demoMode, patientId, retryKey, liveRevision]);

  const shownPatients = patients.filter((patient) =>
    `${patient.patient_name} ${patient.email} ${patient.phone_number}`
      .toLowerCase()
      .includes(patientSearch.trim().toLowerCase()),
  );

  if (role !== 'doctor') return <main className="access-denied"><h1>Doctor access required</h1><p>Clinical patient records are available only to authorized care team members.</p><Button href={`?screen=${role === 'patient' ? 'patient-dashboard' : role === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;

  if (!demoMode) {
    const patient = record?.patient;
    const visits = record?.visit_history || [];
    return <DashboardLayout role="doctor" active="patient-record" userName={authUser?.full_name || 'Doctor'} subtitle="Patient Records" contextLink="?screen=doctor-dashboard" contextLabel="Back to Queue">
      <PageHeader
        title={patient?.full_name || 'Patient records'}
        description={patient ? `${patient.email} · ${patient.phone_number}` : 'Patients with appointments assigned to your care.'}
        action={<div className="patient-record-page-actions">{patientId && <Button href="?screen=patient-record" variant="secondary">All My Patients</Button>}<Button href="?screen=doctor-dashboard#appointments" variant="secondary">Return to Queue</Button></div>}
      />
      {!patientId && <Card className="panel patient-directory-panel">
        <div className="panel__heading"><div><h2>My Patients</h2><p>Records are limited to patients with an appointment assigned to you.</p></div><span className="muted">{directoryLoading ? 'Loading…' : `${patients.length} patient${patients.length === 1 ? '' : 's'}`}</span></div>
        <label className="search-control patient-directory-search">
          <span className="sr-only">Search assigned patients</span>
          <input placeholder="Search by name, email, or phone…" value={patientSearch} onChange={(event) => setPatientSearch(event.target.value)} />
        </label>
        {directoryError && <div className="form-alert form-alert--error" role="alert">{directoryError} <button className="text-button" type="button" onClick={() => setRetryKey((key) => key + 1)}>Try again</button></div>}
        {directoryLoading && <div className="empty-state" role="status">Loading your clinic-scoped patient list…</div>}
        {!directoryLoading && !directoryError && shownPatients.length === 0 && <div className="empty-state"><strong>{patients.length ? 'No patients match this search' : 'No assigned patient records yet'}</strong>{patients.length ? 'Try a different name, email, or phone number.' : 'Patients will appear after an appointment has been assigned to your doctor account.'}</div>}
        {!directoryLoading && shownPatients.length > 0 && <div className="patient-directory-list">
          {shownPatients.map((item) => <article className="patient-directory-item" key={item.patient_id}>
            <div><h3>{item.patient_name}</h3><p>{item.email} · {item.phone_number}</p><span>{item.visit_count} visit{item.visit_count === 1 ? '' : 's'} · Last visit {formatDate(item.last_visit_at_utc)}</span></div>
            <Button size="small" variant="secondary" href={`?screen=patient-record&patientId=${encodeURIComponent(item.patient_id)}`}>Open record</Button>
          </article>)}
        </div>}
      </Card>}
      {error && <div className="form-alert form-alert--error" role="alert">{error} <button className="text-button" type="button" onClick={() => setRetryKey((key) => key + 1)}>Try again</button></div>}
      {loading && <Card className="panel clinic-loading" role="status">Loading the clinic-scoped patient record…</Card>}
      {!loading && patient && <div className="content-grid patient-record-grid">
        <div className="section-stack">
          <Card className="panel history-panel" id="history">
            <div className="panel__heading"><div><h2>Medical History Timeline</h2><p>Visit details and notes available to this care team.</p></div><span className="muted">{visits.length} recorded visit{visits.length === 1 ? '' : 's'}</span></div>
            {visits.length ? <div className="visit-timeline">{visits.map((visit) => <article className="visit-item" key={visit.appointment_id}>
              <span className="visit-item__dot" />
              <div className="visit-item__heading"><h3>{formatDate(visit.appointment_at_utc)} · {visit.specialization}</h3><span>{visit.doctor_name} · {visit.reference_code}</span></div>
              <p><StatusBadge status={displayStatus(visit.status)} /></p>
              {visit.reason && <p><strong>Reason for visit:</strong> {visit.reason}</p>}
              {visit.clinical_note ? <div className="ai-summary-card"><span>Clinical note · {displayStatus(visit.clinical_note.status)}</span>
                <NoteField label="Chief complaint" value={visit.clinical_note.chief_complaint} />
                <NoteField label="Symptoms" value={visit.clinical_note.patient_symptoms} />
                <NoteField label="Examination" value={visit.clinical_note.examination_findings} />
                <NoteField label="Assessment" value={visit.clinical_note.assessment} />
                <NoteField label="Treatment plan" value={visit.clinical_note.treatment_plan} />
                <NoteField label="Follow-up" value={visit.clinical_note.follow_up_recommendations} />
                {visit.clinical_note.ai_summary && <NoteField label="AI draft / summary" value={visit.clinical_note.ai_summary} />}
              </div> : <p className="field__hint">No clinical note has been recorded for this visit.</p>}
            </article>)}</div> : <div className="empty-state"><strong>No visits recorded</strong>Appointments assigned to this patient will appear here.</div>}
          </Card>
        </div>
        <aside className="section-stack">
          {record.current_appointment && <Card className="panel current-appointment-card"><div className="panel__heading"><h2>Current Appointment</h2><StatusBadge status={displayStatus(record.current_appointment.status)} /></div><h3>{record.current_appointment.specialization}</h3><p>{formatDate(record.current_appointment.appointment_at_utc)}</p><p>{record.current_appointment.reference_code}</p>{record.current_appointment.reason && <p>{record.current_appointment.reason}</p>}<Button href={`?screen=clinical-notes&appointmentId=${encodeURIComponent(record.current_appointment.appointment_id)}`}>Open Clinical Note</Button></Card>}
          <Card className="panel patient-contact"><h2>Patient Contact</h2><p>{patient.email}</p><p>{patient.phone_number}</p><span className="field__hint">Contact information is shown only to the treating care team.</span></Card>
        </aside>
      </div>}
    </DashboardLayout>;
  }

  return <DashboardLayout role="doctor" active="patient-record" userName={authUser?.full_name || 'Dr. Vikram Sharma'} subtitle="General Medicine">
    <PageHeader title="Patient record · Sample" description="Fictional preview patient record. Sign in and open a record from your assigned queue for clinic data." />
    <div className="section-stack">{demoVisits.map((visit) => <Card className="panel" key={visit.date}><span className="eyebrow">{visit.date}</span><h2>{visit.title}</h2><p>{visit.doctor}</p><p>{visit.note}</p><div className="ai-summary-card"><span>Sample clinician summary</span><p>{visit.summary}</p></div></Card>)}</div>
  </DashboardLayout>;
}
