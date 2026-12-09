import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { getAccessToken, getAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const recordPatient = {
  name: 'Elena Rostova',
  id: 'CF-2841',
  age: 42,
  gender: 'Female',
  phone: '(555) 419-8230',
  allergy: 'Sulfa drugs',
};

const visits = [
  {
    date: 'Nov 18, 2026',
    title: 'Cardiology Follow-up',
    doctor: 'Dr. Ananya Rao, MD',
    note: 'Patient reports improved morning blood pressure readings (average 128/82 mmHg) with no dizziness or ankle swelling. Continued Lisinopril 10mg daily.',
    summary: 'Controlled essential hypertension on Lisinopril 10mg; asymptomatic. Plan: maintain current dosage and recheck metabolic panel in 3 months.',
  },
  {
    date: 'Sep 4, 2026',
    title: 'General Medicine',
    doctor: 'Dr. Vikram Sharma, MD',
    note: 'Presented with mild tension headaches over 5 days after work travel. Neurological exam normal; advised hydration and ergonomics review.',
    summary: 'Episodic tension-type headache without red-flag neurological signs. Plan: conservative hydration, posture breaks, as-needed ibuprofen.',
  },
  {
    date: 'Jun 12, 2026',
    title: 'Annual Physical',
    doctor: 'Dr. Maya Patel, MD',
    note: 'Wellness exam completed. Fasting lipid panel and A1C were within normal limits. Recommended routine aerobic exercise.',
    summary: 'Routine annual exam unremarkable; labs normal (A1C 5.3%). Preventive care is up to date.',
  },
];

export default function PatientRecordPage() {
  const authUser = getAuthUser();
  const role = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();

  if (role !== 'doctor') {
    return <main className="access-denied"><h1>Doctor access required</h1><p>Clinical patient records are available only to authorized care team members.</p><Button href={`?screen=${role === 'patient' ? 'patient-dashboard' : role === 'admin' ? 'admin-dashboard' : 'receptionist-dashboard'}`}>Return to dashboard</Button></main>;
  }

  if (!demoMode) {
    return <DashboardLayout role="doctor" active="patient-record" userName={authUser?.full_name || 'Doctor'} subtitle="Patient Records"><section className="card panel"><h1>Patient record</h1><p className="field__hint">The authenticated patient record will load from the clinic-scoped API after database integration. Shared sample records are hidden for signed-in staff.</p></section></DashboardLayout>;
  }

  return (
    <DashboardLayout
      role="doctor"
      active="patient-record"
      userName={authUser?.full_name || 'Dr. Vikram Sharma'}
      subtitle="General Medicine"
    >
      <header className="patient-record-head">
        <div className="patient-record-identity">
          <span className="avatar avatar--record">ER</span>

          <div>
            <h1>{recordPatient.name}</h1>
            <span className="badge badge--neutral">
              Patient ID: #{recordPatient.id}
            </span>

            <div className="patient-record-meta">
              <span>Age: {recordPatient.age}</span>
              <span>Gender: {recordPatient.gender}</span>
              <span>
                <Icon name="phone" size={15} />
                {recordPatient.phone}
              </span>
            </div>

            <p className="allergy-warning">Allergy: {recordPatient.allergy}</p>
          </div>
        </div>

        <div className="patient-record-actions">
          <Button href="?screen=clinical-notes">Start New Consultation</Button>
          <Button
            href="?screen=clinical-notes"
            variant="secondary"
            icon={<Icon name="note" size={15} />}
          >
            Add Clinical Note
          </Button>
          <a href="#history">View Appointment History</a>
        </div>
      </header>

      <div className="content-grid patient-record-grid">
        <div className="section-stack">
          <Card className="panel history-panel" id="history">
            <div className="panel__heading">
              <h2>Medical History Timeline</h2>
              <span className="muted">{visits.length} recorded visits</span>
            </div>

            <div className="visit-timeline">
              {visits.map((visit) => (
                <article className="visit-item" key={visit.date}>
                  <span className="visit-item__dot" />

                  <div className="visit-item__heading">
                    <h3>{visit.date} · {visit.title}</h3>
                    <span>{visit.doctor}</span>
                  </div>

                  <p>
                    <strong>Clinical Note:</strong> {visit.note}
                  </p>

                  <div className="ai-summary-card">
                    <span>
                      <Icon name="sparkle" size={15} />
                      AI Summary · Historical sample
                    </span>
                    <p>{visit.summary}</p>
                  </div>
                </article>
              ))}
            </div>
          </Card>

          <Card className="table-panel">
            <div className="table-panel__head">
              <h2>Previous Appointment History</h2>
            </div>

            <div className="table-wrap">
              <table className="data-table">
                <caption className="sr-only">Previous appointment history</caption>
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Doctor</th>
                    <th>Reason</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {visits.map((visit) => (
                    <tr key={visit.date}>
                      <td>{visit.date}</td>
                      <td>{visit.doctor.replace(', MD', '')}</td>
                      <td>{visit.title}</td>
                      <td><StatusBadge status="Completed" /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>

        <aside className="section-stack">
          <Card className="panel current-appointment-card">
            <div className="panel__heading">
              <h2>Current Appointment</h2>
              <StatusBadge status="Checked In" />
            </div>

            <h3>BP Medication Review</h3>
            <p>Today, Dec 6, 2026 · 11:00 AM</p>

            <div className="current-appointment-card__details">
              <div>
                <small>Queue Ticket</small>
                <strong>#Q-104</strong>
              </div>
              <div>
                <small>Exam Room</small>
                <strong>Room 4</strong>
              </div>
            </div>
          </Card>

          <Card className="panel vitals-card">
            <h2>Today's Vitals &amp; Medications</h2>

            <div className="vitals-grid">
              <div>
                <small>Blood Pressure</small>
                <strong>132/84</strong>
              </div>
              <div>
                <small>Heart Rate</small>
                <strong>74 bpm</strong>
              </div>
            </div>

            <div className="medication-row">
              <small>Active Medications</small>
              <strong>Lisinopril 10mg · Once daily</strong>
            </div>
          </Card>

          <Card className="panel patient-contact">
            <h2>Patient Contact</h2>
            <p>{recordPatient.phone}</p>
            <span className="badge badge--warning">
              Allergy alert · {recordPatient.allergy}
            </span>
          </Card>
        </aside>
      </div>
    </DashboardLayout>
  );
}
