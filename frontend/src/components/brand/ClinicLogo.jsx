import Icon from '../ui/Icon.jsx';

export default function ClinicLogo({ compact = false }) {
  return (
    <a className={`clinic-logo${compact ? ' clinic-logo--compact' : ''}`} href="#top" aria-label="ClinicFlow home">
      <span className="clinic-logo__mark" aria-hidden="true">
        <Icon name="pulse" size={20} />
      </span>
      {!compact && <span className="clinic-logo__wordmark">ClinicFlow</span>}
    </a>
  );
}
