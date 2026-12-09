import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Card from '../../components/ui/Card.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const demoVisits = [
  { date: 'Nov 18, 2026', type: 'Cardiology Follow-up', doctor: 'Dr. Ananya Rao', summary: 'Blood pressure readings improved. Continue the existing care plan and attend the scheduled follow-up.' },
  { date: 'Sep 4, 2026', type: 'General Medicine', doctor: 'Dr. Vikram Sharma', summary: 'Visit for tension headaches. Hydration and ergonomic adjustments were discussed.' },
  { date: 'Jun 12, 2026', type: 'Annual Physical', doctor: 'Dr. Maya Patel', summary: 'Routine preventive visit completed. Follow the clinician-provided care instructions.' },
];

export default function PatientMedicalHistoryPage() {
  const authUser = getAuthUser();
  const role = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const visits = demoMode ? demoVisits : [];

  if (role !== 'patient') return <main className="access-denied"><h1>Patient account required</h1><p>This view is for a patient's own visit history. Staff should use the patient record workspace.</p><Card className="panel"><a href={`?screen=${role === 'doctor' ? 'doctor-dashboard' : role === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}>Return to your dashboard</a></Card></main>;

  return <DashboardLayout role="patient" active="patient-medical-history" userName={authUser?.full_name || (demoMode ? 'Rahul Menon' : 'Patient')} subtitle="Patient Account" contextLink="?screen=patient-dashboard" contextLabel="Back to Dashboard">
    <PageHeader title="Medical History" description="Review visit summaries and care information shared with your patient account." />
    {!demoMode && <p className="inline-notice" role="status">Your clinic-specific history will load from the authenticated API after database integration. Demo visit summaries are hidden for signed-in users.</p>}
    <div className="section-stack">
      {visits.length ? visits.map((visit) => <Card className="panel" key={`${visit.date}-${visit.type}`}><div className="panel__heading"><div><span className="eyebrow">{visit.date}</span><h2>{visit.type}</h2><p>{visit.doctor}</p></div></div><p>{visit.summary}</p><p className="field__hint">Patient-facing summary. Contact your clinic if you need the complete record.</p></Card>) : <Card className="panel empty-state"><strong>Your visit history will appear here</strong>Only records associated with your authenticated patient account and clinic will be shown.</Card>}
    </div>
  </DashboardLayout>;
}
