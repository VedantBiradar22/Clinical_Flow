import { useState } from 'react';
import ClinicLogo from '../../components/brand/ClinicLogo.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Badge from '../../components/ui/Badge.jsx';
import DataTable from '../../components/ui/DataTable.jsx';
import Field from '../../components/ui/Field.jsx';
import Select from '../../components/ui/Select.jsx';
import Modal from '../../components/ui/Modal.jsx';

export default function DesignSystemPage() {
  const [modalOpen, setModalOpen] = useState(false);
  return (
    <main className="design-system-page container">
      <header className="design-system-page__header">
        <ClinicLogo />
        <a href="/">Back to landing page</a>
      </header>
      <div className="design-system-page__intro">
        <span className="eyebrow">ClinicFlow foundations</span>
        <h1>Design system</h1>
        <p>Reusable interface components and tokens for the screens in this project.</p>
      </div>
      <section className="design-system-section">
        <h2>Color tokens</h2>
        <div className="swatch-grid">
          {[['Primary', 'var(--color-primary)', '#0F766E'], ['Mint', 'var(--color-secondary)', '#CCFBF1'], ['Background', 'var(--color-background)', '#F8FAFC'], ['Text', 'var(--color-text)', '#0F172A'], ['Muted text', 'var(--color-text-muted)', '#64748B']].map(([name, color, hex]) => <div className="swatch" key={name}><span style={{ background: color }} /><strong>{name}</strong><code>{hex}</code></div>)}
        </div>
      </section>
      <section className="design-system-section">
        <h2>Buttons &amp; badges</h2>
        <div className="component-row"><Button>Primary action</Button><Button variant="secondary">Secondary</Button><Button variant="outline">Outline</Button><Button variant="quiet">Quiet</Button><Button disabled>Disabled</Button></div>
        <div className="component-row"><Badge tone="neutral">Booked</Badge><Badge tone="success" dot>Checked In</Badge><Badge tone="warning" dot>Waiting</Badge><Badge tone="info" dot>In Consultation</Badge><Badge tone="danger">Cancelled</Badge></div>
      </section>
      <section className="design-system-section">
        <h2>Form controls</h2>
        <div className="field-grid"><Field id="demo-name" label="Full name" placeholder="Jordan Alvarez" hint="Use the name on the patient profile." /><Field id="demo-error" label="Email address" type="email" placeholder="name@example.com" error="Enter a valid email address." /><Select id="demo-role" label="Account role" options={[{ value: 'patient', label: 'Patient' }, { value: 'doctor', label: 'Doctor' }, { value: 'receptionist', label: 'Receptionist' }]} /></div>
      </section>
      <section className="design-system-section">
        <h2>Cards &amp; table</h2>
        <Card className="system-example-card"><h3>Queue summary</h3><p>Patients waiting for a consultation.</p><strong>8 waiting</strong></Card>
        <DataTable caption="Component example appointments" columns={['Queue', 'Patient', 'Status']} rows={[{ id: 'q104', cells: ['#Q-104', 'Elena Rostova', <Badge tone="warning" dot>Waiting</Badge>] }, { id: 'q105', cells: ['#Q-105', 'Marcus Vance', <Badge tone="info" dot>In Consultation</Badge>] }]} />
      </section>
      <section className="design-system-section">
        <h2>Navigation &amp; modal</h2>
        <nav className="system-nav" aria-label="Example staff navigation"><a className="system-nav__active" href="#overview">Overview</a><a href="#appointments">Appointments</a><a href="#patients">Patients</a><a href="#settings">Settings</a></nav>
        <Button onClick={() => setModalOpen(true)}>Open modal example</Button>
      </section>
      <Modal open={modalOpen} title="Confirm action" onClose={() => setModalOpen(false)}><p>This reusable dialog keeps the same ClinicFlow spacing, border, and button styles.</p><div className="modal__actions"><Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button><Button onClick={() => setModalOpen(false)}>Confirm</Button></div></Modal>
    </main>
  );
}
