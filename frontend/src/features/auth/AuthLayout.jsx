import '../../styles/auth.css';
import ClinicLogo from '../../components/brand/ClinicLogo.jsx';
import Icon from '../../components/ui/Icon.jsx';

function CareIllustration() {
  return (
    <div className="care-illustration" role="img" aria-label="Illustration of a clinician reviewing a care plan with a patient">
      <div className="care-illustration__window"><span /><span /><span /></div>
      <div className="care-illustration__plant"><i /><i /><i /><b /></div>
      <div className="care-illustration__person care-illustration__person--clinician"><div className="care-illustration__hair" /><div className="care-illustration__head" /><div className="care-illustration__body"><Icon name="stethoscope" size={22} /></div><div className="care-illustration__arm" /></div>
      <div className="care-illustration__person care-illustration__person--patient"><div className="care-illustration__hair" /><div className="care-illustration__head" /><div className="care-illustration__body" /><div className="care-illustration__arm" /></div>
      <div className="care-illustration__table"><span /><span /></div>
      <div className="care-illustration__tablet"><div /><div /><div /><div /></div>
    </div>
  );
}

export default function AuthLayout({ title, description, children, footerNote }) {
  return (
    <div className="auth-layout">
      <section className="auth-main">
        <div className="auth-form-wrap">
          <ClinicLogo />
          <div className="auth-heading"><h1>{title}</h1><p>{description}</p></div>
          {children}
        </div>
        <footer className="auth-footer"><span>© 2026 ClinicFlow</span><span><Icon name="shield" size={14} /> {footerNote}</span></footer>
      </section>
      <aside className="auth-aside">
        <div className="auth-aside__content">
          <CareIllustration />
          <h2>Simplifying Healthcare Management.</h2>
          <p>ClinicFlow brings appointment scheduling, real-time waiting room queues, and clinician-reviewed notes together so care teams can focus on patients.</p>
        </div>
      </aside>
    </div>
  );
}
