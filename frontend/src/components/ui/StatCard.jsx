import Card from './Card.jsx';
import Icon from './Icon.jsx';

export default function StatCard({ label, value, detail, icon = 'clipboard', tone = 'teal' }) {
  return (
    <Card className="stat-card">
      <div className="stat-card__copy"><span>{label}</span><strong>{value}</strong>{detail && <small>{detail}</small>}</div>
      <span className={`stat-card__icon stat-card__icon--${tone}`}><Icon name={icon} size={20} /></span>
    </Card>
  );
}
