import ClinicLogo from '../brand/ClinicLogo.jsx';

export default function SiteFooter() {
  return (
    <footer className="site-footer" id="about">
      <div className="container site-footer__main">
        <div className="site-footer__brand">
          <ClinicLogo />
          <p>Modern appointment booking, live queue management, and AI clinical note summaries for outpatient clinics.</p>
        </div>
        <div className="site-footer__links">
          <h2>Product</h2>
          <a href="#top">Home</a>
          <a href="#features">Features</a>
          <a href="#how-it-works">How It Works</a>
          <a href="#about">About</a>
        </div>
        <div className="site-footer__links">
          <h2>Contact &amp; Legal</h2>
          <a href="mailto:hello@clinicflow.example">hello@clinicflow.example</a>
          <a href="#privacy">Privacy Policy</a>
          <a href="#terms">Terms of Service</a>
        </div>
      </div>
      <div className="container site-footer__bottom">
        <span>© 2026 ClinicFlow Health Inc. All rights reserved.</span>
        <span>Built for modern healthcare teams</span>
      </div>
    </footer>
  );
}
