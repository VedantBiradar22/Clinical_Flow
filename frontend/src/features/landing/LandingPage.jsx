import '../../styles/landing.css';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PublicHeader from '../../components/layout/PublicHeader.jsx';
import SiteFooter from '../../components/layout/SiteFooter.jsx';
import DashboardPreview from './DashboardPreview.jsx';
import { getAccessToken } from '../../lib/apiClient.js';

const features = [
  {
    icon: 'calendar',
    title: 'Smart Appointment Booking',
    body: 'Coordinate schedules, reduce double bookings, and send appointment reminders.',
  },
  {
    icon: 'users',
    title: 'Real-Time Queue Management',
    body: 'Track check-ins, waiting times, and patient flow throughout the clinic.',
  },
  {
    icon: 'sparkle',
    title: 'AI Clinical Note Summaries',
    body: 'Turn visit notes into structured drafts for clinicians to review and approve.',
  },
  {
    icon: 'clipboard',
    title: 'Patient Management',
    body: 'Keep patient details, allergies, and visit history organized in one place.',
  },
];

const steps = [
  ['01', 'calendar', 'Schedule & Intake', 'Patients book a visit online or through the front desk.'],
  ['02', 'users', 'Live Queue Flow', 'Staff check patients in and route them to the right provider.'],
  ['03', 'note', 'Review Visit Notes', 'Clinicians review and approve structured note drafts.'],
];

const testimonials = [
  {
    initials: 'EV',
    name: 'Dr. Elena Vance',
    role: 'Medical Director, Harborview Family Clinic',
    quote: 'Our front desk can follow the patient queue clearly and keep visits moving.',
  },
  {
    initials: 'PN',
    name: 'Dr. Priya Nair',
    role: 'Primary Care Physician, Meridian Health',
    quote: 'The structured note draft gives me a useful starting point after a visit.',
  },
  {
    initials: 'MC',
    name: 'Marcus Chen',
    role: 'Operations Lead, Oakridge Urgent Care',
    quote: 'Appointments, check-ins, and patient records are easier to follow in one view.',
  },
];

function SectionHeading({ title, description, centered = false }) {
  return (
    <div className={`section-heading${centered ? ' section-heading--centered' : ''}`}>
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  );
}

export default function LandingPage() {
  const bookingHref = getAccessToken()
    ? '?screen=booking'
    : '?screen=register&next=booking';

  return (
    <div id="top">
      <PublicHeader />

      <main>
        <section className="hero container">
          <div className="hero__copy">
            <span className="eyebrow">
              <Icon name="sparkle" size={13} />
              Built for modern outpatient clinics
            </span>

            <h1>Your Clinic.<br />Better Organized.</h1>

            <p className="hero__description">
              Bring appointment booking, live patient queues, and AI clinical
              note summaries together in one reliable clinic workspace.
            </p>

            <div className="hero__actions">
              <Button href={bookingHref} icon={<Icon name="calendar" size={17} />}>
                Book an Appointment
              </Button>
              <Button href="#features" variant="secondary">
                Explore Features
              </Button>
            </div>

            <div className="hero__proof">
              <span><Icon name="shield" size={15} /> Privacy-minded workflows</span>
              <span><Icon name="clock" size={15} /> Simple clinic onboarding</span>
            </div>
          </div>

          <div className="hero__visual">
            <DashboardPreview />
          </div>
        </section>

        <section className="section section--muted" id="features">
          <div className="container">
            <SectionHeading
              title="Everything your clinic needs on one calm screen"
              description="Purpose-built tools for appointments, patient queues, clinical notes, and records."
            />

            <div className="feature-grid">
              {features.map((feature) => (
                <Card className="feature-card" key={feature.title}>
                  <span className="feature-card__icon">
                    <Icon name={feature.icon} size={20} />
                  </span>
                  <h3>{feature.title}</h3>
                  <p>{feature.body}</p>
                </Card>
              ))}
            </div>
          </div>
        </section>

        <section className="section" id="how-it-works">
          <div className="container">
            <SectionHeading
              centered
              title="How ClinicFlow works"
              description="Three connected steps from appointment booking to reviewed visit notes."
            />

            <div className="steps-grid">
              {steps.map(([number, icon, title, body]) => (
                <Card className="step-card" key={number}>
                  <div className="step-card__meta">
                    <span>Step {number}</span>
                    <Icon name={icon} size={18} />
                  </div>
                  <h3>{title}</h3>
                  <p>{body}</p>
                </Card>
              ))}
            </div>
          </div>
        </section>

        <section className="section section--muted" id="benefits">
          <div className="container">
            <SectionHeading
              title="Designed for care teams and patients"
              description="Clear clinic workflows help staff stay organized and patients stay informed."
            />

            <div className="benefit-grid">
              <Card className="benefit-card">
                <span className="benefit-card__icon benefit-card__icon--dark">
                  <Icon name="stethoscope" size={20} />
                </span>
                <div>
                  <h3>For Clinics &amp; Care Teams</h3>
                  <p>Streamline daily clinic operations</p>
                </div>
                <ul>
                  <li><Icon name="check" size={16} /> Coordinate appointments and queues</li>
                  <li><Icon name="check" size={16} /> Follow check-ins and waiting times</li>
                  <li><Icon name="check" size={16} /> Review AI note drafts before approval</li>
                </ul>
              </Card>

              <Card className="benefit-card benefit-card--patient">
                <span className="benefit-card__icon">
                  <Icon name="heart" size={20} />
                </span>
                <div>
                  <h3>For Patients</h3>
                  <p>A clearer clinic visit</p>
                </div>
                <ul>
                  <li><Icon name="check" size={16} /> Book an appointment</li>
                  <li><Icon name="check" size={16} /> Follow appointment updates</li>
                  <li><Icon name="check" size={16} /> Find visit summaries in one place</li>
                </ul>
              </Card>
            </div>
          </div>
        </section>

        <section className="section" id="testimonials">
          <div className="container">
            <SectionHeading
              centered
              title="Trusted by outpatient clinics"
              description="Fictional examples of how clinic teams can use ClinicFlow."
            />

            <div className="testimonial-grid">
              {testimonials.map((item) => (
                <Card className="testimonial-card" key={item.initials}>
                  <p className="testimonial-card__quote">“{item.quote}”</p>
                  <div className="testimonial-card__person">
                    <span className="avatar">{item.initials}</span>
                    <span>
                      <strong>{item.name}</strong>
                      <small>{item.role}</small>
                    </span>
                  </div>
                </Card>
              ))}
            </div>
          </div>
        </section>

        <section className="closing-cta">
          <div className="container closing-cta__inner">
            <div>
              <span className="eyebrow eyebrow--light">ClinicFlow</span>
              <h2>Give your clinic a calmer day.</h2>
              <p>Bring appointments, queues, and visit notes into one organized workflow.</p>
            </div>
            <Button href="?screen=register" variant="light" icon={<Icon name="arrow" size={17} />}>
              Get Started
            </Button>
          </div>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
