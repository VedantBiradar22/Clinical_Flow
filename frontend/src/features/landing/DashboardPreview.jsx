import Badge from '../../components/ui/Badge.jsx';
import Icon from '../../components/ui/Icon.jsx';

const queue = [
  { ticket: '#Q-104', name: 'Elena Rostova', doctor: 'Dr. Sarah Chen', time: '09:30 AM', status: 'Checked In', tone: 'success' },
  { ticket: '#Q-105', name: 'Marcus Vance', doctor: 'Dr. Maya Patel', time: '09:45 AM', status: 'Waiting 8m', tone: 'warning' },
  { ticket: '#Q-106', name: 'Priya Nair', doctor: 'Exam Room 2', time: '10:00 AM', status: 'In Room', tone: 'info' },
];

export default function DashboardPreview() {
  return (
    <div className="preview-window" aria-label="ClinicFlow dashboard preview">
      <div className="preview-window__top">
        <span className="preview-brand"><span className="preview-brand__mark"><Icon name="pulse" size={14} /></span>Harborview Clinic · Live Desk</span>
        <Badge tone="success" dot>Live Sync</Badge>
      </div>
      <div className="preview-stats">
        <div><span>Appointments</span><strong>42</strong></div>
        <div><span>Avg. Wait</span><strong className="preview-stats__teal">9m</strong></div>
        <div><span>AI Notes</span><strong>18</strong></div>
      </div>
      <div className="preview-queue">
        <div className="preview-queue__heading"><span>Waiting Queue</span><span>3 active</span></div>
        {queue.map((patient) => (
          <div className="preview-queue__row" key={patient.ticket}>
            <div><strong>{patient.ticket} · {patient.name}</strong><span>{patient.time} · {patient.doctor}</span></div>
            <Badge tone={patient.tone}>{patient.status}</Badge>
          </div>
        ))}
      </div>
      <div className="preview-note">
        <div className="preview-note__title"><Icon name="sparkle" size={14} /> AI Clinical Summary · SOAP Draft <Badge tone="success">Ready</Badge></div>
        <p>Mild seasonal sinus congestion (4 days), afebrile. Plan: saline nasal rinse, follow up in 7 days if symptoms persist.</p>
      </div>
    </div>
  );
}
